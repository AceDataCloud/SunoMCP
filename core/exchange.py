# Generated from shared/exchange.py by scripts/sync_oauth.py; do not edit.

"""Credential-driven OAuth exchange on a hosted MCP with existing API key clients."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import re
import secrets
import time
from typing import Any
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

import httpx
from cryptography.fernet import InvalidToken
from mcp.server.auth.handlers.metadata import MetadataHandler
from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    OAuthClientInformationFull,
    OAuthToken,
    RefreshToken,
    RegistrationError,
    TokenError,
)
from mcp.server.auth.routes import build_metadata, cors_middleware
from redis.exceptions import RedisError, WatchError
from starlette.applications import Starlette
from starlette.datastructures import MutableHeaders
from starlette.middleware.exceptions import ExceptionMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse
from starlette.routing import Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from core.client import set_request_api_token
from core.config import settings
from core.oauth import AceDataCloudOAuthProvider

# Auth does not push out-of-band grant changes to MCP. Gateway checks the
# live grant on every API call, but local tools must also revalidate soon.
CACHE_SECONDS = 600
EXPIRY_MARGIN = 5
EXCHANGE_TIMEOUT = 10
MCP_SCOPE = "mcp:access"
JWT_FORMAT = re.compile(r"[A-Za-z0-9_-]+[.][A-Za-z0-9_-]+[.][A-Za-z0-9_-]+")
EXCHANGE_PATH = "/api/v1/auth/exchange/"
NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}


def exchange_enabled() -> bool:
    value = os.getenv("MCP_TOKEN_EXCHANGE_ENABLED", "").strip().lower()
    if value not in {"", "0", "1", "false", "true"}:
        raise ValueError("MCP_TOKEN_EXCHANGE_ENABLED must be true or false")
    # Deploy readers first. Turning off issuance must not strand existing JWTs.
    return value in {"1", "true"} or bool(os.getenv("MCP_EXCHANGE_WORKLOAD_SECRET"))


def _origin(raw: str) -> str:
    parsed = urlsplit(raw)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("An HTTPS origin without credentials, path or query is required")
    return raw.rstrip("/")


def _redirect_allowed(uri: str) -> bool:
    parsed = urlsplit(uri)
    if parsed.fragment or parsed.username is not None:
        return False
    if parsed.scheme == "https":
        return bool(parsed.hostname)
    if parsed.scheme == "http":
        return parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    # RFC 8252 native apps may use a reverse-domain private-use scheme.
    return "." in parsed.scheme and not parsed.netloc and parsed.path.startswith("/")


class ExchangeUnavailable(Exception):
    """Temporary dependency failure. Never include upstream bodies or credentials."""


def _response(response: httpx.Response) -> dict[str, Any]:
    if response.status_code in {400, 401, 403}:
        return {}
    if response.status_code not in {200, 201}:
        raise ExchangeUnavailable
    try:
        data = response.json()
    except ValueError:
        raise ExchangeUnavailable from None
    if not isinstance(data, dict):
        raise ExchangeUnavailable
    return data


def _subject_expiry(token: str) -> int:
    # This can only shorten a lifetime. Only Auth can authorize a cache fill.
    if len(token) > 32768 or not JWT_FORMAT.fullmatch(token):
        return 0
    try:
        part = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (ValueError, RecursionError):
        return 0
    exp = claims.get("exp") if isinstance(claims, dict) else None
    return exp if type(exp) is int else 0


def _access_token(
    data: dict[str, Any], *, audience: str, scope: str, issuer: str, max_ttl: int
) -> tuple[str, int]:
    """Check the wire contract on the trusted Auth response, never on caller claims.

    Only Auth verifies incoming signatures. Bound the advertised lifetime by
    both its response and the actual expiry, including time spent in Redis.
    """
    token = data.get("access_token")
    ttl = data.get("expires_in")
    if (
        not isinstance(token, str)
        or not JWT_FORMAT.fullmatch(token)
        or type(ttl) is not int
        or not 0 < ttl <= max_ttl
        or data.get("token_type") != "Bearer"
        or data.get("scope") != scope
        or not isinstance(data.get("client_id"), str)
        or not data["client_id"]
    ):
        raise ExchangeUnavailable
    try:
        header, claims = (
            json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
            for part in token.split(".")[:2]
        )
    except (ValueError, RecursionError):
        raise ExchangeUnavailable from None
    if (
        not isinstance(header, dict)
        or header.get("typ") != "at+jwt"
        or header.get("alg") != "RS256"
        or not isinstance(claims, dict)
        or claims.get("aud") != audience
        or claims.get("iss") != issuer
        or type(claims.get("exp")) is not int
        or claims["exp"] > time.time() + max_ttl + 30
    ):
        raise ExchangeUnavailable
    expiry = min(claims["exp"], int(time.time()) + ttl)
    if expiry <= time.time():
        raise ExchangeUnavailable
    return token, expiry


class ExchangeProvider(AceDataCloudOAuthProvider):
    """Reuse consent, PKCE, application bootstrap and one-use code storage."""

    target = "https://api.acedata.cloud/"

    def __init__(self) -> None:
        _origin(settings.platform_base_url)
        self.issuer = _origin(settings.server_url)
        self.resource = self.issuer + "/mcp"
        self.auth = _origin(settings.auth_base_url)
        secret = os.getenv("MCP_EXCHANGE_WORKLOAD_SECRET", "")
        if len(secret) < 32 or not settings.oauth_client_id:
            raise ValueError("Exchange requires a registered OAuth client and workload")
        self._client_id = settings.oauth_client_id
        self._basic = httpx.BasicAuth(self._client_id, secret)
        if settings.api_token:
            raise ValueError("Remove ambient API credentials from the exchange deployment")
        if not os.getenv("MCP_OAUTH_REDIS_URL"):
            raise ValueError("Exchange requires shared OAuth state")
        # Keep the registered clients, pending codes and revocations across upgrades.
        super().__init__()
        self.issue_enabled = os.getenv("MCP_TOKEN_EXCHANGE_ENABLED", "").strip().lower() in {
            "1",
            "true",
        }
        if _origin(settings.api_base_url) != self.target.rstrip("/"):
            raise ValueError("Downstream API origin does not match the exchange audience")

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        if (
            not client_info.redirect_uris
            or not all(_redirect_allowed(str(uri)) for uri in client_info.redirect_uris)
            or client_info.token_endpoint_auth_method
            not in {"none", "client_secret_post", "client_secret_basic"}
            or client_info.scope != MCP_SCOPE
            or client_info.response_types != ["code"]
            or "authorization_code" not in client_info.grant_types
            or set(client_info.grant_types) - {"authorization_code", "refresh_token"}
        ):
            raise RegistrationError("invalid_client_metadata")
        # The SDK serializes this same registration for the client. No
        # refresh tokens are issued, persisted or advertised.
        client_info.grant_types = ["authorization_code"]
        await super().register_client(client_info)

    async def authorize(
        self, client: OAuthClientInformationFull, params: AuthorizationParams
    ) -> str:
        redirect = str(params.redirect_uri)
        requested_resource = str(params.resource) if params.resource else None
        if (
            not client.client_id
            or redirect not in {str(uri) for uri in client.redirect_uris or []}
            or not _redirect_allowed(redirect)
            or requested_resource not in (None, self.issuer, self.issuer + "/", self.resource)
            or not params.code_challenge
        ):
            raise AuthorizeError("invalid_request", "Check client, redirect URI, PKCE and resource")
        if params.scopes and params.scopes != [MCP_SCOPE]:
            raise AuthorizeError("invalid_scope")
        # Older MCP clients omit RFC 8707's resource parameter. Bind those
        # requests to this single-resource endpoint before storing the pending
        # state. The credential-selection path and the MCP JWT audience then
        # use one canonical value for both old and new clients.
        if requested_resource != self.resource:
            params = params.model_copy(update={"resource": self.resource})
        return await super().authorize(client, params)

    async def handle_callback(self, request: Request) -> JSONResponse | RedirectResponse:
        params = request.query_params
        if len(params.getlist("code")) != 1 or len(params.getlist("state")) != 1:
            return JSONResponse({"error": "invalid_request"}, 400, headers=NO_STORE)
        response = await super().handle_callback(request)
        response.headers.update(NO_STORE)
        return response

    async def _get_user_credential(
        self, jwt_token: str, client_id: str = "", resource: str | None = None
    ) -> str | None:
        if not self.issue_enabled:
            return await super()._get_user_credential(jwt_token, client_id, resource)

        # The creation response can contain a one-time key in BOTH cohorts.
        # Use only its ID. Read the stored row under the very same OAuth grant.
        credential_id = await self._provision_credential(jwt_token, "id")
        if not credential_id or not client_id:
            return None
        try:
            credential_id = str(UUID(credential_id))
        except ValueError:
            return None
        async with httpx.AsyncClient(timeout=EXCHANGE_TIMEOUT, follow_redirects=False) as client:
            detail = await client.get(
                f"{settings.platform_base_url}/api/v1/credentials/{credential_id}/",
                headers={"Authorization": f"Bearer {jwt_token}"},
            )
            if detail.status_code != 200:
                return None
            row = detail.json()
            if not isinstance(row, dict) or row.get("id") != credential_id:
                return None
            if type(row.get("token_once", False)) is not bool:
                return None
            if not row.get("token_once"):
                key = row.get("token")
                if key is not None and not isinstance(key, str):
                    return None
                if key and key.strip():
                    return key
            # A protected credential must never fall back to the create response.
            if resource != self.resource:
                return None
            grant = _response(
                await client.post(
                    self.auth + EXCHANGE_PATH,
                    auth=self._basic,
                    json={
                        "audience": self.resource,
                        "client_id": client_id,
                        "subject_token": jwt_token,
                        "credential_id": credential_id,
                    },
                )
            )
        if not grant or grant.get("client_id") != client_id:
            return None
        subject, expiry = _access_token(
            grant,
            audience=self.resource,
            issuer=self.issuer + "/",
            scope=MCP_SCOPE,
            max_ttl=15 * 86400,
        )
        return "jwt:" + json.dumps([subject, expiry])

    async def load_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: str
    ) -> AuthorizationCode | None:
        data = await self._state.get_code(authorization_code)
        if data and data[0].client_id == client.client_id and data[0].expires_at > time.time():
            return data[0]
        return None

    async def exchange_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: AuthorizationCode
    ) -> OAuthToken:
        if client.client_id != authorization_code.client_id:
            raise TokenError("invalid_grant")
        row = await self._state.take_code(authorization_code.code)
        if not row or row[0] != authorization_code or row[0].expires_at <= time.time():
            raise TokenError("invalid_grant")
        if not row[1].startswith("jwt:"):
            return await self._issue_legacy_token(client, authorization_code, row[1])
        subject, expiry = json.loads(row[1][4:])
        ttl = int(expiry - time.time())
        if ttl <= 0:
            raise TokenError("invalid_grant")
        return OAuthToken(
            access_token=subject, token_type="Bearer", scope=MCP_SCOPE, expires_in=ttl
        )

    def _cache_key(self, token: str) -> str:
        # Include the entire bearer, not a caller-supplied user or credential ID.
        material = [self.auth, self.resource, self._client_id, self.target, token]
        digest = hashlib.sha256(json.dumps(material).encode()).hexdigest()
        return self._state._key("api", digest)

    async def _replace(
        self, key: str, previous: str | None, value: str | None, ttl: int = 0
    ) -> bool:
        """Compare and set without holding a Redis connection during an HTTP request."""
        redis = self._state._redis
        assert redis is not None
        async with redis.pipeline() as pipe:
            try:
                await pipe.watch(key)
                if await pipe.get(key) != previous:
                    return False
                pipe.multi()
                if value is None:
                    pipe.delete(key)
                else:
                    pipe.set(key, value, ex=ttl)
                await pipe.execute()
                return True
            except WatchError:
                return False

    async def _exchange_api(self, token: str) -> tuple[str, str, int] | None:
        async with httpx.AsyncClient(timeout=EXCHANGE_TIMEOUT, follow_redirects=False) as client:
            data = _response(
                await client.post(
                    self.auth + EXCHANGE_PATH,
                    auth=self._basic,
                    json={"audience": self.target, "subject_token": token},
                )
            )
        if not data:
            return None
        downstream, expiry = _access_token(
            data,
            audience=self.target,
            scope="api.invoke",
            issuer=self.auth,
            max_ttl=3600,
        )
        outer_client = data.get("mcp_client_id")
        if (
            data["client_id"] != self._client_id
            or not isinstance(outer_client, str)
            or not outer_client
        ):
            raise ExchangeUnavailable
        return downstream, outer_client, expiry

    async def _api_token(self, token: str, subject_expiry: int) -> tuple[str, str, int] | None:
        redis = self._state._redis
        assert redis is not None
        key = self._cache_key(token)
        # One short lease per cold bearer, shared across replicas. A crashed
        # owner cannot block renewal indefinitely or overwrite a later revoke.
        loop = asyncio.get_running_loop()
        deadline = loop.time() + EXCHANGE_TIMEOUT
        while loop.time() < deadline:
            raw = await redis.get(key)
            now = int(time.time())
            if raw == "revoked" or subject_expiry <= now:
                return None
            if raw and raw.startswith("pending:"):
                await asyncio.sleep(0.05)
                continue
            if raw:
                bound, downstream, client, expiry, until = json.loads(self._state._unseal(raw))
                if bound != key:
                    raise ExchangeUnavailable
                if now + EXPIRY_MARGIN < min(subject_expiry, expiry, until):
                    return downstream, client, expiry
            lease = "pending:" + secrets.token_hex(16)
            if await self._replace(key, raw, lease, EXCHANGE_TIMEOUT + EXPIRY_MARGIN):
                break
        else:
            raise ExchangeUnavailable

        published = False
        try:
            result = await self._exchange_api(token)
            if result is None:
                return None
            downstream, client, expiry = result
            expiry = min(expiry, subject_expiry)
            until = min(expiry, now + CACHE_SECONDS)
            ttl = until - int(time.time())
            if ttl <= 0:
                return None
            sealed = self._state._seal(json.dumps([key, downstream, client, expiry, until]))
            published = await self._replace(key, lease, sealed, ttl)
            if not published:
                return None
            return downstream, client, expiry
        finally:
            if not published:
                await self._replace(key, lease, None)

    async def load_access_token(self, token: str) -> AccessToken | None:
        set_request_api_token(None)
        if not token or len(token) > 32768:
            return None
        if "." not in token:
            legacy = await super().load_access_token(token)
            return legacy.model_copy(update={"resource": self.resource}) if legacy else None
        # Dotted tokens must pass Auth's JWT path. Never retry them as raw keys.
        expiry = _subject_expiry(token)
        if expiry <= time.time():
            return None
        try:
            result = await self._api_token(token, expiry)
        except (RedisError, InvalidToken, ValueError, TypeError) as exc:
            raise ExchangeUnavailable from exc
        if result is None:
            return None
        downstream, outer_client, expiry = result
        if expiry <= time.time():
            return None
        identity = AccessToken(
            token=token,
            client_id=outer_client,
            scopes=[MCP_SCOPE],
            expires_at=expiry,
            resource=self.resource,
        )
        set_request_api_token(downstream)
        return identity

    async def revoke_token(self, token: AccessToken | RefreshToken) -> None:
        set_request_api_token(None)
        if "." not in token.token:
            await super().revoke_token(token)
            return
        if isinstance(token, AccessToken) and JWT_FORMAT.fullmatch(token.token):
            async with httpx.AsyncClient(
                timeout=EXCHANGE_TIMEOUT, follow_redirects=False
            ) as client:
                response = await client.post(
                    self.auth + "/oauth2/revoke",
                    auth=self._basic,
                    data={"token": token.token},
                )
            if response.status_code != 200:
                raise ExchangeUnavailable
            # FastMCP has verified the external client. Replace both cached
            # values and in-flight leases only after Auth confirms revocation.
            redis = self._state._redis
            assert redis is not None
            ttl = max(1, _subject_expiry(token.token) - int(time.time()))
            try:
                await redis.set(self._cache_key(token.token), "revoked", ex=ttl)
            except RedisError as exc:
                raise ExchangeUnavailable from exc


async def _unavailable(_request: Request, _exc: Exception) -> JSONResponse:
    return JSONResponse({"error": "temporarily_unavailable"}, 503, headers=NO_STORE)


class ExchangeBoundary:
    """Clear the bearer context around each stateless request and enforce one resource."""

    def __init__(self, app: ASGIApp, provider: ExchangeProvider) -> None:
        self.app = app
        self.provider = provider
        self.resource = provider.resource

    def _legacy_resource(self, resources: list[str]) -> bool:
        return resources in ([], [self.provider.issuer], [self.provider.issuer + "/"])

    async def _valid_resource(self, path: str, fields: dict[str, list[str]]) -> bool:
        values = fields.get("resource", [])
        if values == [self.resource]:
            return True
        if not self._legacy_resource(values):
            return False
        if path == "/authorize":
            return True
        # The SDK v1 token handler drops resource. Only pre-existing/legacy
        # codes and newly canonicalized single-resource codes may proceed
        # without it. Check before consuming the code.
        codes = fields.get("code", [])
        if len(codes) != 1:
            return False
        row = await self.provider._state.get_code(codes[0])
        if row is None:
            return False
        if not row[1].startswith("jwt:"):
            return True
        return values == [] and row[0].resource == self.resource

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        set_request_api_token(None)
        try:
            request = Request(scope, receive)
            path = request.url.path.rstrip("/")
            if path in ("/sse", "/messages") and "." in request.headers.get("authorization", ""):
                await JSONResponse({"error": "invalid_token"}, 401, headers=NO_STORE)(
                    scope, receive, send
                )
                return
            if len(request.headers.getlist("authorization")) > 1:
                await JSONResponse({"error": "invalid_request"}, 400)(scope, receive, send)
                return
            # FastMCP's provider API does not expose the resource in POST
            # /token. Reject ambiguity before it consumes an authorization code.
            if request.method == "POST" and path in {
                "/authorize",
                "/token",
                "/register",
                "/revoke",
            }:
                raw = bytearray()
                async for part in request.stream():
                    raw.extend(part)
                    if len(raw) > 16384:
                        await JSONResponse({"error": "invalid_request"}, 413)(scope, receive, send)
                        return
                if path == "/register":
                    # SDK v1 requires refresh_token even for code-only DCR.
                    # register_client narrows the result before storing it.
                    try:
                        body = json.loads(raw)
                    except (ValueError, RecursionError):
                        body = None
                    if not isinstance(body, dict):
                        await JSONResponse({"error": "invalid_client_metadata"}, 400)(
                            scope, receive, send
                        )
                        return
                    if body.get("grant_types") == ["authorization_code"]:
                        body["grant_types"].append("refresh_token")
                        raw = bytearray(json.dumps(body).encode())
                else:
                    media_type = request.headers.get("content-type", "").split(";", 1)[0]
                    if media_type.strip().lower() != "application/x-www-form-urlencoded":
                        await JSONResponse({"error": "invalid_request"}, 400)(scope, receive, send)
                        return
                    fields = parse_qs(raw.decode("ascii", errors="replace"), keep_blank_values=True)
                    if path == "/revoke":
                        if len(fields.get("token", [])) != 1 or not fields["token"][0]:
                            await JSONResponse({"error": "invalid_request"}, 400)(
                                scope, receive, send
                            )
                            return
                        # SDK v1's form schema requires this field even for
                        # public clients. ClientAuthenticator still checks secrets.
                        if "client_secret" not in fields:
                            raw.extend(b"&client_secret=")
                    elif not await self._valid_resource(path, fields):
                        await JSONResponse({"error": "invalid_target"}, 400, headers=NO_STORE)(
                            scope, receive, send
                        )
                        return
                MutableHeaders(scope=scope)["content-length"] = str(len(raw))
                original_receive = receive
                buffered = True

                async def replay() -> Message:
                    nonlocal buffered
                    if buffered:
                        buffered = False
                        return {"type": "http.request", "body": bytes(raw)}
                    return await original_receive()

                receive = replay
            elif (
                request.method == "GET"
                and path == "/authorize"
                and request.query_params.getlist("resource") != [self.resource]
                and not self._legacy_resource(request.query_params.getlist("resource"))
            ):
                await JSONResponse({"error": "invalid_target"}, 400, headers=NO_STORE)(
                    scope, receive, send
                )
                return
            await self.app(scope, receive, send)
        finally:
            set_request_api_token(None)


def apply_exchange(app: Starlette, provider: ExchangeProvider) -> None:
    """Keep existing transports and server metadata on the same endpoint."""
    from mcp.server.auth.settings import ClientRegistrationOptions, RevocationOptions
    from pydantic import AnyHttpUrl

    metadata = build_metadata(
        AnyHttpUrl(provider.issuer),
        None,
        ClientRegistrationOptions(
            enabled=True, valid_scopes=[MCP_SCOPE], default_scopes=[MCP_SCOPE]
        ),
        RevocationOptions(enabled=True),
    )
    methods = ["none", "client_secret_post", "client_secret_basic"]
    metadata.grant_types_supported = ["authorization_code"]
    metadata.token_endpoint_auth_methods_supported = methods
    metadata.revocation_endpoint_auth_methods_supported = methods
    app.routes.insert(
        0,
        Route(
            "/.well-known/oauth-authorization-server",
            endpoint=cors_middleware(MetadataHandler(metadata).handle, ["GET", "OPTIONS"]),
            methods=["GET", "OPTIONS"],
        ),
    )
    # The SDK validates bearer tokens before Starlette's route exception handler.
    app.add_middleware(
        ExceptionMiddleware,
        handlers={httpx.HTTPError: _unavailable, ExchangeUnavailable: _unavailable},
    )
    app.add_middleware(ExchangeBoundary, provider=provider)
