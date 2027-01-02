"""Structured telemetry for MCP tool and OAuth lifecycles.

Telemetry is emitted as one JSON object per log line. Arguments, results, access
 tokens, authorization codes, and exception messages are intentionally omitted.
"""

from __future__ import annotations

import contextvars
import hashlib
import hmac
import json
import logging
import os
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import wraps
from typing import Any, TypeVar, cast

from mcp.server.fastmcp import FastMCP

logger = logging.getLogger("mcp.telemetry")

_SCHEMA_VERSION = 1
_T = TypeVar("_T")


@dataclass(frozen=True)
class TelemetryContext:
    """Correlation fields for one MCP tool invocation."""

    request_id: str | None
    client_id: str | None
    server_slug: str
    tool_name: str
    credential_fingerprint: str | None
    transport: str
    auth_mode: str


_current_context: contextvars.ContextVar[TelemetryContext | None] = contextvars.ContextVar(
    "mcp_telemetry_context", default=None
)


def telemetry_enabled() -> bool:
    """Return whether structured MCP telemetry is enabled."""
    return os.getenv("MCP_TELEMETRY_ENABLED", "true").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }


def fingerprint_secret(value: str | None) -> str | None:
    """Create a short, one-way identifier without logging the secret itself."""
    if not value:
        return None
    key_value = os.getenv("MCP_TELEMETRY_HASH_KEY") or os.getenv("ACEDATACLOUD_TELEMETRY_HASH_KEY")
    if not key_value:
        try:
            from core.config import settings

            key_value = getattr(settings, "secret_key", None) or getattr(
                settings, "app_secret_key", None
            )
        except Exception:
            key_value = None
    if not key_value:
        return None
    key = key_value.encode("utf-8")
    return hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def hash_identifier(value: Any) -> str | None:
    """Hash a user or other identifier before putting it in telemetry."""
    if value is None:
        return None
    return fingerprint_secret(str(value))


def get_telemetry_context() -> TelemetryContext | None:
    """Return the current tool context for downstream API correlation."""
    return _current_context.get()


def _safe_context_value(context: Any, name: str) -> str | None:
    try:
        value = getattr(context, name, None)
    except Exception:
        return None
    return str(value) if value is not None else None


def _current_request_id() -> str | None:
    context = get_telemetry_context()
    return context.request_id if context else None


def _request_id_from_value(value: Any) -> str | None:
    headers = getattr(value, "headers", None)
    if headers is None:
        return None
    for key in ("x-request-id", "x-correlation-id"):
        try:
            found = headers.get(key)
        except Exception:
            found = None
        if found:
            return str(found)
    return None


def _credential_from_result(method_name: str, result: Any) -> str | None:
    if method_name not in {"load_access_token", "revoke_token"}:
        return None
    token = getattr(result, "token", None)
    if isinstance(token, str):
        return fingerprint_secret(token)
    return None


