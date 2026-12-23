from __future__ import annotations

import uuid
from typing import Any

from archive_engine.cite import locate
from fastapi import APIRouter, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..deps import Access, Db, Editor, Viewer, limit_by_user
from ..language_models import get_model
from ..models import Case, Dataset, Document, Evaluation, Version
from ..schemas import CaseInput, DatasetCreate, EvaluationCreate, Evidence
from ..services import evaluation as service

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["evaluation"])


def _dataset(db: Session, access: Access, dataset_id: uuid.UUID) -> Dataset:
    found = db.get(Dataset, dataset_id)
    if found is None or found.workspace_id != access.id:
        raise HTTPException(404, "Question set not found.")
    return found


def _evaluation(db: Session, access: Access, evaluation_id: uuid.UUID) -> Evaluation:
    found = db.get(Evaluation, evaluation_id)
    if found is None or found.dataset.workspace_id != access.id:
        raise HTTPException(404, "Evaluation not found.")
    return found


def _check_evidence(db: Session, access: Access, evidence: list[Evidence]) -> list[dict[str, str]]:
    """The expected words must be in the document, or every search would look wrong."""
    found = []
    for item in evidence:
        named = or_(Document.title == item.document, Version.filename == item.document)
        chosen = Document.id == item.document_id if item.document_id else named
        row = db.execute(
            select(Document.id, Document.title, Version.text)
            .join(Version, Version.id == Document.current_id)
            .where(Document.workspace_id == access.id, chosen)
            .order_by(Document.created_at)
            .limit(1)
        ).first()
        if row is None:
            name = item.document or "that was chosen"
            raise HTTPException(422, f"The document {name} is not in this workspace.")
        if not locate(item.quote, row.text):
            raise HTTPException(422, f"These words are not in {row.title}: {item.quote[:120]}")
        found.append({"document_id": str(row.id), "quote": item.quote})
    return found


def _add_case(db: Session, access: Access, dataset: Dataset, body: CaseInput, place: int) -> None:
    evidence = _check_evidence(db, access, body.evidence)
    db.add(
        Case(
            dataset_id=dataset.id, position=place, question=body.question, answer=body.answer,
            evidence=evidence,
        )
    )  # fmt: skip


@router.get("/datasets")
def list_datasets(access: Viewer, db: Db) -> list[dict[str, Any]]:
    cases = select(func.count()).where(Case.dataset_id == Dataset.id).scalar_subquery()
    rows = db.execute(
        select(Dataset, cases)
        .where(Dataset.workspace_id == access.id)
        .order_by(Dataset.created_at.desc())
    )
    names = ("id", "name", "description", "created_at")
    return [{n: getattr(d, n) for n in names} | {"questions": count} for d, count in rows]


@router.post("/datasets", status_code=201)
def create_dataset(body: DatasetCreate, access: Editor, db: Db) -> dict[str, Any]:
    """Empty, or with questions from a file."""
    dataset = Dataset(workspace_id=access.id, name=body.name, description=body.description)
    db.add(dataset)
    db.flush()
    for place, case in enumerate(body.cases):
        _add_case(db, access, dataset, case, place)
    db.commit()
    return service.dataset_out(db, dataset)


@router.get("/datasets/{dataset_id}")
def get_dataset(dataset_id: uuid.UUID, access: Viewer, db: Db) -> dict[str, Any]:
    dataset = _dataset(db, access, dataset_id)
    runs = db.scalars(
        select(Evaluation)
        .where(Evaluation.dataset_id == dataset.id)
        .order_by(Evaluation.created_at.desc())
        .limit(50)
    )
    return service.dataset_out(db, dataset) | {
        "evaluations": [service.evaluation_out(run) for run in runs]
    }


@router.delete("/datasets/{dataset_id}", status_code=204)
def delete_dataset(dataset_id: uuid.UUID, access: Editor, db: Db) -> None:
    dataset = _dataset(db, access, dataset_id)
    for run in db.scalars(select(Evaluation).where(Evaluation.dataset_id == dataset.id)):
        service.remove_copy(db, run.copy_id)
    db.delete(dataset)
    db.commit()


@router.post("/datasets/{dataset_id}/cases", status_code=201)
def add_case(dataset_id: uuid.UUID, body: CaseInput, access: Editor, db: Db) -> dict[str, Any]:
    dataset = _dataset(db, access, dataset_id)
    last = db.scalar(select(func.max(Case.position)).where(Case.dataset_id == dataset.id))
    _add_case(db, access, dataset, body, 0 if last is None else last + 1)
    db.commit()
    db.expire(dataset)
    return service.dataset_out(db, dataset)


@router.delete("/datasets/{dataset_id}/cases/{case_id}", status_code=204)
def delete_case(dataset_id: uuid.UUID, case_id: uuid.UUID, access: Editor, db: Db) -> None:
    dataset, case = _dataset(db, access, dataset_id), db.get(Case, case_id)
    if case is None or case.dataset_id != dataset.id:
        raise HTTPException(404, "Question not found.")
    if _is_running(db, dataset):
        raise HTTPException(409, "Wait until the evaluation ends.")
    db.delete(case)
    db.commit()


def _is_running(db: Session, dataset: Dataset) -> bool:
    query = select(func.count()).where(
        Evaluation.dataset_id == dataset.id, Evaluation.status.in_(("waiting", "running"))
    )
    return bool(db.scalar(query))


@router.post(
    "/datasets/{dataset_id}/evaluations", status_code=201,
    dependencies=[limit_by_user("evaluations", 30, 3600)],
)  # fmt: skip
def run(dataset_id: uuid.UUID, body: EvaluationCreate, access: Editor, db: Db) -> dict[str, Any]:
    dataset = _dataset(db, access, dataset_id)
    if not dataset.cases:
        raise HTTPException(409, "Add a question first.")
    if body.answers and get_model() is None:
        raise HTTPException(409, "No language model is set up, so only searches can be measured.")
    if _is_running(db, dataset):
        raise HTTPException(409, "An evaluation of these questions is already running.")
    evaluation = Evaluation(
        id=uuid.uuid4(), dataset_id=dataset.id, created_by=access.user.id, name=body.name,
        settings=body.model_dump(exclude={"name"}),
    )  # fmt: skip
    service.start(db, evaluation)
    return service.evaluation_out(evaluation)


@router.get("/evaluations/{evaluation_id}")
def get_evaluation(evaluation_id: uuid.UUID, access: Viewer, db: Db) -> dict[str, Any]:
    return service.evaluation_out(_evaluation(db, access, evaluation_id), results=True)


@router.delete("/evaluations/{evaluation_id}", status_code=204)
def delete_evaluation(evaluation_id: uuid.UUID, access: Editor, db: Db) -> None:
    """Also stops it."""
    evaluation = _evaluation(db, access, evaluation_id)
    service.remove_copy(db, evaluation.copy_id)
    db.delete(evaluation)
    db.commit()
