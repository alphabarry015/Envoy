from __future__ import annotations

import base64
import re
from datetime import datetime
from typing import Any
from uuid import UUID

from email_validator import EmailNotValidError, validate_email
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

# Vercel caps request bodies at 4.5 MB; base64 adds ~33%.
MAX_ATTACHMENT_BYTES = 3 * 1024 * 1024
MAX_TOTAL_ATTACHMENTS_BYTES = 3 * 1024 * 1024
MAX_RECIPIENTS = 50
MAX_TEMPLATE_VARIABLES = 100
_TEMPLATE_ALIAS = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_FROM_WITH_NAME = re.compile(r"^(?P<name>.*)<(?P<email>[^<>]+)>$")
_CONTENT_TYPE = re.compile(r"^[\w.+-]+/[\w.+-]+$")


def _no_header_breaks(value: str) -> str:
    if any(char in value for char in ("\r", "\n", "\0")):
        raise ValueError("Line breaks are not allowed here.")
    return value


def normalize_from_address(value: str | None) -> str | None:
    if value is None or not str(value).strip():
        return None
    raw = value.strip()
    match = _FROM_WITH_NAME.fullmatch(raw)
    name = ""
    email = raw
    if match:
        name = match.group("name").strip().strip('"')
        email = match.group("email").strip()
    try:
        parsed = validate_email(email, check_deliverability=False)
    except EmailNotValidError as exc:
        raise ValueError("Invalid from address.") from exc
    normalized = parsed.normalized.lower()
    if not name:
        return normalized
    if re.search(r'[",<>]', name):
        name = '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'
    header = f"{name} <{normalized}>"
    if len(header) > 320:
        raise ValueError("From address is too long.")
    return header


class Attachment(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., description="Contenu encodé en Base64")
    content_type: str | None = Field(default="application/octet-stream", max_length=127)

    @field_validator("filename")
    @classmethod
    def safe_filename(cls, value: str) -> str:
        return _no_header_breaks(value)

    @field_validator("content_type")
    @classmethod
    def safe_content_type(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not _CONTENT_TYPE.fullmatch(value.strip()):
            raise ValueError("Invalid content type.")
        return value.strip()

    @field_validator("content")
    @classmethod
    def validate_base64_and_size(cls, value: str) -> str:
        try:
            raw = base64.b64decode(value, validate=True)
        except Exception as exc:
            raise ValueError("Attachment content must be valid Base64") from exc
        if len(raw) > MAX_ATTACHMENT_BYTES:
            raise ValueError("Each attachment must be smaller than 3 MB")
        return value


class EmailSendRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    to: list[EmailStr] = Field(..., min_length=1, max_length=MAX_RECIPIENTS)
    from_address: str | None = Field(default=None, alias="from", max_length=320)
    subject: str | None = Field(default=None, max_length=998)
    html: str | None = None
    text: str | None = None
    template: str | None = Field(default=None, min_length=1, max_length=80)
    variables: dict[str, Any] = Field(default_factory=dict)
    cc: list[EmailStr] | None = Field(default=None, max_length=MAX_RECIPIENTS)
    bcc: list[EmailStr] | None = Field(default=None, max_length=MAX_RECIPIENTS)
    attachments: list[Attachment] | None = Field(default=None, max_length=10)
    reply_to: list[EmailStr] | None = Field(default=None, max_length=5)
    tags: dict[str, str] | None = None
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=200)

    @field_validator("subject")
    @classmethod
    def safe_subject(cls, value: str | None) -> str | None:
        return _no_header_breaks(value) if value is not None else None

    @field_validator("from_address")
    @classmethod
    def valid_from(cls, value: str | None) -> str | None:
        return normalize_from_address(value)

    @field_validator("template")
    @classmethod
    def valid_template(cls, value: str | None) -> str | None:
        if value is None:
            return None
        alias = value.strip().lower()
        if not _TEMPLATE_ALIAS.fullmatch(alias):
            raise ValueError("Template must be a slug using lowercase letters, numbers and dashes.")
        return alias

    @field_validator("variables")
    @classmethod
    def valid_variables(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(value) > MAX_TEMPLATE_VARIABLES:
            raise ValueError(f"At most {MAX_TEMPLATE_VARIABLES} template variables are allowed.")
        for name in value:
            if len(name) > 64 or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                raise ValueError("Invalid template variable name.")
        return value

    @field_validator("idempotency_key")
    @classmethod
    def valid_idempotency_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        key = value.strip()
        if not key or any(char.isspace() or ord(char) < 32 for char in key):
            raise ValueError("Idempotency key must not contain whitespace or control characters.")
        return key

    @field_validator("tags")
    @classmethod
    def valid_tags(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return None
        if len(value) > 20:
            raise ValueError("At most 20 tags are allowed.")
        for key, item in value.items():
            if not key or len(key) > 64 or len(item) > 256:
                raise ValueError("Tag keys must be 1-64 characters and values at most 256.")
            _no_header_breaks(key)
            _no_header_breaks(item)
        return value

    @field_validator("to", "cc", "bcc", "reply_to", mode="before")
    @classmethod
    def coerce_email_list(cls, value: str | list[str] | None) -> list[str] | None:
        if value is None:
            return None
        if isinstance(value, str):
            return [value]
        return value

    @model_validator(mode="after")
    def validate_body_and_attachments(self) -> EmailSendRequest:
        if self.template:
            if self.html or self.text:
                raise ValueError("Provide either template or html/text, not both")
        else:
            if self.variables:
                raise ValueError("Template variables require a template slug")
            if not self.subject or not self.subject.strip():
                raise ValueError("Subject is required when no template is provided")
            if not self.html and not self.text:
                raise ValueError("Either html or text must be provided")
        recipients = len(self.to) + len(self.cc or []) + len(self.bcc or [])
        if recipients > MAX_RECIPIENTS:
            raise ValueError(f"At most {MAX_RECIPIENTS} recipients per email (to + cc + bcc).")
        if self.attachments:
            total = 0
            for attachment in self.attachments:
                total += len(base64.b64decode(attachment.content))
            if total > MAX_TOTAL_ATTACHMENTS_BYTES:
                raise ValueError("Total attachments size must be smaller than 3 MB")
        return self


class EmailSendResponse(BaseModel):
    message_id: str
    status: str = "queued"
    template: str | None = None
    template_version: int | None = None
    idempotent_replay: bool = False


class SNSNotification(BaseModel):
    """Enveloppe AWS SNS reçue sur /api/v1/webhooks/ses."""

    Type: str
    MessageId: str
    TopicArn: str | None = None
    Subject: str | None = None
    Message: str | dict[str, Any] = ""
    Timestamp: str | None = None
    SignatureVersion: str | None = None
    Signature: str | None = None
    SigningCertURL: str | None = None
    UnsubscribeURL: str | None = None
    SubscribeURL: str | None = None
    Token: str | None = None


class EmailLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    message_id: str
    ses_message_id: str | None = None
    from_address: str
    to_addresses: list[str]
    subject: str
    status: str
    created_at: datetime
