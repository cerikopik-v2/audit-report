"""HTML rendering with Jinja2 and A4 PDF export via Playwright Chromium."""

from __future__ import annotations

import base64
import html
import mimetypes
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.sync_api import sync_playwright

from .config import PROJECT_ROOT

LOGO_EXTENSIONS = (".png", ".svg", ".jpg", ".jpeg", ".webp")
MIME_OVERRIDES = {
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def find_logo_data_uri(project_root: Path | None = None) -> str | None:
    """Locate a corporate logo in assets/ or root and encode it as a data URI."""
    root = project_root or PROJECT_ROOT
    assets_dir = root / "assets"

    candidates: list[Path] = []
    for ext in LOGO_EXTENSIONS:
        candidates.append(assets_dir / f"logo{ext}")
    if assets_dir.is_dir():
        for p in sorted(assets_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in LOGO_EXTENSIONS:
                candidates.append(p)
    for ext in LOGO_EXTENSIONS:
        candidates.append(root / f"logo{ext}")

    logo_path = next((p for p in candidates if p.is_file()), None)
    if logo_path is None:
        return None

    ext = logo_path.suffix.lower()
    mime = MIME_OVERRIDES.get(ext) or mimetypes.guess_type(logo_path.name)[0] or "image/png"
    encoded = base64.b64encode(logo_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def render_html(context: dict[str, Any], project_root: Path | None = None) -> str:
    """Render the report HTML document from templates/report.html."""
    root = project_root or PROJECT_ROOT
    env = Environment(
        loader=FileSystemLoader(str(root / "templates")),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.get_template("report.html")
    render_ctx = {
        **context,
        "logo_data_uri": find_logo_data_uri(root),
    }
    return template.render(**render_ctx)


def render_pdf(
    context: dict[str, Any],
    output_path: Path,
    save_html_path: Path | None = None,
    project_root: Path | None = None,
) -> Path:
    """Render HTML and print an A4 PDF file using headless Chromium."""
    html_content = render_html(context, project_root=project_root)

    if save_html_path is not None:
        save_html_path.parent.mkdir(parents=True, exist_ok=True)
        save_html_path.write_text(html_content, encoding="utf-8")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc_short_esc = html.escape(str(context.get("doc_short", "Отчёт БРИЗ")))
    generated_esc = html.escape(str(context.get("generated_at", "")))

    header_template = (
        '<div style="width:100%;font-family:\'DejaVu Sans\',Arial,sans-serif;'
        'font-size:7.5pt;color:#64748B;padding:0 13mm;display:flex;'
        'justify-content:space-between;align-items:center;">'
        f'<span>{doc_short_esc}</span>'
        '<span>Система БРИЗ</span>'
        '</div>'
    )
    footer_template = (
        '<div style="width:100%;font-family:\'DejaVu Sans\',Arial,sans-serif;'
        'font-size:7.5pt;color:#64748B;padding:0 13mm;display:flex;'
        'justify-content:space-between;align-items:center;">'
        f'<span>Сформировано: {generated_esc}</span>'
        '<span>Стр. <span class="pageNumber"></span> из <span class="totalPages"></span></span>'
        '</div>'
    )

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.set_content(html_content, wait_until="load")
            page.pdf(
                path=str(output_path),
                format="A4",
                print_background=True,
                display_header_footer=True,
                header_template=header_template,
                footer_template=footer_template,
                margin={
                    "top": "18mm",
                    "bottom": "18mm",
                    "left": "13mm",
                    "right": "13mm",
                },
            )
        finally:
            browser.close()

    return output_path
