from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.models.email_log import EmailLog, EmailStatus
from app.models.template import Template, TemplateVersion
from app.schema_0026 import SCHEMA_0026_STATEMENTS
from app.schemas.email import EmailSendRequest
from app.schemas.template import TemplateWrite
from app.services import delivery_events, send as send_service, templates as template_service
from app.services.template_send import resolve_template_send, resolve_template_test
from tests.test_template_send import FakeResult, make_payload, make_template


class QueueSession:
    def __init__(self, *, execute_values=None, scalar_values=None, get_value=None):
        self.execute_values = list(execute_values or [])
        self.scalar_values = list(scalar_values or [])
        self.get_value = get_value
        self.added = []
        self.statements = []

    async def execute(self, statement, *_args, **_kwargs):
        self.statements.append(statement)
        value = self.execute_values.pop(0) if self.execute_values else None
        return FakeResult(value)

    async def scalar(self, statement, *_args, **_kwargs):
        self.statements.append(statement)
        return self.scalar_values.pop(0) if self.scalar_values else None

    async def get(self, _model, _id):
        return self.get_value

    def add(self, item):
        self.added.append(item)

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def rollback(self):
        return None

    async def refresh(self, item):
        if getattr(item, "id", None) is None:
            item.id = uuid.uuid4()
        now = datetime.now(timezone.utc)
        if getattr(item, "created_at", None) is None:
            item.created_at = now
        if getattr(item, "updated_at", None) is None:
            item.updated_at = now


def sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def template_write(template: Template, **overrides):
    values = {
        "name": template.name,
        "alias": template.alias,
        "subject": template.subject,
        "html": template.html,
        "react_source": template.react_source,
        "text": template.text,
        "from_name": template.from_name,
        "from_email": template.from_email,
        "reply_to": template.reply_to,
        "preview_text": template.preview_text,
        "status": "draft",
        "variables": template.variables,
        "document": template.document,
    }
    values.update(overrides)
    return TemplateWrite.model_validate(values)


def version_from(template: Template, version: int, **overrides) -> TemplateVersion:
    values = {
        "id": uuid.uuid4(),
        "template_id": template.id,
        "user_id": template.user_id,
        "version": version,
        "name": template.name,
        "alias": template.alias,
        "subject": template.subject,
        "html": template.html,
        "react_source": template.react_source,
        "text": template.text,
        "from_name": template.from_name,
        "from_email": template.from_email,
        "reply_to": template.reply_to,
        "preview_text": template.preview_text,
        "variables": template.variables,
        "document": template.document,
        "created_at": datetime.now(timezone.utc),
    }
    values.update(overrides)
    return TemplateVersion(**values)


async def test_idempotent_replay_returns_original_without_new_log() -> None:
    template = make_template()
    user = SimpleNamespace(id=template.user_id, is_active=True, email="owner@example.com")
    api_key = SimpleNamespace(id=uuid.uuid4(), user_id=user.id, mode="live")
    payload = make_payload(idempotency_key="otp-request-1")
    existing = EmailLog(
        id=uuid.uuid4(),
        user_id=user.id,
        api_key_id=api_key.id,
        message_id="original-message",
        from_address="AZENCE <no-reply@azence.io>",
        to_addresses=["client@example.com"],
        subject="Code {{code}}",
        status=EmailStatus.SENT,
        template_alias="azence-otp-fr",
        template_version=2,
        idempotency_scope=sha(f"{user.id}:{api_key.id}"),
        idempotency_key_hash=sha("otp-request-1"),
        request_fingerprint=send_service._request_fingerprint(payload),
        tags={},
    )
    db = QueueSession(execute_values=[None, existing], get_value=user)

    result = await send_service.accept_send(db, api_key, payload)  # type: ignore[arg-type]

    assert result.created is False
    assert result.idempotent_replay is True
    assert result.log.message_id == "original-message"
    assert db.added == []


