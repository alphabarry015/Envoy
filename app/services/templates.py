from __future__ import annotations

import copy
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.template import Template, TemplateVersion
from app.models.user import User
from app.schemas.template import TemplateResponse, TemplateVersionResponse, TemplateWrite

_SNAPSHOT_FIELDS = (
    "name", "alias", "subject", "html", "react_source", "text",
    "from_name", "from_email", "reply_to", "preview_text",
    "variables", "document",
)


class TemplateError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def _snapshot(source: Template | TemplateVersion) -> dict[str, Any]:
    return {field: copy.deepcopy(getattr(source, field)) for field in _SNAPSHOT_FIELDS}


def _apply(row: Template, payload: TemplateWrite) -> None:
    row.name = payload.name.strip()
    row.alias = payload.alias
    row.subject = payload.subject
    row.html = payload.html
    row.react_source = payload.react_source
    row.text = payload.text
    row.from_name = payload.from_name
    row.from_email = payload.from_email
    row.reply_to = payload.reply_to
    row.preview_text = payload.preview_text
    row.variables = [item.model_dump() for item in payload.variables]
    row.document = payload.document


def _apply_snapshot(row: Template, snapshot: dict[str, Any]) -> None:
    for field in _SNAPSHOT_FIELDS:
        setattr(row, field, copy.deepcopy(snapshot[field]))


async def _latest_version(db: AsyncSession, template_id: UUID) -> int | None:
    value = await db.scalar(
        select(func.max(TemplateVersion.version)).where(
            TemplateVersion.template_id == template_id
        )
    )
    return int(value) if value is not None else None


async def _published_snapshot(db: AsyncSession, row: Template) -> TemplateVersion | None:
    if row.published_version is None:
        return None
    result = await db.execute(
        select(TemplateVersion).where(
            TemplateVersion.template_id == row.id,
            TemplateVersion.version == row.published_version,
        )
    )
    return result.scalar_one_or_none()


async def _response(db: AsyncSession, row: Template) -> TemplateResponse:
    published = await _published_snapshot(db, row)
    latest = await _latest_version(db, row.id)
    return TemplateResponse(
        id=row.id,
        user_id=row.user_id,
        name=row.name,
        alias=row.alias,
        subject=row.subject,
        html=row.html,
        react_source=row.react_source,
        text=row.text,
        from_name=row.from_name,
        from_email=row.from_email,
        reply_to=row.reply_to,
        preview_text=row.preview_text,
        status="published" if row.published_version is not None else "draft",
        variables=row.variables or [],
        document=row.document,
        published_version=row.published_version,
        latest_version=latest,
        has_unpublished_changes=published is not None and _snapshot(row) != _snapshot(published),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _publish_current(db: AsyncSession, row: Template) -> None:
    published = await _published_snapshot(db, row)
    if published is not None and _snapshot(row) == _snapshot(published):
        row.status = "published"
        return
    version = ((await _latest_version(db, row.id)) or 0) + 1
    db.add(TemplateVersion(
        template_id=row.id,
        user_id=row.user_id,
        version=version,
        **_snapshot(row),
    ))
    row.published_version = version
    row.status = "published"


async def list_templates(db: AsyncSession, user: User) -> list[TemplateResponse]:
    result = await db.execute(
        select(Template).where(Template.user_id == user.id).order_by(Template.updated_at.desc())
    )
    return [await _response(db, row) for row in result.scalars().all()]


async def get_template_row(db: AsyncSession, user: User, template_id: UUID) -> Template:
    row = await db.get(Template, template_id)
    if row is None or row.user_id != user.id:
        raise TemplateError(404, "Template not found.")
    return row


async def get_template(db: AsyncSession, user: User, template_id: UUID) -> TemplateResponse:
    return await _response(db, await get_template_row(db, user, template_id))


async def create_template(db: AsyncSession, user: User, payload: TemplateWrite) -> TemplateResponse:
    row = Template(user_id=user.id, status="draft", published_version=None)
    _apply(row, payload)
    db.add(row)
    try:
        await db.flush()
        if payload.status == "published":
            await _publish_current(db, row)
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise TemplateError(409, "This alias is already used.") from exc
    await db.refresh(row)
    return await _response(db, row)


async def update_template(
    db: AsyncSession, user: User, template_id: UUID, payload: TemplateWrite
) -> TemplateResponse:
    row = await get_template_row(db, user, template_id)
    _apply(row, payload)
    row.updated_at = datetime.now(timezone.utc)
    try:
        await db.flush()
        if payload.status == "published":
            await _publish_current(db, row)
        else:
            row.status = "published" if row.published_version is not None else "draft"
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise TemplateError(409, "This alias is already used.") from exc
    await db.refresh(row)
    return await _response(db, row)


async def list_template_versions(
    db: AsyncSession, user: User, template_id: UUID
) -> list[TemplateVersionResponse]:
    row = await get_template_row(db, user, template_id)
    result = await db.execute(
        select(TemplateVersion)
        .where(TemplateVersion.template_id == row.id, TemplateVersion.user_id == user.id)
        .order_by(TemplateVersion.version.desc())
    )
    return [
        TemplateVersionResponse(
            id=item.id,
            template_id=item.template_id,
            version=item.version,
            name=item.name,
            alias=item.alias,
            subject=item.subject,
            variables=item.variables or [],
            is_published=item.version == row.published_version,
            created_at=item.created_at,
        )
        for item in result.scalars().all()
    ]


async def rollback_template(
    db: AsyncSession, user: User, template_id: UUID, version: int
) -> TemplateResponse:
    row = await get_template_row(db, user, template_id)
    result = await db.execute(
        select(TemplateVersion).where(
            TemplateVersion.template_id == row.id,
            TemplateVersion.user_id == user.id,
            TemplateVersion.version == version,
        )
    )
    snapshot = result.scalar_one_or_none()
    if snapshot is None:
        raise TemplateError(404, "Template version not found.")
    _apply_snapshot(row, _snapshot(snapshot))
    row.updated_at = datetime.now(timezone.utc)
    try:
        await db.flush()
        new_version = ((await _latest_version(db, row.id)) or 0) + 1
        db.add(TemplateVersion(
            template_id=row.id,
            user_id=row.user_id,
            version=new_version,
            **_snapshot(row),
        ))
        row.published_version = new_version
        row.status = "published"
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise TemplateError(409, "This alias is already used.") from exc
    await db.refresh(row)
    return await _response(db, row)


async def unpublish_template(
    db: AsyncSession, user: User, template_id: UUID
) -> TemplateResponse:
    row = await get_template_row(db, user, template_id)
    row.published_version = None
    row.status = "draft"
    row.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(row)
    return await _response(db, row)


async def delete_template(db: AsyncSession, user: User, template_id: UUID) -> None:
    row = await get_template_row(db, user, template_id)
    await db.delete(row)
    await db.commit()
