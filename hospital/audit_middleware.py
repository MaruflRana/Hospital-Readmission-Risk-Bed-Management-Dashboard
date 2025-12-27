from __future__ import annotations

import json
import time
from typing import Any, Dict

from django.utils.deprecation import MiddlewareMixin

from hospital.models import AuditEvent


def _client_ip(request) -> str:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "") or ""


def _sanitize_dict(d: Dict[str, Any]) -> Dict[str, Any]:
    out = {}
    for k, v in d.items():
        lk = str(k).lower()
        if "password" in lk:
            continue
        if lk in {"csrfmiddlewaretoken"}:
            continue
        out[k] = v
    return out


def _safe_payload(request) -> Dict[str, Any]:
    # Never log login credentials
    path = request.path or ""
    if path.startswith("/accounts/login/") or path.startswith("/admin/login/"):
        return {}

    # Form POST
    if request.method == "POST" and request.POST:
        return {"post": _sanitize_dict(dict(request.POST))}

    # JSON body (best-effort)
    ctype = (request.META.get("CONTENT_TYPE") or "").lower()
    if "application/json" in ctype:
        try:
            raw = request.body.decode("utf-8", errors="ignore")
            if not raw.strip():
                return {}
            obj = json.loads(raw)
            if isinstance(obj, dict):
                return {"json": _sanitize_dict(obj)}
            return {"json": "non-dict-json"}
        except Exception:
            return {"json": "unparseable"}

    return {}


class AuditRequestMiddleware(MiddlewareMixin):
    """
    Logs write-like actions (POST/PUT/PATCH/DELETE) into AuditEvent.
    Safe: never breaks the request even if logging fails.
    """

    AUDIT_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

    AUDIT_PATH_PREFIXES = (
        "/discharge/",
        "/admit/",
        "/transfer/",
        "/bed-board/",
        "/dashboard/",
        "/accounts/logout/",
    )

    def process_request(self, request):
        request._audit_t0 = time.perf_counter()

    def process_response(self, request, response):
        try:
            path = request.path or "/"
            method = (request.method or "").upper()

            should_audit = (
                method in self.AUDIT_METHODS
                and any(path.startswith(p) for p in self.AUDIT_PATH_PREFIXES)
            )

            if should_audit:
                dt_ms = None
                if hasattr(request, "_audit_t0"):
                    dt_ms = int((time.perf_counter() - request._audit_t0) * 1000)

                actor = request.user if getattr(request, "user", None) and request.user.is_authenticated else None

                action = "WRITE_ACTION"
                if path.startswith("/accounts/logout/") and method == "POST":
                    action = "LOGOUT"

                AuditEvent.objects.create(
                    actor=actor,
                    action=action,
                    path=path[:255],
                    method=method[:10],
                    status_code=getattr(response, "status_code", None),
                    ip_address=_client_ip(request)[:64],
                    user_agent=(request.META.get("HTTP_USER_AGENT", "") or "")[:2000],
                    metadata={
                        "duration_ms": dt_ms,
                        "payload": _safe_payload(request),
                        "query": dict(request.GET),
                    },
                )
        except Exception:
            pass

        return response
