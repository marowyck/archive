from __future__ import annotations

import json
import queue
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import Access, Db, Viewer, limit_by_user
from ..language_models import get_model
from ..models import Answer, Conversation, Document, now
from ..schemas import ConversationCreate, ConversationUpdate, Feedback, Question
from ..services import answers
from ..settings import get_settings

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["conversations"])
_writers = ThreadPoolExecutor(max_workers=8, thread_name_prefix="answer")
_ASKING = [limit_by_user("ask", 30, 60)]


def _conversation(db: Session, access: Access, conversation_id: uuid.UUID) -> Conversation:
    found = db.get(Conversation, conversation_id)
    mine = found and found.workspace_id == access.id and found.user_id == access.user.id
    if found is None or not mine:
        raise HTTPException(404, "Conversation not found.")
    return found


def _answer(db: Session, access: Access, answer_id: uuid.UUID) -> Answer:
    found = db.get(Answer, answer_id)
    if found is None:
        raise HTTPException(404, "Answer not found.")
    _conversation(db, access, found.conversation_id)
    return found


def _out(conversation: Conversation) -> dict[str, Any]:
    names = ("id", "title", "filters", "created_at", "updated_at")
    return {name: getattr(conversation, name) for name in names}


@router.get("/model")
def model_status(access: Viewer) -> dict[str, Any]:
    model = get_model()
    return {"provider": get_settings().ai_provider or None, "name": model and model.name}


@router.get("/conversations")
def list_conversations(access: Viewer, db: Db) -> list[dict[str, Any]]:
    query = select(Conversation).where(
        Conversation.workspace_id == access.id, Conversation.user_id == access.user.id
    )
    return [_out(c) for c in db.scalars(query.order_by(Conversation.updated_at.desc()).limit(200))]


@router.post("/conversations", status_code=201)
def create_conversation(body: ConversationCreate, access: Viewer, db: Db) -> dict[str, Any]:
    conversation = Conversation(
        workspace_id=access.id, user_id=access.user.id, title="New conversation",
        filters=body.filters.model_dump(mode="json", exclude_defaults=True),
    )  # fmt: skip
    db.add(conversation)
    db.commit()
    return _out(conversation)


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: uuid.UUID, access: Viewer, db: Db) -> dict[str, Any]:
    conversation = _conversation(db, access, conversation_id)
    found = answers.current_answers(db, conversation.id)
    return _out(conversation) | {"answers": [answers.answer_out(answer) for answer in found]}


@router.patch("/conversations/{conversation_id}")
def update_conversation(
    conversation_id: uuid.UUID, body: ConversationUpdate, access: Viewer, db: Db
) -> dict[str, Any]:
    conversation = _conversation(db, access, conversation_id)
    if body.title:
        conversation.title = body.title
    if body.filters is not None:
        conversation.filters = body.filters.model_dump(mode="json", exclude_defaults=True)
    db.commit()
    return _out(conversation)


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: uuid.UUID, access: Viewer, db: Db) -> None:
    db.delete(_conversation(db, access, conversation_id))
    db.commit()


@router.get("/conversations/{conversation_id}/export")
def export(conversation_id: uuid.UUID, access: Viewer, db: Db) -> Response:
    conversation = _conversation(db, access, conversation_id)
    text = answers.to_markdown(conversation.title, answers.current_answers(db, conversation.id))
    return Response(
        text,
        media_type="text/markdown; charset=utf-8",
        headers={
            "content-disposition": f"attachment; filename*=UTF-8''{quote(conversation.title)}.md"
        },
    )


def _begin(db: Session, conversation: Conversation, question: str, kind: str) -> StreamingResponse:
    if get_model() is None:
        raise HTTPException(409, "No language model is set up, so Archive cannot write answers.")
    db.refresh(conversation, with_for_update=True)  # one question at a time
    query = select(Answer.id).where(
        Answer.conversation_id == conversation.id, Answer.status == "working"
    )
    if db.scalar(query.limit(1)):
        raise HTTPException(409, "Wait for the current answer, or stop it.")
    answer = Answer(conversation_id=conversation.id, question=question, kind=kind)
    if conversation.title == "New conversation":
        conversation.title = question[:200]
    conversation.updated_at = now()
    db.add(answer)
    db.commit()
    return StreamingResponse(
        _events(answer.id, answers.answer_out(answer)),
        media_type="text/event-stream",
        # Without no-transform, the web server would hold the text back to compress it.
        headers={"cache-control": "no-cache, no-transform", "x-accel-buffering": "no"},
    )


def _events(answer_id: uuid.UUID, first: dict[str, Any]) -> Iterator[str]:
    """The work is in another thread, so closing the page does not lose the answer."""
    waiting: queue.SimpleQueue[answers.Event] = queue.SimpleQueue()
    yield _event("start", first)
    _writers.submit(answers.run, answer_id, waiting.put)
    while True:
        try:
            name, data = waiting.get(timeout=10)
        except queue.Empty:
            yield ": still working\n\n"  # keeps every proxy on the way from giving up
            continue
        yield _event(name, data)
        if name == "done":
            return


def _event(name: str, data: dict[str, Any]) -> str:
    return f"event: {name}\ndata: {json.dumps(jsonable_encoder(data), ensure_ascii=False)}\n\n"


@router.post("/conversations/{conversation_id}/ask", dependencies=_ASKING)
def ask(conversation_id: uuid.UUID, body: Question, access: Viewer, db: Db) -> StreamingResponse:
    return _begin(db, _conversation(db, access, conversation_id), body.question, "question")


@router.post("/answers/{answer_id}/again", dependencies=_ASKING)
def ask_again(answer_id: uuid.UUID, access: Viewer, db: Db) -> StreamingResponse:
    """Replaces the last answer of a conversation. The old one is kept for measurements."""
    answer = _answer(db, access, answer_id)
    last = answers.current_answers(db, answer.conversation_id)[-1]
    if last.id != answer.id or answer.status == "working":
        raise HTTPException(409, "Only the last answer can be written again.")
    answer.replaced = True
    return _begin(db, answer.conversation, answer.question, answer.kind)


@router.post("/answers/{answer_id}/stop", status_code=202)
def stop(answer_id: uuid.UUID, access: Viewer, db: Db) -> None:
    answers.stop(_answer(db, access, answer_id).id)


@router.put("/answers/{answer_id}/feedback", status_code=204)
def give_feedback(answer_id: uuid.UUID, body: Feedback, access: Viewer, db: Db) -> None:
    answer = _answer(db, access, answer_id)
    answer.feedback, answer.feedback_note = body.value, body.note if body.value else ""
    db.commit()


@router.post("/documents/{document_id}/summary", dependencies=_ASKING)
def summarise(document_id: uuid.UUID, access: Viewer, db: Db) -> StreamingResponse:
    """A conversation about one document that begins with its summary."""
    document = db.get(Document, document_id)
    if document is None or document.workspace_id != access.id:
        raise HTTPException(404, "Document not found.")
    if document.current_id is None:
        raise HTTPException(409, "This document is not ready yet.")
    conversation = Conversation(
        workspace_id=access.id, user_id=access.user.id, title=f"Summary: {document.title}"[:200],
        filters={"documents": [str(document.id)]},
    )  # fmt: skip
    db.add(conversation)
    db.flush()
    return _begin(db, conversation, f"Summary of {document.title}", "summary")
