"""Data normalization, Russian status labels, and report context builder."""

from __future__ import annotations

from datetime import datetime
from typing import Any
import urllib.parse

PARENT_STATUS_LABELS: dict[str, tuple[str, str]] = {
    "InProgress": ("В работе", "warn"),
    "Completed": ("Завершён", "ok"),
    "Draft": ("Черновик", "neutral"),
    "Archived": ("В архиве", "neutral"),
}

CHECKLIST_STATUS_LABELS: dict[str, tuple[str, str]] = {
    "InProgress": ("В работе", "warn"),
    "Completed": ("Завершён", "ok"),
    "Draft": ("Черновик", "neutral"),
}

NC_STATUS_LABELS: dict[str, tuple[str, str]] = {
    "Open": ("Открыто", "danger"),
    "Closed": ("Закрыто", "ok"),
    "Archived": ("В архиве", "neutral"),
}

AP_STATUS_LABELS: dict[str, tuple[str, str]] = {
    "InProgress": ("В работе", "warn"),
    "PendingApproval": ("На подтверждении", "info"),
    "Closed": ("Закрыто", "ok"),
    "Rejected": ("Отклонено", "danger"),
}

QUALITY_OR_SAFETY_LABELS: dict[str, str] = {
    "OTPBOOC": "ОТ, ПБ и ООС",
    "Quality": "Качество",
}

LOCATION_TYPE_LABELS: dict[str, str] = {
    "Field": "Месторождение",
    "Settlement": "Населённый пункт",
}

REPEATABILITY_LABELS: dict[str, str] = {
    "Single": "Единичное",
    "Repeating": "Повторяющееся",
    "Systematic": "Системное",
}


def format_date(value: str | None) -> str:
    """Format ISO date or datetime string as DD.MM.YYYY."""
    if not value:
        return "—"
    raw = str(value).strip()
    date_part = raw[:10]
    try:
        dt = datetime.strptime(date_part, "%Y-%m-%d")
        return dt.strftime("%d.%m.%Y")
    except ValueError:
        return raw


def format_datetime(value: str | None) -> str:
    """Format ISO datetime string as DD.MM.YYYY HH:MM."""
    if not value:
        return "—"
    raw = str(value).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(raw)
        return dt.strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return format_date(value)


def format_period(start_date: str | None, end_date: str | None) -> str:
    """Render single date or inclusive date range in Russian."""
    start = format_date(start_date)
    end = format_date(end_date)
    if start == "—" and end == "—":
        return "—"
    if end == "—" or start == end:
        return start
    return f"{start} — {end}"


def _extract_names(items: Any) -> list[str]:
    """Extract display names from lists of {id, name} dicts or plain strings."""
    if not isinstance(items, list):
        return []
    names: list[str] = []
    for item in items:
        if isinstance(item, dict):
            name = item.get("name") or item.get("fullName") or item.get("userName")
            if name:
                names.append(str(name).strip())
        elif isinstance(item, str) and item.strip():
            names.append(item.strip())
    return names


def format_file_size(size_bytes: int | float | None) -> str:
    """Format byte count into a human-readable Russian size string."""
    if not isinstance(size_bytes, (int, float)) or size_bytes < 0:
        return "—"
    if size_bytes < 1024:
        return f"{int(size_bytes)} Б"
    kb = size_bytes / 1024
    if kb < 1024:
        return f"{kb:.0f} КБ" if kb >= 10 else f"{kb:.1f} КБ"
    mb = kb / 1024
    if mb < 1024:
        return f"{mb:.1f} МБ"
    gb = mb / 1024
    return f"{gb:.2f} ГБ"


def format_file_type(mime_type: str | None, file_name: str) -> str:
    """Map MIME type or filename extension to a concise Russian document type."""
    mime = (mime_type or "").lower().strip()
    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""

    if mime == "application/pdf" or ext == "pdf":
        return "PDF"
    if mime.startswith("image/") or ext in {"jpg", "jpeg", "png", "gif", "webp", "bmp", "svg"}:
        return "Изображение"
    if "word" in mime or ext in {"doc", "docx", "rtf", "odt"}:
        return "Word"
    if "excel" in mime or "spreadsheet" in mime or ext in {"xls", "xlsx", "xlsm", "csv", "ods"}:
        return "Excel"
    if "powerpoint" in mime or "presentation" in mime or ext in {"ppt", "pptx", "odp"}:
        return "Презентация"
    if "zip" in mime or "rar" in mime or "7z" in mime or ext in {"zip", "rar", "7z", "tar", "gz"}:
        return "Архив"
    if mime.startswith("text/") or ext == "txt":
        return "Текст"
    return ext.upper() if ext else "Файл"


