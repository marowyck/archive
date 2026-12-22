"""Original files in any S3-compatible server. Browsers never talk to it directly."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from functools import lru_cache
from typing import IO, Any

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from .settings import get_settings


@lru_cache
def _client() -> Any:
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            retries={"max_attempts": 4, "mode": "standard"},
            connect_timeout=5,
            read_timeout=60,
        ),
    )


def ensure_bucket() -> None:
    bucket = get_settings().s3_bucket
    try:
        _client().head_bucket(Bucket=bucket)
    except ClientError as error:
        if error.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
            raise
        _client().create_bucket(Bucket=bucket)


def original_key(workspace_id: uuid.UUID, digest: str) -> str:
    """Content-addressed, so the same bytes are stored once per workspace."""
    return f"{workspace_id}/originals/{digest}"


def put(key: str, body: IO[bytes] | bytes, media_type: str) -> None:
    _client().put_object(
        Bucket=get_settings().s3_bucket, Key=key, Body=body, ContentType=media_type
    )


def fetch(key: str, target: str) -> None:
    _client().download_file(get_settings().s3_bucket, key, target)


def read(key: str) -> bytes:
    return _client().get_object(Bucket=get_settings().s3_bucket, Key=key)["Body"].read()


def stream(key: str) -> tuple[int, Iterator[bytes]]:
    reply = _client().get_object(Bucket=get_settings().s3_bucket, Key=key)
    return reply["ContentLength"], reply["Body"].iter_chunks(256 * 1024)


def exists(key: str) -> bool:
    try:
        _client().head_object(Bucket=get_settings().s3_bucket, Key=key)
    except ClientError as error:
        if error.response["ResponseMetadata"]["HTTPStatusCode"] == 404:
            return False
        raise
    return True


def delete(key: str) -> None:
    _client().delete_object(Bucket=get_settings().s3_bucket, Key=key)


def delete_prefix(prefix: str) -> None:
    pages = _client().get_paginator("list_objects_v2")
    for page in pages.paginate(Bucket=get_settings().s3_bucket, Prefix=prefix):
        for item in page.get("Contents", []):
            delete(item["Key"])