def _emit(event: str, **fields: Any) -> None:
    if not telemetry_enabled():
        return
    record: dict[str, Any] = {
        "event": event,
        "schema_version": _SCHEMA_VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    record.update({key: value for key, value in fields.items() if value is not None})
    try:
        logger.info(json.dumps(record, ensure_ascii=False, separators=(",", ":")))
    except Exception:
        # Telemetry must never break an MCP request.
        return


def emit_oauth_event(
    phase: str,
    outcome: str,
    *,
    client_id: str | None = None,
    request_id: str | None = None,
    status_code: int | None = None,
    duration_ms: int | None = None,
    error_type: str | None = None,
    credential_fingerprint: str | None = None,
) -> None:
    """Emit a safe OAuth lifecycle event."""
    _emit(
        "mcp_oauth",
        server_slug=_server_slug(),
        phase=phase,
        outcome=outcome,
        client_id=client_id,
        request_id=request_id,
        status_code=status_code,
        duration_ms=duration_ms,
        error_type=error_type,
        credential_fingerprint=credential_fingerprint,
    )


def emit_upstream_request(
    *,
    method: str,
    endpoint: str,
    outcome: str,
    duration_ms: int,
    status_code: int | None = None,
    request_id: str | None = None,
    error_type: str | None = None,
) -> None:
    """Emit one downstream API request event without request or response data."""
    context = get_telemetry_context()
    _emit(
        "mcp_upstream_request",
        server_slug=context.server_slug if context else _server_slug(),
        tool_name=context.tool_name if context else None,
        request_id=request_id or (context.request_id if context else None),
        client_id=context.client_id if context else None,
        user_id_hash=_cached_user_hash(),
        method=method.upper(),
        endpoint=endpoint,
        status_code=status_code,
        outcome=outcome,
        error_type=error_type,
        duration_ms=duration_ms,
    )


def _server_slug() -> str:
    try:
        from core.config import settings

        return str(getattr(settings, "server_name", "unknown"))
    except Exception:
        return "unknown"


def _auth_mode() -> str:
    try:
        from core.config import settings

        return "oauth" if getattr(settings, "server_url", "") else "token"
    except Exception:
        return "unknown"


def _transport(context: Any) -> str:
    try:
        request_context = getattr(context, "request_context", None)
    except Exception:
        request_context = None
    if request_context is not None and getattr(request_context, "request", None) is not None:
        return "http"
    try:
        from core.config import settings

        return str(getattr(settings, "transport", "stdio"))
    except Exception:
        return "unknown"


def _cached_user_hash() -> str | None:
    """Read a user subject only when a tool already resolved it."""
    try:
        from core import client
    except (ImportError, AttributeError):
        return None
    resolver = getattr(client, "get_cached_request_user_id", None)
    if not callable(resolver):
        return None
    try:
        return hash_identifier(resolver())
    except Exception:
        return None


class TelemetryFastMCP(FastMCP):
    """FastMCP with a single, non-invasive tool telemetry boundary."""

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        context = self.get_context()
        request_id = _safe_context_value(context, "request_id")
        client_id = _safe_context_value(context, "client_id")
        try:
            from core import client

            token_getter = getattr(client, "get_request_api_token", None)
            credential_fingerprint = (
                fingerprint_secret(token_getter()) if callable(token_getter) else None
            )
        except (ImportError, AttributeError):
            credential_fingerprint = None

        telemetry_context = TelemetryContext(
            request_id=request_id,
            client_id=client_id,
            server_slug=self.name,
            tool_name=name,
            credential_fingerprint=credential_fingerprint,
            transport=_transport(context),
            auth_mode=_auth_mode(),
        )
        token = _current_context.set(telemetry_context)
        started = time.perf_counter()
        try:
            result = await super().call_tool(name, arguments)
        except Exception as error:
            _emit(
                "mcp_tool_call",
                server_slug=self.name,
                tool_name=name,
                request_id=request_id,
                client_id=client_id,
                user_id_hash=_cached_user_hash(),
                credential_fingerprint=credential_fingerprint,
                transport=telemetry_context.transport,
                auth_mode=telemetry_context.auth_mode,
                outcome="error",
                error_type=type(error).__name__,
                duration_ms=round((time.perf_counter() - started) * 1000),
            )
            raise
        else:
            _emit(
                "mcp_tool_call",
                server_slug=self.name,
                tool_name=name,
                request_id=request_id,
                client_id=client_id,
                user_id_hash=_cached_user_hash(),
                credential_fingerprint=credential_fingerprint,
                transport=telemetry_context.transport,
                auth_mode=telemetry_context.auth_mode,
                outcome="success",
                duration_ms=round((time.perf_counter() - started) * 1000),
            )
            return result
        finally:
            _current_context.reset(token)


def instrument_oauth_provider(provider: _T) -> _T:
    """Wrap common OAuth provider methods with safe lifecycle telemetry.

    The wrapper observes returned Starlette status codes and exceptions. It does
    not inspect request bodies or token values.
    """
    phases = {
        "authorize": "authorize_start",
        "handle_callback": "callback",
        "exchange_authorization_code": "token_issue",
        "exchange_refresh_token": "refresh",
        "load_access_token": "access_validate",
        "revoke_token": "token_revoke",
        "_exchange_code_for_tokens": "code_exchange",
        "_get_platform_token": "platform_token",
        "_get_user_credential": "credential",
    }
    for method_name, phase in phases.items():
        original = getattr(provider, method_name, None)
        if original is None or getattr(original, "_mcp_telemetry_wrapped", False):
            continue

        @wraps(original)
        async def wrapped(
            *args: Any,
            _original: Callable[..., Awaitable[Any]] = cast(
                Callable[..., Awaitable[Any]], original
            ),
            _phase: str = phase,
            _method_name: str = method_name,
            **kwargs: Any,
        ) -> Any:
            started = time.perf_counter()
            request_id = (
                next(
                    (value for value in (_request_id_from_value(item) for item in args) if value),
                    None,
                )
                or _current_request_id()
            )
            client_id = next(
                (
                    str(value)
                    for item in args
                    for value in [getattr(item, "client_id", None)]
                    if value
                ),
                None,
            )
            outcome = "success"
            status_code: int | None = None
            error_type: str | None = None
            result: Any = None
            try:
                result = await _original(*args, **kwargs)
                raw_status = getattr(result, "status_code", None)
                if isinstance(raw_status, int):
                    status_code = raw_status
                    if raw_status >= 400:
                        outcome = "error"
                        error_type = "http_error"
                if _method_name == "load_access_token" and result is None:
                    outcome = "error"
                return result
            except Exception as error:
                outcome = "error"
                error_type = type(error).__name__
                raise
            finally:
                emit_oauth_event(
                    _phase,
                    outcome,
                    client_id=client_id,
                    request_id=request_id,
                    status_code=status_code,
                    error_type=error_type,
                    duration_ms=round((time.perf_counter() - started) * 1000),
                    credential_fingerprint=_credential_from_result(_method_name, result),
                )

        wrapped_callable = cast(Any, wrapped)
        wrapped_callable._mcp_telemetry_wrapped = True
        setattr(provider, method_name, wrapped)
    return provider