def _extract_files(files: Any, base_url: str) -> list[dict[str, Any]]:
    """Build clickable attachment descriptors via BFF SSO login redirect."""
    if not isinstance(files, list):
        return []
    result: list[dict[str, Any]] = []
    for f in files:
        if not isinstance(f, dict) or not f.get("id"):
            continue
        file_id = str(f["id"])
        file_name = str(f.get("fileName") or f.get("name") or file_id)
        target_url = f"{base_url}/api/files/{file_id}"
        sso_url = f"{base_url}/bff/login?redirect_uri={urllib.parse.quote(target_url, safe='')}"
        result.append(
            {
                "id": file_id,
                "name": file_name,
                "url": sso_url,
                "size_label": format_file_size(f.get("size")),
                "type_label": format_file_type(f.get("mimeType"), file_name),
                "uploaded_at": format_date(f.get("createdAt")) if f.get("createdAt") else "—",
            }
        )
    return result


def _extract_docs(docs: Any) -> list[str]:
    """Normalize internalDocs / externalDocs entries to readable strings."""
    if not isinstance(docs, list):
        return []
    out: list[str] = []
    for d in docs:
        if isinstance(d, str) and d.strip():
            out.append(d.strip())
        elif isinstance(d, dict):
            label = d.get("name") or d.get("title") or d.get("code")
            if label:
                out.append(str(label).strip())
    return out


def _status_badge(value: str | None, mapping: dict[str, tuple[str, str]]) -> dict[str, str]:
    raw = str(value or "")
    label, tone = mapping.get(raw, (raw or "—", "neutral"))
    return {"raw": raw, "label": label, "tone": tone}


def _normalize_reason(reason: dict[str, Any], base_url: str) -> dict[str, Any]:
    rid = str(reason.get("id") or "")
    cause_text = (
        reason.get("rootCauseName")
        or reason.get("customRootCause")
        or "—"
    )
    return {
        "id": rid,
        "number": reason.get("number") or "—",
        "url": f"{base_url}/causes/{rid}" if rid else "",
        "category": reason.get("rootCauseCategoryName") or "—",
        "cause": cause_text,
        "is_employee_violation": bool(reason.get("isEmployeeViolation")),
        "employee_name": reason.get("employeeName") or "",
        "disciplinary_action": reason.get("disciplinaryActionType") or "",
        "compensation_status": reason.get("compensationStatus") or "",
        "compensation_amount": reason.get("compensationAmount"),
        "created_by": reason.get("createdByName") or "",
    }


def _normalize_action_plan(ap: dict[str, Any], base_url: str) -> dict[str, Any]:
    ap_id = str(ap.get("id") or "")
    resp_main = ap.get("responsibleName") or "—"
    resp_add = ap.get("responsibleAdditionalName") or ""
    responsibles = resp_main if not resp_add else f"{resp_main}; доп.: {resp_add}"

    comments_raw = ap.get("comments") or []
    comments: list[str] = []
    if isinstance(comments_raw, list):
        for c in comments_raw:
            if isinstance(c, str) and c.strip():
                comments.append(c.strip())
            elif isinstance(c, dict):
                txt = c.get("text") or c.get("comment") or c.get("message")
                author = c.get("authorName") or c.get("createdByName")
                if txt:
                    comments.append(f"{author}: {txt}" if author else str(txt))

    return {
        "id": ap_id,
        "number": ap.get("number") or "—",
        "url": f"{base_url}/plans/{ap_id}" if ap_id else "",
        "non_conformance_id": ap.get("nonConformanceId"),
        "status": _status_badge(ap.get("status"), AP_STATUS_LABELS),
        "description": ap.get("description") or "—",
        "completion_description": ap.get("completionDescription") or "",
        "responsible": responsibles,
        "responsible_main": resp_main,
        "responsible_additional": resp_add,
        "started_at": format_date(ap.get("startedAt")),
        "due_to": format_date(ap.get("dueTo")),
        "completed_at": format_date(ap.get("completedAt")),
        "confirmed_at": format_date(ap.get("confirmedAt")),
        "completed_by": ap.get("completedByName") or "",
        "confirmed_by": ap.get("confirmedByName") or "",
        "created_by": ap.get("createdByName") or "",
        "files": _extract_files(ap.get("files"), base_url),
        "comments": comments,
    }


