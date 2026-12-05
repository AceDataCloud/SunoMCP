"""HTTP client for Suno API."""

import contextvars
import json
from typing import Any

import httpx
from loguru import logger

from core.config import settings
from core.exceptions import SunoAPIError, SunoAuthError, SunoError, SunoTimeoutError

# Context variable for per-request API token (used in HTTP/remote mode)
_request_api_token: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "_request_api_token", default=None
)


def set_request_api_token(token: str | None) -> None:
    """Set the API token for the current request context (HTTP mode)."""
    _request_api_token.set(token)


def get_request_api_token() -> str | None:
    """Get the API token from the current request context."""
    return _request_api_token.get()


class SunoClient:
    """Async HTTP client for AceDataCloud Suno API."""

    def __init__(self, api_token: str | None = None, base_url: str | None = None):
        """Initialize the Suno API client.

        Args:
            api_token: API token for authentication. If not provided, uses settings.
            base_url: Base URL for the API. If not provided, uses settings.
        """
        self.api_token = api_token if api_token is not None else settings.api_token
        self.base_url = base_url or settings.api_base_url
        self.timeout = settings.request_timeout

        logger.info(f"SunoClient initialized with base_url: {self.base_url}")
        logger.debug(f"API token configured: {'Yes' if self.api_token else 'No'}")
        logger.debug(f"Request timeout: {self.timeout}s")

    def _get_headers(self) -> dict[str, str]:
        """Get request headers with authentication."""
        token = get_request_api_token() or self.api_token
        if not token:
            logger.error("API token not configured!")
            raise SunoAuthError("API token not configured")

        return {
            "accept": "application/json",
            "authorization": f"Bearer {token}",
            "content-type": "application/json",
        }

    def _with_async_callback(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Ensure long-running media operations are submitted asynchronously."""
        request_payload = dict(payload)
        if not request_payload.get("callback_url"):
            request_payload["async"] = True
        return request_payload

    def _handle_error_response(self, response: httpx.Response) -> None:
        """Parse API error response and raise the appropriate exception.

        The AceDataCloud API returns errors in the format:
            {"error": {"code": "...", "message": "..."}}
        """
        status = response.status_code
        try:
            body = response.json()
        except Exception:
            body = {}

        error_obj = body.get("error", {})
        code = error_obj.get("code", f"http_{status}")
        message = (
            error_obj.get("message") or body.get("detail") or response.text or f"HTTP {status}"
        )

        logger.error(f"API error {status} [{code}]: {message}")

        if status == 401:
            raise SunoAuthError(message)
        raise SunoAPIError(
            message=message,
            code=code,
            status_code=status,
            task_id=body.get("task_id"),
            trace_id=body.get("trace_id"),
            retryable=error_obj.get("retryable"),
        )

    async def request(
        self,
        endpoint: str,
        payload: dict[str, Any],
        timeout: float | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Make a POST request to the Suno API.

        Args:
            endpoint: API endpoint path (e.g., "/suno/audios")
            payload: Request body as dictionary
            timeout: Optional timeout override
            extra_headers: Optional headers to merge into the request

        Returns:
            API response as dictionary

        Raises:
            SunoAuthError: If authentication fails
            SunoAPIError: If the API request fails
            SunoTimeoutError: If the request times out
        """
        url = f"{self.base_url}{endpoint}"
        request_timeout = timeout or self.timeout

        logger.info(f"🚀 POST {url}")
        logger.debug(f"Request payload: {json.dumps(payload, ensure_ascii=False, indent=2)}")
        logger.debug(f"Timeout: {request_timeout}s")

        headers = self._get_headers()
        if extra_headers:
            headers.update(extra_headers)

        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    url,
                    json=payload,
                    headers=headers,
                    timeout=request_timeout,
                )

                logger.info(f"📥 Response status: {response.status_code}")

                if response.status_code >= 400:
                    self._handle_error_response(response)

                result = response.json()
                # Task backends can represent an absent single task as JSON null.
                # Normalize it to the empty object returned by other backends.
                if (
                    result is None
                    and endpoint == "/suno/tasks"
                    and payload.get("action", "retrieve") == "retrieve"
                ):
                    return {}
                logger.success(f"✅ Request successful! Task ID: {result.get('task_id', 'N/A')}")

                # Log summary of response
                if result.get("success"):
                    data = result.get("data", [])
                    if isinstance(data, list):
                        logger.info(f"📊 Returned {len(data)} item(s)")
                        for i, item in enumerate(data, 1):
                            if "audio_url" in item:
                                logger.info(
                                    f"   Song {i}: {item.get('title', 'Untitled')} - {item.get('duration', 0):.1f}s"
                                )
                            elif "text" in item:
                                logger.info(f"   Lyrics {i}: {item.get('title', 'Untitled')}")
                else:
                    logger.warning(f"⚠️ API returned success=false: {result.get('error', {})}")

                return result  # type: ignore[no-any-return]

            except httpx.TimeoutException as e:
                logger.error(f"⏰ Request timeout after {request_timeout}s: {e}")
                raise SunoTimeoutError(
                    f"Request to {endpoint} timed out after {request_timeout}s"
                ) from e

            except SunoError:
                raise

            except Exception as e:
                logger.error(f"❌ Request error: {e}")
                raise SunoAPIError(message=str(e)) from e

    # Convenience methods for specific endpoints
    async def generate_audio(self, **kwargs: Any) -> dict[str, Any]:
        """Generate audio using the audios endpoint."""
        logger.info(f"🎵 Generating audio with action: {kwargs.get('action', 'generate')}")
        return await self.request("/suno/audios", self._with_async_callback(kwargs))

    async def generate_lyrics(self, **kwargs: Any) -> dict[str, Any]:
        """Generate lyrics using the lyrics endpoint."""
        logger.info(f"📝 Generating lyrics with prompt: {kwargs.get('prompt', '')[:50]}...")
        return await self.request("/suno/lyrics", kwargs)

    async def create_persona(self, **kwargs: Any) -> dict[str, Any]:
        """Create a persona using the persona endpoint."""
        logger.info(f"👤 Creating persona: {kwargs.get('name', 'unnamed')}")
        return await self.request("/suno/persona", kwargs)

    async def get_mp4(self, **kwargs: Any) -> dict[str, Any]:
        """Get MP4 video for a song."""
        logger.info(f"🎥 Getting MP4 for audio: {kwargs.get('audio_id', '')}")
        return await self.request("/suno/mp4", kwargs)

    async def get_timing(self, **kwargs: Any) -> dict[str, Any]:
        """Get timing/subtitle data for a song."""
        logger.info(f"⏱️ Getting timing for audio: {kwargs.get('audio_id', '')}")
        return await self.request("/suno/timing", kwargs)

    async def check_audio_availability(
        self, audio_id: str | None = None, persona_id: str | None = None
    ) -> dict[str, Any]:
        if (audio_id is None) == (persona_id is None):
            raise ValueError("Send exactly one of audio_id or persona_id")
        payload = {"audio_id": audio_id} if audio_id is not None else {"persona_id": persona_id}
        return await self.request("/suno/availability", payload)

    async def get_vox(self, **kwargs: Any) -> dict[str, Any]:
        """Extract vocals from a song."""
        logger.info(f"🎙️ Extracting vocals for audio: {kwargs.get('audio_id', '')}")
        return await self.request("/suno/vox", self._with_async_callback(kwargs))

    async def get_wav(self, **kwargs: Any) -> dict[str, Any]:
        """Get WAV format of a song."""
        logger.info(f"🔊 Getting WAV for audio: {kwargs.get('audio_id', '')}")
        return await self.request("/suno/wav", self._with_async_callback(kwargs))

    async def get_mp3(self, **kwargs: Any) -> dict[str, Any]:
        """Get MP3 format of a song."""
        logger.info(f"🎧 Getting MP3 for audio: {kwargs.get('audio_id', '')}")
        return await self.request("/suno/mp3", self._with_async_callback(kwargs))

    async def get_midi(self, **kwargs: Any) -> dict[str, Any]:
        """Get MIDI data of a song."""
        logger.info(f"🎹 Getting MIDI for audio: {kwargs.get('audio_id', '')}")
        return await self.request("/suno/midi", self._with_async_callback(kwargs))

    async def get_style(self, **kwargs: Any) -> dict[str, Any]:
        """Optimize a style prompt."""
        logger.info(f"🎨 Getting style for prompt: {kwargs.get('prompt', '')[:50]}...")
        return await self.request("/suno/style", kwargs)

    async def mashup_lyrics(self, **kwargs: Any) -> dict[str, Any]:
        """Generate mashup lyrics from two sets of lyrics."""
        logger.info("🔀 Generating mashup lyrics")
        return await self.request("/suno/mashup-lyrics", kwargs)

    async def upload_audio(self, **kwargs: Any) -> dict[str, Any]:
        """Upload audio from a URL."""
        logger.info(f"📤 Uploading audio: {kwargs.get('audio_url', '')[:50]}...")
        return await self.request("/suno/upload", kwargs)

    async def create_voice(self, **kwargs: Any) -> dict[str, Any]:
        """Create a voice persona from an audio URL."""
        logger.info(f"🎤 Creating voice: {kwargs.get('name', 'unnamed')}")
        return await self.request("/suno/voices", kwargs)

    async def custom_models(
        self,
        idempotency_key: str | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Manage and use Suno custom music models."""
        logger.info(f"🎛️ Custom model action: {kwargs.get('action', '')}")
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        payload = (
            self._with_async_callback(kwargs)
            if kwargs.get("action") in {"create", "generate"}
            else kwargs
        )
        return await self.request("/suno/custom-models", payload, extra_headers=headers)

    async def manage_project(
        self, idempotency_key: str | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Manage a Studio project using the caller's stable write-operation key."""
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key is not None else None
        return await self.request("/suno/projects", kwargs, extra_headers=headers)

    async def list_personas(self, **kwargs: Any) -> dict[str, Any]:
        """List personas for a user."""
        user_id = kwargs.get("user_id", "")
        logger.info(f"📋 Listing personas for user: {user_id}")
        url = f"{self.base_url}/suno/persona"
        params = {k: v for k, v in kwargs.items() if v is not None}
        async with httpx.AsyncClient() as http_client:
            try:
                response = await http_client.get(
                    url,
                    params=params,
                    headers=self._get_headers(),
                    timeout=self.timeout,
                )
                if response.status_code >= 400:
                    self._handle_error_response(response)
                return response.json()  # type: ignore[no-any-return]
            except SunoError:
                raise
            except Exception as e:
                logger.error(f"❌ Request error: {e}")
                raise SunoAPIError(message=str(e)) from e

    async def delete_persona(self, **kwargs: Any) -> dict[str, Any]:
        """Delete a persona."""
        persona_id = kwargs.get("persona_id", "")
        logger.info(f"🗑️ Deleting persona: {persona_id}")
        url = f"{self.base_url}/suno/persona"
        params = {k: v for k, v in kwargs.items() if v is not None}
        async with httpx.AsyncClient() as http_client:
            try:
                response = await http_client.delete(
                    url,
                    params=params,
                    headers=self._get_headers(),
                    timeout=self.timeout,
                )
                if response.status_code >= 400:
                    self._handle_error_response(response)
                return response.json()  # type: ignore[no-any-return]
            except SunoError:
                raise
            except Exception as e:
                logger.error(f"❌ Request error: {e}")
                raise SunoAPIError(message=str(e)) from e

    async def query_task(self, **kwargs: Any) -> dict[str, Any]:
        """Query task status using the tasks endpoint."""
        task_id = kwargs.get("id") or kwargs.get("ids", [])
        logger.info(f"🔍 Querying task(s): {task_id}")
        return await self.request("/suno/tasks", kwargs)


# Global client instance
client = SunoClient()
