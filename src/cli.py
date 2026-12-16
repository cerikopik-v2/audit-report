"""Command-line entry point for generating БРИЗ PDF reports."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from .briz_client import VALID_ENTITY_TYPES, BrizApiError, BrizClient
from .config import PROJECT_ROOT, BrizConfig, SmtpConfig
from .mailer import send_error_email, send_report_email
from .models import build_report_context
from .pdf_renderer import render_pdf


def _normalize_number(raw: str) -> str:
    """Strip prefixes like '№', '#', 'АУД-' while preserving digits."""
    cleaned = str(raw).strip()
    match = re.search(r"\d+", cleaned)
    return match.group(0) if match else cleaned


def _default_output_path(entity_type: str, number: str) -> Path:
    slug = "audit" if entity_type == "audits" else "management_tool"
    safe_num = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in str(number).strip())
    return PROJECT_ROOT / "output" / f"{slug}_{safe_num}.pdf"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Генератор корпоративных PDF-отчётов из системы БРИЗ."
    )
    parser.add_argument(
        "--type",
        dest="entity_type",
        required=True,
        choices=VALID_ENTITY_TYPES,
        help="Тип раздела в БРИЗ: audits или management-tools",
    )
    parser.add_argument(
        "--number",
        required=True,
        help="Номер аудита или инструмента для руководителей",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Путь к итоговому PDF-файлу (по умолчанию output/<type>_<number>.pdf)",
    )
    parser.add_argument(
        "--send-to",
        default=None,
        help="Email получателя для отправки готового PDF по SMTP",
    )
    parser.add_argument(
        "--notify-error",
        action="store_true",
        help="Отправить уведомление об ошибке на --send-to, если запись не найдена или произошёл сбой",
    )
    parser.add_argument(
        "--requester-name",
        default="",
        help="ФИО инициатора запроса (для журнала запуска)",
    )
    parser.add_argument(
        "--dump-json",
        action="store_true",
        help="Сохранить нормализованный контекст отчёта в JSON рядом с PDF",
    )
    parser.add_argument(
        "--save-html",
        action="store_true",
        help="Сохранить промежуточный HTML-файл рядом с PDF",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    record_number = _normalize_number(args.number)
    recipient = args.send_to.strip() if args.send_to else ""

    if args.requester_name:
        print(f"Запрос от: {args.requester_name.strip()} ({args.entity_type} № {record_number})")

    try:
        briz_cfg = BrizConfig.from_env()
        client = BrizClient(briz_cfg)
        raw = client.fetch_full_report_data(args.entity_type, record_number)
        context = build_report_context(raw, briz_cfg.base_url)

        output_path: Path = args.output or _default_output_path(args.entity_type, record_number)
        save_html_path = output_path.with_suffix(".html") if args.save_html else None

        if args.dump_json:
            json_path = output_path.with_suffix(".json")
            json_path.parent.mkdir(parents=True, exist_ok=True)
            json_path.write_text(
                json.dumps(context, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

        render_pdf(context, output_path, save_html_path=save_html_path)
        print(f"PDF сформирован: {output_path}")

        if recipient:
            smtp_cfg = SmtpConfig.from_env()
            send_report_email(smtp_cfg, recipient, output_path, context)
            print(f"Отчёт отправлен на {recipient}")

        return 0
    except (ValueError, BrizApiError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        if recipient and args.notify_error:
            try:
                smtp_cfg = SmtpConfig.from_env()
                send_error_email(smtp_cfg, recipient, args.entity_type, record_number, str(exc))
                print(f"Уведомление об ошибке отправлено на {recipient}", file=sys.stderr)
            except Exception as mail_exc:
                print(f"Не удалось отправить уведомление об ошибке: {mail_exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
