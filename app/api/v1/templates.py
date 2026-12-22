from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.email_log import EmailStatus
from app.models.user import User
from app.schemas.email import EmailSendRequest, EmailSendResponse
from app.schemas.template import (
    TemplateResponse,
    TemplateTestSendRequest,
    TemplateVersionResponse,
    TemplateWrite,
)
from app.services.send import SendError, accept_send, perform_provider_send
from app.services.template_send import TemplateSendError, resolve_template_test
from app.services.templates import (
    TemplateError,
    create_template,
    delete_template,
    get_template,
    get_template_row,
    list_template_versions,
    list_templates,
    rollback_template,
    unpublish_template,
    update_template,
)

router = APIRouter()


def _error(exc: TemplateError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.get("", response_model=list[TemplateResponse], summary="Lister les modèles")
async def list_items(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[TemplateResponse]:
    return await list_templates(db, user)


@router.post(
    "",
    response_model=TemplateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un modèle",
)
async def create_item(
    payload: TemplateWrite,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TemplateResponse:
    try:
        return await create_template(db, user, payload)
    except TemplateError as exc:
        raise _error(exc) from exc


@router.get("/{template_id}", response_model=TemplateResponse, summary="Lire un modèle")
async def read_item(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TemplateResponse:
    try:
        return await get_template(db, user, template_id)
    except TemplateError as exc:
        raise _error(exc) from exc


@router.put("/{template_id}", response_model=TemplateResponse, summary="Enregistrer un modèle")
async def save_item(
    template_id: UUID,
    payload: TemplateWrite,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TemplateResponse:
    try:
        return await update_template(db, user, template_id, payload)
    except TemplateError as exc:
        raise _error(exc) from exc


@router.get(
    "/{template_id}/versions",
    response_model=list[TemplateVersionResponse],
    summary="Lister les versions publiées",
)
async def list_versions(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[TemplateVersionResponse]:
    try:
        return await list_template_versions(db, user, template_id)
    except TemplateError as exc:
        raise _error(exc) from exc


@router.post(
    "/{template_id}/versions/{version}/rollback",
    response_model=TemplateResponse,
    summary="Republier une ancienne version",
)
async def rollback(
    template_id: UUID,
    version: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TemplateResponse:
    try:
        return await rollback_template(db, user, template_id, version)
    except TemplateError as exc:
        raise _error(exc) from exc


@router.post(
    "/{template_id}/unpublish",
    response_model=TemplateResponse,
    summary="Dépublier un modèle",
)
async def unpublish(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TemplateResponse:
    try:
        return await unpublish_template(db, user, template_id)
    except TemplateError as exc:
        raise _error(exc) from exc


@router.post(
    "/{template_id}/test-send",
    response_model=EmailSendResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Envoyer un test depuis la console",
)
async def test_send(
    template_id: UUID,
    payload: TemplateTestSendRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> EmailSendResponse:
    try:
        row = await get_template_row(db, user, template_id)
    except TemplateError as exc:
        raise _error(exc) from exc

    send_payload = EmailSendRequest(
        to=[str(payload.to)],
        template=row.alias,
        variables=payload.variables,
        idempotency_key=payload.idempotency_key,
        tags={
            "envoy_test": "true",
            "envoy_test_source": payload.source,
            **(
                {"envoy_test_version": str(payload.version)}
                if payload.version is not None
                else {}
            ),
        },
    )
    try:
        rendered = await resolve_template_test(
            db,
            user_id=user.id,
            template_id=template_id,
            source_kind=payload.source,
            version=payload.version,
            payload=send_payload,
        )
        result = await accept_send(
            db,
            None,
            send_payload,
            user=user,
            kind="template_test",
            rendered_template=rendered,
        )
    except (TemplateSendError, SendError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    log = result.log
    if log.status == EmailStatus.SUPPRESSED:
        detail = log.error_message or "Suppressed recipients."
        if detail.startswith("Suppressed: "):
            detail = "Suppressed recipients: " + detail.removeprefix("Suppressed: ")
        raise HTTPException(status_code=422, detail=detail)

    status_value = log.status
    if result.created and log.status == EmailStatus.QUEUED:
        if settings.inline_send:
            status_value = await perform_provider_send(log.id, send_payload) or log.status
        else:
            background_tasks.add_task(perform_provider_send, log.id, send_payload)
    return EmailSendResponse(
        message_id=log.message_id,
        status=status_value.value,
        template=log.template_alias,
        template_version=log.template_version,
        idempotent_replay=result.idempotent_replay,
    )


@router.delete(
    "/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un modèle",
)
async def remove_item(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    try:
        await delete_template(db, user, template_id)
    except TemplateError as exc:
        raise _error(exc) from exc
