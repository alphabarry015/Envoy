from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.models.template import Template
from app.schemas.email import EmailSendRequest
from app.services import send as send_service
from app.services.template_send import TemplateSendError, resolve_template_send


class FakeResult:
    def __init__(self, value: object) -> None:
        self.value = value

    def scalar_one_or_none(self) -> object:
        return self.value

    def one(self) -> object:
        return self.value

    def scalars(self) -> "FakeResult":
        return self

    def all(self) -> list[object]:
        return []


class FakeSession:
    def __init__(self, template: Template | None = None, user: object | None = None) -> None:
        self.template = template
        self.user = user
        self.statements: list[object] = []
        self.added: list[object] = []

    async def execute(self, statement: object, *_args: object, **_kwargs: object) -> FakeResult:
        self.statements.append(statement)
        if len(self.statements) == 1:
            return FakeResult(self.template)
        return FakeResult(None)

    async def get(self, _model: object, _id: object) -> object | None:
        return self.user

    def add(self, item: object) -> None:
        self.added.append(item)

    async def commit(self) -> None:
        return None

    async def refresh(self, item: object) -> None:
        if getattr(item, "id", None) is None:
            item.id = uuid.uuid4()  # type: ignore[attr-defined]


def make_template(**overrides: object) -> Template:
    values: dict[str, object] = {
        "id": uuid.uuid4(),
        "user_id": uuid.uuid4(),
        "name": "OTP",
        "alias": "azence-otp-fr",
        "subject": "Code {{code}} pour {{prenom}}",
        "html": "<p>Bonjour {{prenom}}, code <strong>{{code}}</strong> pendant {{duree_minutes}} min.</p>",
        "react_source": "",
        "text": "Bonjour {{prenom}}, code {{code}} pendant {{duree_minutes}} min.",
        "from_name": "AZENCE",
        "from_email": "no-reply@azence.io",
        "reply_to": "contact@azence.io",
        "preview_text": "",
        "status": "published",
        "variables": [
            {"name": "prenom", "type": "string", "fallback": ""},
            {"name": "code", "type": "string", "fallback": ""},
            {"name": "duree_minutes", "type": "number", "fallback": ""},
        ],
        "document": None,
    }
    values.update(overrides)
    return Template(**values)


def make_payload(**overrides: object) -> EmailSendRequest:
    body: dict[str, object] = {
        "to": ["client@example.com"],
        "template": "azence-otp-fr",
        "variables": {"prenom": "Alpha", "code": "123456", "duree_minutes": 10},
    }
    body.update(overrides)
    return EmailSendRequest.model_validate(body)


async def test_published_template_renders_subject_html_text_and_defaults() -> None:
    template = make_template()
    payload = make_payload()
    db = FakeSession(template)

    rendered = await resolve_template_send(db, user_id=template.user_id, payload=payload)

    assert payload.subject == "Code 123456 pour Alpha"
    assert payload.html is not None and "<strong>123456</strong>" in payload.html
    assert payload.text == "Bonjour Alpha, code 123456 pendant 10 min."
    assert payload.from_address == "AZENCE <no-reply@azence.io>"
    assert [str(item) for item in payload.reply_to or []] == ["contact@azence.io"]
    assert rendered.log_html is not None and "{{code}}" in rendered.log_html
    assert "123456" not in rendered.log_html
    statement = str(db.statements[0].compile(compile_kwargs={"literal_binds": True}))  # type: ignore[attr-defined]
    assert "templates.user_id" in statement
    assert "templates.alias" in statement


async def test_html_values_are_escaped_but_text_and_subject_are_raw() -> None:
    template = make_template()
    payload = make_payload(
        variables={
            "prenom": "<script>alert(1)</script>",
            "code": "123456",
            "duree_minutes": 10,
        }
    )

    await resolve_template_send(FakeSession(template), user_id=template.user_id, payload=payload)

    assert payload.html is not None
    assert "<script>" not in payload.html
    assert "&lt;script&gt;" in payload.html
    assert payload.text is not None and "<script>alert(1)</script>" in payload.text
    assert payload.subject is not None and "123456" in payload.subject


async def test_missing_variable_refused_with_names_only() -> None:
    template = make_template()
    payload = make_payload(variables={"prenom": "Alpha"})

    with pytest.raises(TemplateSendError) as caught:
        await resolve_template_send(
            FakeSession(template), user_id=template.user_id, payload=payload
        )

    assert caught.value.status_code == 422
    assert caught.value.detail == "Missing template variables: code, duree_minutes."


async def test_empty_string_and_extra_variable_are_accepted() -> None:
    template = make_template(
        subject="Litige {{reference}}",
        html="<p>{{decision}}</p>",
        text="{{decision}}",
        variables=[
            {"name": "reference", "type": "string", "fallback": ""},
            {"name": "decision", "type": "string", "fallback": ""},
        ],
    )
    payload = make_payload(
        variables={"reference": "L-1", "decision": "", "extra": {"ignored": True}}
    )

    await resolve_template_send(FakeSession(template), user_id=template.user_id, payload=payload)

    assert payload.subject == "Litige L-1"
    assert payload.html == "<p></p>"