async def test_idempotency_key_reuse_with_different_request_conflicts() -> None:
    template = make_template()
    user = SimpleNamespace(id=template.user_id, is_active=True, email="owner@example.com")
    api_key = SimpleNamespace(id=uuid.uuid4(), user_id=user.id, mode="live")
    payload = make_payload(idempotency_key="otp-request-1")
    existing = EmailLog(
        id=uuid.uuid4(),
        user_id=user.id,
        api_key_id=api_key.id,
        message_id="original-message",
        from_address="AZENCE <no-reply@azence.io>",
        to_addresses=["client@example.com"],
        subject="Code {{code}}",
        status=EmailStatus.SENT,
        idempotency_scope=sha(f"{user.id}:{api_key.id}"),
        idempotency_key_hash=sha("otp-request-1"),
        request_fingerprint="different",
        tags={},
    )
    db = QueueSession(execute_values=[None, existing], get_value=user)

    with pytest.raises(send_service.SendError) as caught:
        await send_service.accept_send(db, api_key, payload)  # type: ignore[arg-type]

    assert caught.value.status_code == 409


def test_idempotency_key_and_tags_are_validated() -> None:
    with pytest.raises(ValidationError, match="Idempotency key"):
        make_payload(idempotency_key="has space")
    with pytest.raises(ValidationError, match="At most 20 tags"):
        make_payload(tags={f"k{i}": "v" for i in range(21)})


async def test_external_send_uses_published_snapshot_not_draft_changes() -> None:
    template = make_template(
        subject="Draft {{code}}",
        html="<p>Draft {{code}}</p>",
        text="Draft {{code}}",
        status="published",
        published_version=2,
    )
    snapshot = version_from(
        template,
        2,
        subject="Published {{code}}",
        html="<p>Published {{code}} {{prenom}} {{duree_minutes}}</p>",
        text="Published {{code}} {{prenom}} {{duree_minutes}}",
    )
    payload = make_payload()
    db = QueueSession(execute_values=[template, snapshot])

    rendered = await resolve_template_send(db, user_id=template.user_id, payload=payload)

    assert payload.subject == "Published 123456"
    assert rendered.template_version == 2
    assert rendered.log_subject == "Published {{code}}"


async def test_console_test_can_render_saved_draft() -> None:
    template = make_template(status="draft", published_version=None)
    payload = make_payload()
    db = QueueSession(get_value=template)

    rendered = await resolve_template_test(
        db,
        user_id=template.user_id,
        template_id=template.id,
        source_kind="draft",
        version=None,
        payload=payload,
    )

    assert rendered.template_alias == "azence-otp-fr"
    assert rendered.template_version is None
    assert payload.subject == "Code 123456 pour Alpha"


async def test_saving_draft_keeps_published_version_live() -> None:
    template = make_template(status="published", published_version=1)
    template.created_at = datetime.now(timezone.utc)
    template.updated_at = datetime.now(timezone.utc)
    published = version_from(template, 1)
    user = SimpleNamespace(id=template.user_id)
    db = QueueSession(
        execute_values=[published],
        scalar_values=[1],
        get_value=template,
    )

    saved = await template_service.update_template(
        db,  # type: ignore[arg-type]
        user,  # type: ignore[arg-type]
        template.id,
        template_write(template, subject="New draft {{code}}", status="draft"),
    )

    assert saved.published_version == 1
    assert saved.has_unpublished_changes is True
    assert db.added == []


async def test_publish_creates_new_immutable_version() -> None:
    template = make_template(status="published", published_version=1)
    template.created_at = datetime.now(timezone.utc)
    template.updated_at = datetime.now(timezone.utc)
    published = version_from(template, 1)
    expected_v2 = version_from(template, 2, subject="New published {{code}}")
    user = SimpleNamespace(id=template.user_id)
    db = QueueSession(
        execute_values=[published, expected_v2],
        scalar_values=[1, 2],
        get_value=template,
    )

    saved = await template_service.update_template(
        db,  # type: ignore[arg-type]
        user,  # type: ignore[arg-type]
        template.id,
        template_write(template, subject="New published {{code}}", status="published"),
    )

    assert saved.published_version == 2
    assert saved.latest_version == 2
    assert len(db.added) == 1
    assert db.added[0].version == 2
    assert db.added[0].subject == "New published {{code}}"


