from __future__ import annotations

import html
import math
import re
from dataclasses import dataclass
from datetime import date, datetime
from html.parser import HTMLParser
from typing import Any
from uuid import UUID

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.template import Template, TemplateVersion
from app.schemas.email import EmailSendRequest, normalize_from_address

_PLACEHOLDER = re.compile(r"{{\s*([A-Za-z_][A-Za-z0-9_]*)\s*}}")
_DANGEROUS_URL = re.compile(r"^\s*(?:javascript|vbscript|data\s*:\s*text/html)\s*:", re.IGNORECASE)
_URL_VARIABLE = re.compile(r"(?:^|_)(?:lien|link|url|href)(?:_|$)", re.IGNORECASE)


class TemplateSendError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


@dataclass(frozen=True)
class RenderedTemplateSend:
    template: Template
    template_id: UUID
    template_alias: str
    template_version: int | None
    subject: str
    html: str | None
    text: str | None
    log_subject: str
    log_html: str | None
    log_text: str | None


def _declared_variables(template: Template | TemplateVersion) -> dict[str, dict[str, Any]]:
    declared: dict[str, dict[str, Any]] = {}
    for item in template.variables or []:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        if isinstance(name, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            declared[name] = item
    return declared


def _placeholder_names(*values: str | None) -> set[str]:
    names: set[str] = set()
    for value in values:
        if value:
            names.update(_PLACEHOLDER.findall(value))
    return names


def _value_to_text(name: str, value: Any, declared_type: str | None) -> str:
    if value is None or isinstance(value, (dict, list, tuple, set)):
        raise TemplateSendError(422, f"Invalid value for template variable: {name}.")
    if isinstance(value, bool):
        if declared_type == "number":
            raise TemplateSendError(422, f"Invalid value for template variable: {name}.")
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise TemplateSendError(422, f"Invalid value for template variable: {name}.")
        if declared_type == "date":
            raise TemplateSendError(422, f"Invalid value for template variable: {name}.")
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if not isinstance(value, str):
        raise TemplateSendError(422, f"Invalid value for template variable: {name}.")
    if len(value) > 20_000:
        raise TemplateSendError(422, f"Template variable is too long: {name}.")
    if declared_type == "number":
        try:
            number = float(value)
        except ValueError:
            raise TemplateSendError(
                422, f"Invalid value for template variable: {name}."
            ) from None
        if not math.isfinite(number):
            raise TemplateSendError(422, f"Invalid value for template variable: {name}.")
    if declared_type == "date" and value:
        try:
            date.fromisoformat(value[:10])
        except ValueError:
            raise TemplateSendError(
                422, f"Invalid value for template variable: {name}."
            ) from None
    if _URL_VARIABLE.search(name) and _DANGEROUS_URL.match(value):
        raise TemplateSendError(422, f"Invalid value for template variable: {name}.")
    return value


def _render(value: str | None, values: dict[str, str], *, escape_html: bool) -> str | None:
    if value is None:
        return None

    def replace(match: re.Match[str]) -> str:
        rendered = values[match.group(1)]
        return html.escape(rendered, quote=True) if escape_html else rendered

    return _PLACEHOLDER.sub(replace, value)


class _TextExtractor(HTMLParser):
    _BLOCKS = {"p", "div", "section", "article", "header", "footer", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6"}
    _SKIP = {"head", "style", "script"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._SKIP:
            self._skip_depth += 1
        elif not self._skip_depth and (tag in self._BLOCKS or tag == "br"):
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif not self._skip_depth and tag in self._BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            self.parts.append(data)


def _inject_preview(html_body: str | None, preview: str | None) -> str | None:
    if not html_body or not preview:
        return html_body
    hidden = (
        '<div style="display:none;max-height:0;overflow:hidden;opacity:0;' 
        'mso-hide:all;">'
        f"{preview}</div>"
    )
    body = re.search(r"<body\b[^>]*>", html_body, flags=re.IGNORECASE)
    if body:
        return html_body[: body.end()] + hidden + html_body[body.end() :]
    return hidden + html_body


def html_to_text(value: str) -> str:
    parser = _TextExtractor()
    parser.feed(value)
    lines = [" ".join(line.split()) for line in "".join(parser.parts).splitlines()]
    return "\n".join(line for line in lines if line).strip()


async def _published_snapshot(
    db: AsyncSession, template: Template
) -> tuple[Template | TemplateVersion, int | None]:
    if template.published_version is None:
        if template.status != "published":
            raise TemplateSendError(422, "Template is not published.")
        return template, None
    result = await db.execute(
        select(TemplateVersion).where(
            TemplateVersion.template_id == template.id,
            TemplateVersion.user_id == template.user_id,
            TemplateVersion.version == template.published_version,
        )
    )
    snapshot = result.scalar_one_or_none()
    if snapshot is None:
        raise TemplateSendError(422, "Published template version is missing.")
    return snapshot, snapshot.version


def _render_snapshot(
    *,
    template: Template,
    source: Template | TemplateVersion,
    version: int | None,
    payload: EmailSendRequest,
) -> RenderedTemplateSend:
    subject_source = payload.subject if payload.subject is not None else source.subject
    html_source = source.html or None
    text_source = source.text or None
    if not subject_source or not subject_source.strip():
        raise TemplateSendError(422, "Template subject is empty.")
    if not html_source and not text_source:
        raise TemplateSendError(422, "Template body is empty.")

    declared = _declared_variables(source)
    preview_source = source.preview_text or None
    if preview_source and html_source and preview_source in html_source:
        preview_source = None
    required = _placeholder_names(subject_source, html_source, text_source, preview_source)
    supplied = payload.variables or {}
    values: dict[str, str] = {}
    missing: list[str] = []
    for name in sorted(required):
        declaration = declared.get(name, {})
        declared_type = declaration.get("type")
        if name in supplied:
            values[name] = _value_to_text(name, supplied[name], declared_type)
            continue
        fallback = declaration.get("fallback")
        if isinstance(fallback, str) and fallback != "":
            values[name] = _value_to_text(name, fallback, declared_type)
        else:
            missing.append(name)
    if missing:
        raise TemplateSendError(
            422,
            "Missing template variables: " + ", ".join(missing) + ".",
        )

    subject = _render(subject_source, values, escape_html=False) or ""
    if not subject.strip() or len(subject) > 998 or any(char in subject for char in "\r\n\0"):
        raise TemplateSendError(422, "Rendered template subject is invalid.")
    rendered_html = _inject_preview(
        _render(html_source, values, escape_html=True),
        _render(preview_source, values, escape_html=True),
    )
    rendered_text = _render(text_source, values, escape_html=False)
    if rendered_text is None and rendered_html:
        rendered_text = html_to_text(rendered_html) or None

    log_html = _inject_preview(html_source, preview_source)
    log_text = text_source
    if log_text is None and log_html:
        log_text = html_to_text(log_html) or None

    if not payload.from_address and source.from_email:
        sender = (
            f"{source.from_name} <{source.from_email}>"
            if source.from_name
            else source.from_email
        )
        try:
            payload.from_address = normalize_from_address(sender)
        except ValueError:
            raise TemplateSendError(422, "Template sender is invalid.") from None
    if not payload.reply_to and source.reply_to:
        reply_source = source.reply_to.strip()
        header_match = re.fullmatch(r".*<([^<>]+)>", reply_source)
        if header_match:
            reply_source = header_match.group(1).strip()
        try:
            reply_to = validate_email(reply_source, check_deliverability=False).normalized
        except EmailNotValidError:
            raise TemplateSendError(422, "Template reply-to is invalid.") from None
        payload.reply_to = [reply_to]  # type: ignore[list-item]

    payload.subject = subject
    payload.html = rendered_html
    payload.text = rendered_text
    payload.template = source.alias
    return RenderedTemplateSend(
        template=template,
        template_id=template.id,
        template_alias=source.alias,
        template_version=version,
        subject=subject,
        html=rendered_html,
        text=rendered_text,
        log_subject=subject_source,
        log_html=log_html,
        log_text=log_text,
    )


async def resolve_template_send(
    db: AsyncSession,
    *,
    user_id: UUID,
    payload: EmailSendRequest,
) -> RenderedTemplateSend:
    if not payload.template:
        raise TemplateSendError(422, "Template slug is required.")

    result = await db.execute(
        select(Template).where(
            Template.user_id == user_id,
            Template.alias == payload.template,
        )
    )
    template = result.scalar_one_or_none()
    if template is None:
        # A draft alias change must not break the currently published slug.
        version_result = await db.execute(
            select(TemplateVersion)
            .join(Template, Template.id == TemplateVersion.template_id)
            .where(
                TemplateVersion.user_id == user_id,
                TemplateVersion.alias == payload.template,
                Template.published_version == TemplateVersion.version,
            )
        )
        snapshot = version_result.scalar_one_or_none()
        if snapshot is None:
            raise TemplateSendError(404, "Template not found.")
        template = await db.get(Template, snapshot.template_id)
        if template is None or template.user_id != user_id:
            raise TemplateSendError(404, "Template not found.")
        return _render_snapshot(
            template=template,
            source=snapshot,
            version=snapshot.version,
            payload=payload,
        )

    source, version = await _published_snapshot(db, template)
    if source.alias != payload.template:
        # The draft alias is not live until that draft is published.
        raise TemplateSendError(404, "Template not found.")
    return _render_snapshot(
        template=template,
        source=source,
        version=version,
        payload=payload,
    )


async def resolve_template_test(
    db: AsyncSession,
    *,
    user_id: UUID,
    template_id: UUID,
    source_kind: str,
    version: int | None,
    payload: EmailSendRequest,
) -> RenderedTemplateSend:
    template = await db.get(Template, template_id)
    if template is None or template.user_id != user_id:
        raise TemplateSendError(404, "Template not found.")
    if version is not None:
        result = await db.execute(
            select(TemplateVersion).where(
                TemplateVersion.template_id == template.id,
                TemplateVersion.user_id == user_id,
                TemplateVersion.version == version,
            )
        )
        snapshot = result.scalar_one_or_none()
        if snapshot is None:
            raise TemplateSendError(404, "Template version not found.")
        return _render_snapshot(
            template=template,
            source=snapshot,
            version=snapshot.version,
            payload=payload,
        )
    if source_kind == "published":
        source, published_version = await _published_snapshot(db, template)
        return _render_snapshot(
            template=template,
            source=source,
            version=published_version,
            payload=payload,
        )
    return _render_snapshot(
        template=template,
        source=template,
        version=None,
        payload=payload,
    )
