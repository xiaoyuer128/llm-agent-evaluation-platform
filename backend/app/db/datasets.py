"""Queries and locking primitives for datasets and their versions."""

from collections.abc import Iterator, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, insert, select, tuple_
from sqlalchemy.orm import Session

from backend.app.db.models import Dataset, DatasetItem, DatasetVersion


def get_dataset(session: Session, dataset_id: UUID, *, lock: bool = False) -> Dataset | None:
    query = select(Dataset).where(Dataset.id == dataset_id)
    return session.scalar(
        query.with_for_update().execution_options(populate_existing=True) if lock else query
    )


def get_version(
    session: Session, dataset_id: UUID, version_id: UUID, *, lock: bool = False
) -> DatasetVersion | None:
    query = select(DatasetVersion).where(
        DatasetVersion.dataset_id == dataset_id, DatasetVersion.id == version_id
    )
    return session.scalar(
        query.with_for_update().execution_options(populate_existing=True) if lock else query
    )


def list_datasets(
    session: Session,
    *,
    kind: str | None,
    archived: bool | None,
    before: tuple[datetime, UUID] | None,
    limit: int,
) -> Sequence[Dataset]:
    query = select(Dataset)
    if kind is not None:
        query = query.where(Dataset.kind == kind)
    if archived is not None:
        query = query.where(
            Dataset.archived_at.is_not(None) if archived else Dataset.archived_at.is_(None)
        )
    if before is not None:
        query = query.where(tuple_(Dataset.created_at, Dataset.id) < tuple_(*before))
    return session.scalars(
        query.order_by(Dataset.created_at.desc(), Dataset.id.desc()).limit(limit)
    ).all()


def list_versions(
    session: Session, dataset_id: UUID, *, before: int | None, limit: int
) -> Sequence[DatasetVersion]:
    query = select(DatasetVersion).where(DatasetVersion.dataset_id == dataset_id)
    if before is not None:
        query = query.where(DatasetVersion.version_no < before)
    return session.scalars(query.order_by(DatasetVersion.version_no.desc()).limit(limit)).all()


def add_dataset(
    session: Session, *, name: str, kind: str, description: str, actor_id: UUID
) -> Dataset:
    dataset = Dataset(name=name, kind=kind, description=description, created_by=actor_id)
    session.add(dataset)
    session.flush()
    return dataset


def add_version(session: Session, dataset_id: UUID) -> DatasetVersion:
    last = session.scalar(
        select(func.max(DatasetVersion.version_no)).where(DatasetVersion.dataset_id == dataset_id)
    )
    version = DatasetVersion(dataset_id=dataset_id, version_no=(last or 0) + 1)
    session.add(version)
    session.flush()
    return version


def existing_keys(session: Session, version_id: UUID, keys: Sequence[str]) -> set[str]:
    return set(
        session.scalars(
            select(DatasetItem.case_key).where(
                DatasetItem.dataset_version_id == version_id, DatasetItem.case_key.in_(keys)
            )
        )
    )


def item_inventory(session: Session, version_id: UUID) -> tuple[int, int]:
    count, last = session.execute(
        select(func.count(), func.max(DatasetItem.ordinal)).where(
            DatasetItem.dataset_version_id == version_id
        )
    ).one()
    return count, 0 if last is None else last + 1


def insert_items(session: Session, rows: list[dict[str, Any]]) -> None:
    session.execute(insert(DatasetItem), rows)


def ordered_items(session: Session, version_id: UUID) -> Iterator[DatasetItem]:
    query = (
        select(DatasetItem)
        .where(DatasetItem.dataset_version_id == version_id)
        .order_by(DatasetItem.ordinal)
        .execution_options(yield_per=100)
    )
    yield from session.scalars(query)
