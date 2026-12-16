"""Direct SMTP email delivery for generated PDF reports and error notices."""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from .config import SmtpConfig

ENTITY_LABELS = {
    "audits": "Аудиты",
    "management-tools": "Инструменты для руководителей",
}


def _send_email(smtp_cfg: SmtpConfig, msg: EmailMessage) -> None:
    """Send an EmailMessage using STARTTLS or SMTPS."""
    tls_ctx = ssl.create_default_context()
    if smtp_cfg.use_ssl:
        with smtplib.SMTP_SSL(smtp_cfg.host, smtp_cfg.port, context=tls_ctx, timeout=30) as srv:
            if smtp_cfg.username:
                srv.login(smtp_cfg.username, smtp_cfg.password)
            srv.send_message(msg)
        return

    with smtplib.SMTP(smtp_cfg.host, smtp_cfg.port, timeout=30) as srv:
        if smtp_cfg.use_tls:
            srv.starttls(context=tls_ctx)
        if smtp_cfg.username:
            srv.login(smtp_cfg.username, smtp_cfg.password)
        srv.send_message(msg)


def send_report_email(
    smtp_cfg: SmtpConfig,
    recipient: str,
    pdf_path: Path,
    context: dict[str, Any],
) -> None:
    """Send the generated PDF report as an email attachment via SMTP."""
    doc_title = context.get("doc_title", "Отчёт БРИЗ")
    parent = context.get("parent") or {}
    briz_url = parent.get("url", "")
    department = parent.get("department", "—")
    period = parent.get("period", "—")

    msg = EmailMessage()
    msg["Subject"] = f"БРИЗ: {doc_title}"
    msg["From"] = smtp_cfg.mail_from
    msg["To"] = recipient

    lines = [
        f"Во вложении сформированный PDF-отчёт: {doc_title}.",
        f"Подразделение: {department}",
        f"Период / дата: {period}",
    ]
    if briz_url:
        lines.append(f"Запись в БРИЗ: {briz_url}")
    lines.append("")
    lines.append("Письмо сформировано автоматически.")
    msg.set_content("\n".join(lines))

    pdf_bytes = pdf_path.read_bytes()
    msg.add_attachment(
        pdf_bytes,
        maintype="application",
        subtype="pdf",
        filename=pdf_path.name,
    )

    _send_email(smtp_cfg, msg)


def send_error_email(
    smtp_cfg: SmtpConfig,
    recipient: str,
    entity_type: str,
    number: str,
    reason: str,
) -> None:
    """Notify the requester via email if report generation failed."""
    section_label = ENTITY_LABELS.get(entity_type, entity_type)

    msg = EmailMessage()
    msg["Subject"] = f"БРИЗ: не удалось сформировать отчёт № {number}"
    msg["From"] = smtp_cfg.mail_from
    msg["To"] = recipient

    lines = [
        f"Не удалось сформировать PDF-отчёт по запросу:",
        f"Раздел: {section_label}",
        f"Номер записи: {number}",
        f"Причина: {reason}",
        "",
        "Проверьте корректность номера и выбранного раздела (Аудиты / Инструменты для руководителей) и повторите запрос.",
        "",
        "Письмо сформировано автоматически.",
    ]
    msg.set_content("\n".join(lines))

    _send_email(smtp_cfg, msg)
