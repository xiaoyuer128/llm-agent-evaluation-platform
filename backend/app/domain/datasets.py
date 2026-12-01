"""Dataset transactions, JSONL validation, and signed pagination."""

import base64
import binascii
import hashlib
import hmac
import json
import math
from collections.abc import AsyncIterable, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db import datasets as repository
from backend.app.db.audit import append_audit_event
from backend.app.db.models import Dataset, DatasetVersion
from backend.app.schemas.datasets import (
    AgentSample,
    DatasetCreate,
    DatasetKind,
    DatasetSummary,
    ImportIssue,
    ImportSummary,
    LLMSample,
    Page,
    VersionSummary,
)

MAX_JSONL_BYTES = 5 * 1024 * 1024
MAX_JSONL_LINES = 1000
_JSONL_FIELDS = {"case_key", "input", "expectation", "tags"}


class DatasetError(Exception):
    def __init__(self, code: str, issues: Sequence[ImportIssue] = ()) -> None:
        super().__init__(code)
        self.code = code
        self.issues = list(issues)


async def read_jsonl(stream: AsyncIterable[bytes]) -> list[bytes]:
    """Collect only LF-delimited rows inside both documented upload bounds."""
    lines: list[bytes] = []
    pending = bytearray()
    size = 0
    async for chunk in stream:
        size += len(chunk)
        if size > MAX_JSONL_BYTES:
            raise DatasetError("PAYLOAD_TOO_LARGE")
        pieces = chunk.split(b"\n", MAX_JSONL_LINES + 1)
        if len(lines) + len(pieces) - 1 > MAX_JSONL_LINES:
            raise DatasetError("PAYLOAD_TOO_LARGE")
        pending.extend(pieces[0])
        if len(pieces) > 1:
            lines.append(bytes(pending))
            lines.extend(pieces[1:-1])
            pending = bytearray(pieces[-1])
        if len(lines) == MAX_JSONL_LINES and pending:
            raise DatasetError("PAYLOAD_TOO_LARGE")
    if pending:
        lines.append(bytes(pending))
    return lines


def _json_issue(line: int, field: str, reason: str) -> ImportIssue:
    return ImportIssue(line=line, field=field, reason=reason)


def _reject_constant(_value: str) -> None:
    raise ValueError("Nonstandard JSON number")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON member")
    return result


def _validate_postgres_json(value: Any) -> None:
    # Python's JSON decoder accepts escaped lone surrogates and overflowing floats.
    stack = [value]
    while stack:
        node = stack.pop()
        if isinstance(node, str):
            if "\x00" in node:
                raise ValueError("NUL is not supported by PostgreSQL")
            node.encode("utf-8")
        elif isinstance(node, float) and not math.isfinite(node):
            raise ValueError("Number is not finite")
        elif isinstance(node, dict):
            stack.extend(node.keys())
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)


def _parse_rows(kind: str, lines: Sequence[bytes]) -> list[LLMSample | AgentSample]:
    if not lines:
        raise DatasetError("DATASET_IMPORT_INVALID", [_json_issue(1, "body", "empty")])
    model = LLMSample if kind == "llm" else AgentSample
    rows: list[LLMSample | AgentSample] = []
    issues: list[ImportIssue] = []
    seen: set[str] = set()
    for line_no, raw in enumerate(lines, 1):
        if not raw.strip():
            issues.append(_json_issue(line_no, "body", "empty"))
            continue
        try:
            decoded = raw.decode("utf-8")
        except UnicodeDecodeError:
            issues.append(_json_issue(line_no, "body", "invalid_utf8"))
            continue
        try:
            value = json.loads(
                decoded, parse_constant=_reject_constant, object_pairs_hook=_unique_object
            )
            _validate_postgres_json(value)
        except (ValueError, RecursionError):
            issues.append(_json_issue(line_no, "body", "invalid_json"))
            continue
        try:
            row = model.model_validate(value)
        except ValidationError as error:
            first = error.errors(include_input=False, include_context=False)[0]
            loc = first["loc"]
            field = loc[0] if loc and loc[0] in _JSONL_FIELDS else "body"
            issues.append(_json_issue(line_no, field, first["type"]))
            continue
        if row.case_key in seen:
            issues.append(_json_issue(line_no, "case_key", "duplicate"))
        seen.add(row.case_key)
        rows.append(row)
    if issues:
        raise DatasetError("DATASET_IMPORT_INVALID", issues)
    return rows


def _dataset(
    session: Session, workspace_id: UUID, dataset_id: UUID, *, lock: bool = False
) -> Dataset:
    dataset = repository.get_dataset(session, workspace_id, dataset_id, lock=lock)
    if dataset is None:
        raise DatasetError("RESOURCE_NOT_FOUND")
    return dataset


