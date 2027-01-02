"""MCP Server initialization."""

import logging

from mcp.types import Icon

from core.config import settings
from core.exchange import ExchangeProvider, exchange_enabled
from core.telemetry import TelemetryFastMCP

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

# Suppress noisy loggers
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

# Build FastMCP kwargs, enabling OAuth when MCP_SERVER_URL is configured
mcp_kwargs: dict = {"host": "0.0.0.0"}
oauth_provider = None

exchange_provider = ExchangeProvider() if exchange_enabled() else None

if settings.server_url:
    from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
    from pydantic import AnyHttpUrl

    from core.oauth import AceDataCloudOAuthProvider
    from core.telemetry import instrument_oauth_provider

    oauth_provider = exchange_provider or AceDataCloudOAuthProvider()
    mcp_kwargs["auth_server_provider"] = instrument_oauth_provider(oauth_provider)
    mcp_kwargs["auth"] = AuthSettings(
        issuer_url=AnyHttpUrl(settings.server_url),
        validate_token_resource=exchange_provider is not None,  # type: ignore[call-arg]
        resource_server_url=AnyHttpUrl(
            exchange_provider.resource if exchange_provider else settings.server_url
        ),
        client_registration_options=ClientRegistrationOptions(
            enabled=True,
            valid_scopes=["mcp:access"],
            default_scopes=["mcp:access"],
        ),
        revocation_options=RevocationOptions(enabled=True),
        required_scopes=["mcp:access"],
    )
    logger.info(f"OAuth enabled: issuer_url={settings.server_url}")

# Initialize FastMCP server
mcp = TelemetryFastMCP(
    settings.server_name,
    icons=[Icon(src="https://cdn.acedata.cloud/l3ffw7.jpg", mimeType="image/jpeg")],
    **mcp_kwargs,
)

logger.info(f"Initialized MCP server: {settings.server_name}")
