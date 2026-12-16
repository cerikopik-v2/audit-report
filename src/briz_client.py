"""HTTP client for БРИЗ (briz.burworld.ru) using Keycloak BFF session cookies."""

from __future__ import annotations

import html
import http.client
import http.cookiejar
import json
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .config import BrizConfig

VALID_ENTITY_TYPES = ("audits", "management-tools")
TRANSIENT_HTTP_CODES = {429, 500, 502, 503, 504}
RETRY_BACKOFF_SECONDS = (3, 7)


class BrizApiError(RuntimeError):
    """Raised when БРИЗ API or authentication fails."""


class _TransientBrizError(BrizApiError):
    """Internal marker for transient network/timeout/5xx failures eligible for retry."""


class RecordNotFoundError(BrizApiError):
    """Raised when an audit or management tool with the requested number is not found."""


def _is_transient_exception(exc: BaseException) -> bool:
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in TRANSIENT_HTTP_CODES
    return isinstance(
        exc,
        (
            urllib.error.URLError,
            TimeoutError,
            socket.timeout,
            http.client.HTTPException,
            ConnectionError,
            OSError,
        ),
    )


class BrizClient:
    """Minimal stdlib client for БРИЗ REST API behind Keycloak BFF."""

    def __init__(self, config: BrizConfig, timeout: int = 60, max_retries: int = 3) -> None:
        self.config = config
        self.timeout = timeout
        self.max_retries = max(1, max_retries)
        self._cookie_jar = http.cookiejar.CookieJar()
        ssl_ctx = ssl.create_default_context()
        if not config.ssl_verify:
            ssl_ctx.check_hostname = False
            ssl_ctx.verify_mode = ssl.CERT_NONE
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ssl_ctx),
            urllib.request.HTTPCookieProcessor(self._cookie_jar),
        )
        self._opener.addheaders = [
            ("User-Agent", "AuditReportGenerator/1.0"),
            ("Accept", "application/json, text/html;q=0.9"),
        ]
        self._authenticated = False

    def _retry_delay(self, attempt: int) -> int:
        idx = min(max(attempt - 1, 0), len(RETRY_BACKOFF_SECONDS) - 1)
        return RETRY_BACKOFF_SECONDS[idx]

    def login(self) -> dict[str, Any]:
        """Authenticate against Keycloak BFF and verify the /bff/user profile."""
        for attempt in range(1, self.max_retries + 1):
            self._cookie_jar.clear()
            self._authenticated = False
            try:
                return self._login_once()
            except _TransientBrizError as exc:
                if attempt >= self.max_retries:
                    raise BrizApiError(str(exc)) from exc
                delay = self._retry_delay(attempt)
                print(
                    f"Временный сбой авторизации в БРИЗ (попытка {attempt}/{self.max_retries}): "
                    f"{exc}. Повтор через {delay} с...",
                    file=sys.stderr,
                )
                time.sleep(delay)
        raise BrizApiError("Не удалось авторизоваться в БРИЗ после повторных попыток.")

    def _login_once(self) -> dict[str, Any]:
        redirect_uri = urllib.parse.quote(f"{self.config.base_url}/", safe="")
        login_url = f"{self.config.base_url}/bff/login?redirect_uri={redirect_uri}"

        try:
            resp = self._opener.open(login_url, timeout=self.timeout)
            page = resp.read().decode("utf-8", errors="replace")
        except Exception as exc:
            err_cls = _TransientBrizError if _is_transient_exception(exc) else BrizApiError
            raise err_cls(f"Не удалось открыть страницу входа БРИЗ: {exc}") from exc

        match = re.search(
            r'<form[^>]+id=["\']kc-form-login["\'][^>]+action=["\']([^"\']+)["\']',
            page,
        ) or re.search(r'<form[^>]+action=["\']([^"\']+)["\']', page)
        if not match:
            raise BrizApiError("Не найдена форма авторизации Keycloak на странице входа.")

        action_url = html.unescape(match.group(1))
        payload = urllib.parse.urlencode(
            {
                "username": self.config.username,
                "password": self.config.password,
                "credentialId": "",
            }
        ).encode("utf-8")

        req = urllib.request.Request(action_url, data=payload, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")

        try:
            post_resp = self._opener.open(req, timeout=self.timeout)
            post_body = post_resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            err_cls = _TransientBrizError if exc.code in TRANSIENT_HTTP_CODES else BrizApiError
            raise err_cls(f"Ошибка авторизации Keycloak (HTTP {exc.code}).") from exc
        except Exception as exc:
            err_cls = _TransientBrizError if _is_transient_exception(exc) else BrizApiError
            raise err_cls(f"Сбой отправки учётных данных Keycloak: {exc}") from exc

        if "kc-form-login" in post_body and "Invalid username or password" in post_body:
            raise BrizApiError("Неверный логин или пароль БРИЗ (Keycloak отклонил вход).")

        user = self.get_json("/bff/user")
        if not isinstance(user, dict) or not user.get("id"):
            raise BrizApiError("Авторизация не подтверждена эндпоинтом /bff/user.")
        self._authenticated = True
        return user

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """Execute a GET request with retries on transient errors and parse JSON response."""
        url = f"{self.config.base_url}{path}"
        if params:
            filtered = {k: v for k, v in params.items() if v is not None}
            if filtered:
                url = f"{url}?{urllib.parse.urlencode(filtered, doseq=True)}"

        for attempt in range(1, self.max_retries + 1):
            req = urllib.request.Request(url, method="GET")
            req.add_header("Accept", "application/json")
            try:
                resp = self._opener.open(req, timeout=self.timeout)
                return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                detail = exc.read(300).decode("utf-8", errors="replace")
                if exc.code in TRANSIENT_HTTP_CODES and attempt < self.max_retries:
                    delay = self._retry_delay(attempt)
                    print(
                        f"Временный сбой GET {path} (HTTP {exc.code}, попытка {attempt}/{self.max_retries}). "
                        f"Повтор через {delay} с...",
                        file=sys.stderr,
                    )
                    time.sleep(delay)
                    continue
                raise BrizApiError(f"Ошибка API GET {path}: HTTP {exc.code} {detail}") from exc
            except json.JSONDecodeError as exc:
                raise BrizApiError(f"Некорректный JSON от {path}: {exc}") from exc
            except Exception as exc:
                if _is_transient_exception(exc) and attempt < self.max_retries:
                    delay = self._retry_delay(attempt)
                    print(
                        f"Временный сбой запроса GET {path} (попытка {attempt}/{self.max_retries}): "
                        f"{exc}. Повтор через {delay} с...",
                        file=sys.stderr,
                    )
                    time.sleep(delay)
                    continue
                raise BrizApiError(f"Ошибка запроса GET {path}: {exc}") from exc

        raise BrizApiError(f"Ошибка запроса GET {path}: исчерпаны повторные попытки.")

    def get_paginated(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        page_param: str = "Page",
        limit_param: str = "Limit",
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Fetch all pages for a standard БРИЗ paginated endpoint."""
        all_items: list[dict[str, Any]] = []
        page = 1
        base_params = dict(params or {})

        while True:
            query = {**base_params, page_param: page, limit_param: limit}
            data = self.get_json(path, query)
            if isinstance(data, list):
                all_items.extend(data)
                break
            items = data.get("items") or []
            all_items.extend(items)
            total = data.get("total")
            if not items or len(items) < limit:
                break
            if isinstance(total, int) and len(all_items) >= total:
                break
            page += 1

        return all_items

    def find_by_number(self, entity_type: str, number: int | str) -> dict[str, Any]:
        """Find a parent audit or management tool strictly matching its display number."""
        if entity_type not in VALID_ENTITY_TYPES:
            raise ValueError(f"Неизвестный тип проверки: {entity_type}")

        target = str(number).strip()
        items = self.get_paginated(f"/api/{entity_type}", {"Search": target}, limit=50)
        for item in items:
            if str(item.get("number", "")).strip() == target:
                return item
        raise RecordNotFoundError(
            f"Запись '{entity_type}' с номером {target} не найдена в системе БРИЗ."
        )

    def fetch_full_report_data(self, entity_type: str, number: int | str) -> dict[str, Any]:
        """Fetch parent record, checklists, non-conformances, reasons, and action plans."""
        if not self._authenticated:
            self.login()

        summary = self.find_by_number(entity_type, number)
        record_id = summary["id"]
        detail = self.get_json(f"/api/{entity_type}/{record_id}")

        if entity_type == "audits":
            checklists = self.get_paginated(f"/api/audits/{record_id}/checklists")
            filter_key = "AuditId"
            file_entity_type = "Audit"
        else:
            checklists = self.get_paginated(
                f"/api/management-tools/{record_id}/checklists",
                page_param="page",
                limit_param="limit",
            )
            filter_key = "ManagerToolId"
            file_entity_type = "ManagerTool"

        raw_parent_files = self.get_json(
            "/api/files",
            {"entityType": file_entity_type, "entityId": record_id},
        )
        parent_files = raw_parent_files if isinstance(raw_parent_files, list) else []

        check_type_name = (detail.get("checkTypeName") or "").strip().lower()
        is_meeting_protocol = "протокол совещания" in check_type_name

        nc_details: list[dict[str, Any]] = []
        reasons_by_nc: dict[str, list[dict[str, Any]]] = {}

        if not is_meeting_protocol:
            nc_items = self.get_paginated("/api/non-conformances", {filter_key: record_id})
            for nc in nc_items:
                nc_id = nc["id"]
                nc_detail = self.get_json(f"/api/non-conformances/{nc_id}")
                nc_details.append(nc_detail)

                reason_items = self.get_paginated("/api/reasons", {"NonConformanceId": nc_id})
                enriched_reasons: list[dict[str, Any]] = []
                for r in reason_items:
                    enriched_reasons.append(self.get_json(f"/api/reasons/{r['id']}"))
                reasons_by_nc[nc_id] = enriched_reasons

        ap_items = self.get_paginated("/api/action-plans", {filter_key: record_id})
        ap_details = [self.get_json(f"/api/action-plans/{ap['id']}") for ap in ap_items]

        return {
            "entity_type": entity_type,
            "summary": summary,
            "detail": detail,
            "parent_files": parent_files,
            "checklists": checklists,
            "non_conformances": nc_details,
            "reasons_by_nc": reasons_by_nc,
            "action_plans": ap_details,
        }