def _dataset_version(
    session: Session, workspace_id: UUID, dataset_id: UUID, version_id: UUID, *, lock: bool = False
) -> tuple[Dataset, DatasetVersion]:
    dataset = _dataset(session, workspace_id, dataset_id, lock=lock)
    version = repository.get_version(session, workspace_id, dataset_id, version_id, lock=lock)
    if version is None:
        raise DatasetError("RESOURCE_NOT_FOUND")
    return dataset, version


def _check_active(dataset: Dataset) -> None:
    if dataset.archived_at is not None:
        raise DatasetError("DATASET_ARCHIVED")


def _check_draft(dataset: Dataset, version: DatasetVersion) -> None:
    _check_active(dataset)
    if version.status != "draft":
        raise DatasetError("VERSION_IMMUTABLE")


def _constraint_name(error: IntegrityError) -> str | None:
    return getattr(getattr(error.orig, "diag", None), "constraint_name", None)


def create_dataset(
    session: Session, payload: DatasetCreate, *, workspace_id: UUID, actor_id: UUID
) -> DatasetSummary:
    try:
        with session.begin():
            row = repository.add_dataset(
                session,
                workspace_id=workspace_id,
                name=payload.name,
                kind=payload.kind,
                description=payload.description,
                actor_id=actor_id,
            )
            return DatasetSummary.model_validate(row)
    except IntegrityError as error:
        if _constraint_name(error) == "uq_datasets_workspace_id_name":
            raise DatasetError("DATASET_NAME_CONFLICT") from None
        raise


def create_version(session: Session, dataset_id: UUID, *, workspace_id: UUID) -> VersionSummary:
    with session.begin():
        _check_active(_dataset(session, workspace_id, dataset_id, lock=True))
        return VersionSummary.model_validate(
            repository.add_version(session, workspace_id, dataset_id)
        )


def _check_existing_keys(
    session: Session, workspace_id: UUID, version_id: UUID, rows: Sequence[LLMSample | AgentSample]
) -> None:
    existing = repository.existing_keys(
        session, workspace_id, version_id, [row.case_key for row in rows]
    )
    issues = [
        _json_issue(line_no, "case_key", "duplicate")
        for line_no, row in enumerate(rows, 1)
        if row.case_key in existing
    ]
    if issues:
        raise DatasetError("DATASET_IMPORT_INVALID", issues)


def import_version(
    session: Session,
    dataset_id: UUID,
    version_id: UUID,
    lines: Sequence[bytes],
    *,
    workspace_id: UUID,
    dry_run: bool,
) -> ImportSummary:
    with session.begin():
        dataset, version = _dataset_version(session, workspace_id, dataset_id, version_id)
        _check_draft(dataset, version)
        kind = dataset.kind
    rows = _parse_rows(kind, lines)

    try:
        with session.begin():
            dataset, version = _dataset_version(
                session, workspace_id, dataset_id, version_id, lock=True
            )
            _check_draft(dataset, version)
            _check_existing_keys(session, workspace_id, version_id, rows)
            count, next_ordinal = repository.item_inventory(session, workspace_id, version_id)
            inserted = 0 if dry_run else len(rows)
            if not dry_run:
                repository.insert_items(
                    session,
                    workspace_id,
                    [
                        {
                            "dataset_version_id": version_id,
                            "case_key": row.case_key,
                            "ordinal": ordinal,
                            "input": row.input.model_dump(mode="json"),
                            "expectation": {
                                key: value
                                for key, value in row.expectation.model_dump(
                                    mode="json", by_alias=True
                                ).items()
                                if value is not None
                            },
                            "tags": row.tags,
                        }
                        for ordinal, row in enumerate(rows, next_ordinal)
                    ],
                )
                version.item_count = count + inserted
            return ImportSummary(
                version_id=version_id,
                dry_run=dry_run,
                valid_count=len(rows),
                inserted_count=inserted,
                item_count=count + inserted,
            )
    except IntegrityError as error:
        # An out-of-band writer can still violate a database constraint.
        if _constraint_name(error) == "uq_dataset_items_workspace_version_case_key":
            with session.begin():
                _check_existing_keys(session, workspace_id, version_id, rows)
        raise DatasetError("DATASET_IMPORT_INVALID") from None