async def test_nonempty_fallback_is_used() -> None:
    template = make_template(
        subject="Bonjour {{prenom}}",
        html="<p>{{prenom}}</p>",
        text="{{prenom}}",
        variables=[{"name": "prenom", "type": "string", "fallback": "à vous"}],
    )
    payload = make_payload(variables={})

    await resolve_template_send(FakeSession(template), user_id=template.user_id, payload=payload)

    assert payload.subject == "Bonjour à vous"


@pytest.mark.parametrize("value", [None, {"x": 1}, ["x"]])
async def test_invalid_variable_types_refused(value: object) -> None:
    template = make_template()
    payload = make_payload(
        variables={"prenom": value, "code": "123456", "duree_minutes": 10}
    )

    with pytest.raises(TemplateSendError, match="Invalid value"):
        await resolve_template_send(
            FakeSession(template), user_id=template.user_id, payload=payload
        )


async def test_unknown_and_draft_templates_refused() -> None:
    payload = make_payload()
    with pytest.raises(TemplateSendError) as unknown:
        await resolve_template_send(FakeSession(None), user_id=uuid.uuid4(), payload=payload)
    assert unknown.value.status_code == 404

    draft = make_template(status="draft")
    with pytest.raises(TemplateSendError) as unpublished:
        await resolve_template_send(
            FakeSession(draft), user_id=draft.user_id, payload=make_payload()
        )
    assert unpublished.value.status_code == 422
    assert unpublished.value.detail == "Template is not published."


async def test_request_overrides_win_over_template_defaults() -> None:
    template = make_template()
    payload = make_payload(
        subject="Sujet {{code}}",
        **{"from": "Autre <hello@azence.io>"},
        reply_to="support@azence.io",
    )

    await resolve_template_send(FakeSession(template), user_id=template.user_id, payload=payload)

    assert payload.subject == "Sujet 123456"
    assert payload.from_address == "Autre <hello@azence.io>"
    assert [str(item) for item in payload.reply_to or []] == ["support@azence.io"]


def test_template_and_html_together_refused() -> None:
    with pytest.raises(ValidationError, match="either template or html/text"):
        make_payload(html="<p>Direct</p>")


def test_raw_html_send_contract_is_unchanged() -> None:
    payload = EmailSendRequest.model_validate(
        {"to": "client@example.com", "subject": "Hi", "html": "<p>Hello</p>"}
    )
    assert payload.template is None
    assert payload.subject == "Hi"
    assert payload.html == "<p>Hello</p>"


async def test_accept_send_logs_placeholders_not_variable_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    template = make_template()
    user = SimpleNamespace(
        id=template.user_id,
        is_active=True,
        email="owner@example.com",
        daily_send_quota=None,
        monthly_send_quota=None,
    )
    api_key = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user.id,
        mode="sandbox",
        daily_quota=None,
        monthly_quota=None,
    )
    db = FakeSession(template, user)
    events: list[tuple[str, dict[str, str | None]]] = []

    async def fake_choose_sender(*_args: object, **_kwargs: object) -> tuple[str, None]:
        return "AZENCE <no-reply@azence.io>", None

    async def fake_suppressed(*_args: object, **_kwargs: object) -> list[str]:
        return []

    async def fake_deliver(
        _db: object,
        _user_id: object,
        event: str,
        data: dict[str, str | None],
    ) -> None:
        events.append((event, data))

    monkeypatch.setattr(send_service, "_choose_sender", fake_choose_sender)
    monkeypatch.setattr(send_service, "_suppressed", fake_suppressed)
    monkeypatch.setattr(send_service, "deliver_user_event", fake_deliver)

    payload = make_payload(tags={"flow": "login"})
    result = await send_service.accept_send(db, api_key, payload)  # type: ignore[arg-type]
    log = result.log

    assert payload.html is not None and "123456" in payload.html
    assert log.html is not None and "{{code}}" in log.html
    assert "123456" not in log.html
    assert "123456" not in log.subject
    assert events[0][0] == "email.sent"
    assert result.created is True
    assert log.template_alias == "azence-otp-fr"
    assert log.template_id == template.id
    assert log.tags == {"flow": "login"}
    assert events[0][1]["template"] == "azence-otp-fr"
    assert events[0][1]["tags"] == {"flow": "login"}
    assert "123456" not in str(events)


async def test_preview_text_is_rendered_and_injected_hidden() -> None:
    template = make_template(preview_text="Code pour {{prenom}}")
    payload = make_payload()

    rendered = await resolve_template_send(
        FakeSession(template), user_id=template.user_id, payload=payload
    )

    assert payload.html is not None
    assert "display:none" in payload.html
    assert "Code pour Alpha" in payload.html
    assert rendered.log_html is not None
    assert "Code pour {{prenom}}" in rendered.log_html
    assert "Code pour Alpha" not in rendered.log_html