async def test_rollback_republishes_old_content_as_new_version() -> None:
    template = make_template(
        subject="Current {{code}}",
        status="published",
        published_version=2,
    )
    template.created_at = datetime.now(timezone.utc)
    template.updated_at = datetime.now(timezone.utc)
    old = version_from(template, 1, subject="Old {{code}}")
    expected_v3 = version_from(template, 3, subject="Old {{code}}")
    user = SimpleNamespace(id=template.user_id)
    db = QueueSession(
        execute_values=[old, expected_v3],
        scalar_values=[2, 3],
        get_value=template,
    )

    saved = await template_service.rollback_template(
        db,  # type: ignore[arg-type]
        user,  # type: ignore[arg-type]
        template.id,
        1,
    )

    assert saved.subject == "Old {{code}}"
    assert saved.published_version == 3
    assert db.added[0].version == 3


async def test_unpublish_stops_published_version() -> None:
    template = make_template(status="published", published_version=2)
    template.created_at = datetime.now(timezone.utc)
    template.updated_at = datetime.now(timezone.utc)
    user = SimpleNamespace(id=template.user_id)
    db = QueueSession(execute_values=[None], scalar_values=[2], get_value=template)

    saved = await template_service.unpublish_template(
        db,  # type: ignore[arg-type]
        user,  # type: ignore[arg-type]
        template.id,
    )

    assert saved.status == "draft"
    assert saved.published_version is None
    assert saved.latest_version == 2


async def test_delivery_webhook_carries_template_version_and_tags(monkeypatch) -> None:
    log = EmailLog(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        message_id="envoy-message",
        ses_message_id="provider-message",
        provider="ses",
        from_address="AZENCE <no-reply@azence.io>",
        to_addresses=["client@example.com"],
        subject="Code {{code}}",
        status=EmailStatus.SENT,
        template_alias="azence-otp-fr",
        template_version=4,
        tags={"flow": "login"},
    )
    events = []

    async def fake_deliver(_db, _user_id, event, data):
        events.append((event, data))

    async def fake_realtime(*_args, **_kwargs):
        return None

    monkeypatch.setattr(delivery_events, "deliver_user_event", fake_deliver)
    monkeypatch.setattr(delivery_events, "realtime_publish", fake_realtime)
    db = QueueSession(scalar_values=[log])

    await delivery_events.apply_delivery_event(
        db,  # type: ignore[arg-type]
        provider="ses",
        kind="delivered",
        provider_message_id="provider-message",
        recipients=["client@example.com"],
        raw={},
    )

    assert events[0][0] == "email.delivered"
    assert events[0][1]["message_id"] == "envoy-message"
    assert events[0][1]["template"] == "azence-otp-fr"
    assert events[0][1]["template_version"] == 4
    assert events[0][1]["tags"] == {"flow": "login"}


def test_runtime_schema_is_idempotent_and_backfills_published_templates() -> None:
    joined = "\n".join(SCHEMA_0026_STATEMENTS)
    assert "CREATE TABLE IF NOT EXISTS template_versions" in joined
    assert "uq_email_logs_idempotency" in joined
    assert "INSERT INTO template_versions" in joined
    assert "published_version = 1" in joined


async def test_draft_alias_is_not_live_before_publish() -> None:
    template = make_template(alias="new-draft-slug", status="published", published_version=1)
    snapshot = version_from(template, 1, alias="azence-otp-fr")
    db = QueueSession(execute_values=[template, snapshot])

    with pytest.raises(Exception) as caught:
        await resolve_template_send(
            db,  # type: ignore[arg-type]
            user_id=template.user_id,
            payload=make_payload(template="new-draft-slug"),
        )

    assert getattr(caught.value, "status_code", None) == 404


async def test_console_test_quota_without_api_key() -> None:
    user = SimpleNamespace(
        id=uuid.uuid4(),
        daily_send_quota=100,
        monthly_send_quota=1000,
    )
    db = QueueSession(execute_values=[(0, 0, 0, 0)])

    await send_service._enforce_quota(db, user, None)  # type: ignore[arg-type]