def publish_version(
    session: Session,
    dataset_id: UUID,
    version_id: UUID,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    request_id: str,
) -> VersionSummary:
    with session.begin():
        dataset, version = _dataset_version(
            session, workspace_id, dataset_id, version_id, lock=True
        )
        if version.status == "published":
            return VersionSummary.model_validate(version)
        _check_active(dataset)

        digest = hashlib.sha256(b"[")
        count = 0
        for item in repository.ordered_items(session, workspace_id, version_id):
            if count:
                digest.update(b",")
            digest.update(
                json.dumps(
                    {
                        "case_key": item.case_key,
                        "ordinal": item.ordinal,
                        "input": item.input,
                        "expectation": item.expectation,
                        "tags": item.tags,
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                    allow_nan=False,
                ).encode("utf-8")
            )
            count += 1
        if not count:
            raise DatasetError("DATASET_VERSION_EMPTY")
        digest.update(b"]")
        version.status = "published"
        version.item_count = count
        version.checksum = digest.hexdigest()
        version.published_at = datetime.now(UTC)
        append_audit_event(
            session,
            workspace_id=workspace_id,
            actor_id=actor_id,
            action="dataset_version.published",
            resource_type="dataset_version",
            resource_id=version_id,
            request_id=request_id,
            metadata={"dataset_id": str(dataset_id), "status": "published"},
        )
        return VersionSummary.model_validate(version)


def archive_dataset(session: Session, dataset_id: UUID, *, workspace_id: UUID) -> DatasetSummary:
    with session.begin():
        dataset = _dataset(session, workspace_id, dataset_id, lock=True)
        if dataset.archived_at is None:
            dataset.archived_at = datetime.now(UTC)
        return DatasetSummary.model_validate(dataset)


def _compact_json(value: Any) -> bytes:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def _sign(key: str, binding: Sequence[Any], data: bytes) -> bytes:
    return hmac.digest(key.encode("utf-8"), _compact_json(binding) + b"\0" + data, "sha256")


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _encode_cursor(key: str, binding: Sequence[Any], position: list[Any]) -> str:
    data = _compact_json([1, *position])
    return _b64encode(data + _sign(key, binding, data))


def _decode_cursor(key: str, binding: Sequence[Any], cursor: str) -> list[Any]:
    try:
        if not cursor or len(cursor) > 512:
            raise ValueError
        decoded = base64.b64decode(cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True)
        data, signature = decoded[:-32], decoded[-32:]
        if _b64encode(decoded) != cursor or not hmac.compare_digest(
            signature, _sign(key, binding, data)
        ):
            raise ValueError
        payload = json.loads(data)
        if not isinstance(payload, list) or not payload or payload[0] != 1:
            raise ValueError
        return payload[1:]
    except (ValueError, binascii.Error):
        raise DatasetError("INVALID_CURSOR") from None


def list_datasets(
    session: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    signing_key: str,
    kind: DatasetKind | None,
    archived: bool | None,
    limit: int,
    cursor: str | None,
) -> Page[DatasetSummary]:
    binding = ("datasets", str(actor_id), str(workspace_id), kind, archived, "created_at:id:desc")
    before = None
    if cursor is not None:
        try:
            raw_time, raw_id = _decode_cursor(signing_key, binding, cursor)
            timestamp = datetime.fromisoformat(raw_time)
            if timestamp.tzinfo is None:
                raise ValueError
            before = (timestamp, UUID(raw_id))
        except (ValueError, TypeError, AttributeError):
            raise DatasetError("INVALID_CURSOR") from None
    with session.begin():
        rows = repository.list_datasets(
            session,
            workspace_id=workspace_id,
            kind=kind,
            archived=archived,
            before=before,
            limit=limit + 1,
        )
        last = rows[limit - 1] if len(rows) > limit else None
        next_cursor = (
            _encode_cursor(
                signing_key,
                binding,
                [last.created_at.astimezone(UTC).isoformat(), str(last.id)],
            )
            if last is not None
            else None
        )
        return Page[DatasetSummary](
            items=[DatasetSummary.model_validate(row) for row in rows[:limit]],
            next_cursor=next_cursor,
        )


def list_versions(
    session: Session,
    dataset_id: UUID,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    signing_key: str,
    limit: int,
    cursor: str | None,
) -> Page[VersionSummary]:
    binding = (
        "dataset_versions",
        str(actor_id),
        str(workspace_id),
        str(dataset_id),
        "version_no:desc",
    )
    with session.begin():
        _dataset(session, workspace_id, dataset_id)
        before = None
        if cursor is not None:
            position = _decode_cursor(signing_key, binding, cursor)
            if len(position) != 1 or type(position[0]) is not int or position[0] < 1:
                raise DatasetError("INVALID_CURSOR")
            before = position[0]
        rows = repository.list_versions(
            session, workspace_id, dataset_id, before=before, limit=limit + 1
        )
        next_cursor = (
            _encode_cursor(
                signing_key,
                binding,
                [rows[limit - 1].version_no],
            )
            if len(rows) > limit
            else None
        )
        return Page[VersionSummary](
            items=[VersionSummary.model_validate(row) for row in rows[:limit]],
            next_cursor=next_cursor,
        )