def _normalize_checklist(
    cl: dict[str, Any],
    entity_type: str,
    parent_id: str,
    base_url: str,
) -> dict[str, Any]:
    cl_rec_id = str(cl.get("id") or "")
    progress = cl.get("progress") or {}
    answered = progress.get("answered")
    total = progress.get("total")
    nc_count = progress.get("nonConformances")
    nc_pct = progress.get("nonConformancePercent")

    compliance_pct: int | None = None
    if isinstance(nc_pct, (int, float)) and total:
        compliance_pct = max(0, min(100, round(100 - nc_pct)))

    return {
        "id": cl_rec_id,
        "name": cl.get("checklistName") or "Проверочный лист",
        "url": f"{base_url}/{entity_type}/{parent_id}/checklists/{cl_rec_id}" if cl_rec_id else "",
        "status": _status_badge(cl.get("status"), CHECKLIST_STATUS_LABELS),
        "answered": answered,
        "total": total,
        "non_conformances": nc_count,
        "compliance_percent": compliance_pct,
        "started_at": format_date(cl.get("startedAt")),
        "finished_at": format_date(cl.get("finishedAt")),
    }


def build_report_context(raw: dict[str, Any], base_url: str) -> dict[str, Any]:
    """Transform raw БРИЗ API bundle into a presentation-ready template context."""
    base_url = base_url.rstrip("/")
    entity_type = raw["entity_type"]
    summary = raw.get("summary") or {}
    detail = raw.get("detail") or {}
    parent_id = str(detail.get("id") or summary.get("id") or "")
    number = detail.get("number") or summary.get("number") or "—"

    check_type_name = detail.get("checkTypeName") or summary.get("checkTypeName") or "—"
    is_meeting_protocol = "протокол совещания" in check_type_name.lower()

    if is_meeting_protocol:
        doc_title = f"Протокол совещания № {number}"
        doc_short = f"Протокол совещания № {number}"
        module_label = "Инструменты для руководителей"
    elif entity_type == "audits":
        doc_title = f"Отчёт по аудиту № {number}"
        doc_short = f"Аудит № {number}"
        module_label = "Аудиты"
    else:
        doc_title = f"Отчёт по проверке № {number}"
        doc_short = f"Проверка № {number}"
        module_label = "Инструменты для руководителей"

    qos_raw = detail.get("qualityOrSafety") or summary.get("qualityOrSafety")
    qos_label = QUALITY_OR_SAFETY_LABELS.get(str(qos_raw or ""), "")

    loc_type_raw = detail.get("locationType") or summary.get("locationType")
    loc_type_label = LOCATION_TYPE_LABELS.get(str(loc_type_raw or ""), "")
    loc_name = detail.get("locationName") or summary.get("locationName") or ""
    location_display = f"{loc_name} ({loc_type_label})" if loc_name and loc_type_label else (loc_name or "—")

    dept_parts = [p for p in [detail.get("departmentName"), detail.get("departmentLevel2Name")] if p]
    department_display = " / ".join(dept_parts) if dept_parts else "—"

    lead_auditor = (detail.get("leadAuditor") or {}).get("name") or summary.get("leadAuditorName") or ""
    team_names = _extract_names(detail.get("team"))
    initiator = (detail.get("initiator") or {}).get("name") or summary.get("initiatorName") or ""
    participant_names = _extract_names(detail.get("participants"))
    created_by = (detail.get("createdBy") or {}).get("name") or summary.get("createdByName") or "—"
    notified_names = _extract_names(detail.get("notifiedEmployees"))

    checklists = [
        _normalize_checklist(cl, entity_type, parent_id, base_url)
        for cl in (raw.get("checklists") or [])
    ]
    parent_files = _extract_files(raw.get("parent_files"), base_url)

    # Action plans grouped by nonConformanceId + direct plans (managerToolId / unlinked)
    all_aps = [_normalize_action_plan(ap, base_url) for ap in (raw.get("action_plans") or [])]
    aps_by_nc: dict[str, list[dict[str, Any]]] = {}
    direct_aps: list[dict[str, Any]] = []
    for ap in all_aps:
        nc_id = ap.get("non_conformance_id")
        if nc_id:
            aps_by_nc.setdefault(str(nc_id), []).append(ap)
        else:
            direct_aps.append(ap)

    reasons_by_nc_raw = raw.get("reasons_by_nc") or {}
    non_conformances: list[dict[str, Any]] = []
    for nc in raw.get("non_conformances") or []:
        nc_id = str(nc.get("id") or "")
        nc_reasons = [_normalize_reason(r, base_url) for r in reasons_by_nc_raw.get(nc_id, [])]
        nc_aps = aps_by_nc.get(nc_id, [])
        repeat_raw = nc.get("repeatability")
        non_conformances.append(
            {
                "id": nc_id,
                "number": nc.get("number") or "—",
                "url": f"{base_url}/non-conformances/{nc_id}" if nc_id else "",
                "status": _status_badge(nc.get("status"), NC_STATUS_LABELS),
                "classification": nc.get("classificationName") or "—",
                "repeatability": REPEATABILITY_LABELS.get(str(repeat_raw or ""), str(repeat_raw or "—")),
                "detected_at": format_date(nc.get("detectedAt")),
                "closed_at": format_date(nc.get("closedAt")) if nc.get("closedAt") else "",
                "detected_by": nc.get("detectedByName") or "—",
                "detected_by_additional": nc.get("detectedByAdditionalName") or "",
                "supervisor": nc.get("supervisorName") or "—",
                "description": nc.get("description") or "—",
                "question_text": nc.get("questionText") or "",
                "internal_docs": _extract_docs(nc.get("internalDocs")),
                "external_docs": _extract_docs(nc.get("externalDocs")),
                "files": _extract_files(nc.get("files"), base_url),
                "reasons": nc_reasons,
                "action_plans": nc_aps,
            }
        )

    nc_total = len(non_conformances)
    nc_closed = sum(1 for nc in non_conformances if nc["status"]["raw"] == "Closed")
    ap_total = len(all_aps)
    ap_closed = sum(1 for ap in all_aps if ap["status"]["raw"] == "Closed")

    lead_role = "Ведущий аудитор" if entity_type == "audits" else "Инициатор проверки"
    lead_name = lead_auditor if entity_type == "audits" else initiator
    if not lead_name:
        lead_name = created_by

    return {
        "entity_type": entity_type,
        "is_audit": entity_type == "audits",
        "is_management_tool": entity_type == "management-tools",
        "is_meeting_protocol": is_meeting_protocol,
        "module_label": module_label,
        "doc_title": doc_title,
        "doc_short": doc_short,
        "generated_at": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "parent": {
            "id": parent_id,
            "number": number,
            "url": f"{base_url}/{entity_type}/{parent_id}",
            "status": _status_badge(detail.get("status") or summary.get("status"), PARENT_STATUS_LABELS),
            "check_type": check_type_name,
            "quality_or_safety": qos_label,
            "period": format_period(detail.get("startDate"), detail.get("endDate")),
            "department": department_display,
            "department_short": detail.get("departmentName") or "—",
            "location": location_display,
            "organization": detail.get("organizationName") or summary.get("organizationName") or "",
            "meeting_topic": detail.get("meetingTopicName") or summary.get("meetingTopicName") or "",
            "goals": detail.get("goals") or "",
            "results": detail.get("results") or "",
            "lead_auditor": lead_auditor,
            "team": team_names,
            "initiator": initiator,
            "participants": participant_names,
            "created_by": created_by,
            "notified_employees": notified_names,
            "created_at": format_datetime(detail.get("createdAt")),
            "compliance_percent": summary.get("compliancePercent"),
        },
        "stats": {
            "nc_total": nc_total,
            "nc_closed": nc_closed,
            "nc_closed_percent": round((nc_closed / nc_total) * 100) if nc_total else 0,
            "ap_total": ap_total,
            "ap_closed": ap_closed,
            "ap_closed_percent": round((ap_closed / ap_total) * 100) if ap_total else 0,
            "checklists_total": len(checklists),
            "parent_files_total": len(parent_files),
        },
        "parent_files": parent_files,
        "checklists": checklists,
        "non_conformances": non_conformances,
        "direct_action_plans": direct_aps,
        "signatures": {
            "primary_role": lead_role,
            "primary_name": lead_name,
            "secondary_role": "Представитель проверяемого подразделения",
            "secondary_label": detail.get("departmentName") or "Подразделение",
        },
    }
