from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_send_api_key
from app.core.config import settings
from app.core.database import get_db
from app.models.email_log import EmailStatus
from app.models.user import ApiKey
from app.schemas.email import EmailSendRequest, EmailSendResponse
from app.services.send import SendError, accept_send, perform_provider_send

router = APIRouter()


@router.post(
    "",
    response_model=EmailSendResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Envoyer un e-mail transactionnel",
)
async def send_email(
    payload: EmailSendRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    idempotency_header: str | None = Header(default=None, alias="Idempotency-Key", max_length=200),
    api_key: ApiKey = Depends(get_send_api_key),
) -> EmailSendResponse:
    """Contrôle la clé, le domaine, la suppression et les quotas, puis envoie.

    Une clé sandbox est acceptée sans appel provider. Une clé live répond tout de suite
    avec le statut `queued` ; l'envoi suit dans la même requête, après la réponse.
    """
    if idempotency_header is not None:
        cleaned_header = idempotency_header.strip()
        if not cleaned_header or any(
            char.isspace() or ord(char) < 32 for char in cleaned_header
        ):
            raise HTTPException(
                status_code=422,
                detail="Idempotency-Key must not contain whitespace or control characters.",
            )
        idempotency_header = cleaned_header
    if (
        idempotency_header
        and payload.idempotency_key
        and idempotency_header.strip() != payload.idempotency_key
    ):
        raise HTTPException(
            status_code=422,
            detail="Idempotency-Key header and idempotency_key body field differ.",
        )
    try:
        result = await accept_send(
            db,
            api_key,
            payload,
            idempotency_key=idempotency_header,
        )
    except SendError as exc:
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
            status_value = await perform_provider_send(log.id, payload) or log.status
        else:
            background_tasks.add_task(perform_provider_send, log.id, payload)
    return EmailSendResponse(
        message_id=log.message_id,
        status=status_value.value,
        template=log.template_alias,
        template_version=log.template_version,
        idempotent_replay=result.idempotent_replay,
    )
