"""Unit tests for HTTP client."""

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from core.client import SunoClient
from core.exceptions import SunoAPIError, SunoAuthError, SunoTimeoutError


@pytest.fixture
def client():
    """Create a client instance for testing."""
    return SunoClient(api_token="test-token", base_url="https://api.test.com")


class TestSunoClient:
    """Tests for SunoClient class."""

    def test_init_with_params(self):
        """Test client initialization with explicit parameters."""
        client = SunoClient(api_token="my-token", base_url="https://custom.api.com")
        assert client.api_token == "my-token"
        assert client.base_url == "https://custom.api.com"

    def test_get_headers(self, client):
        """Test that headers are correctly generated."""
        headers = client._get_headers()
        assert headers["accept"] == "application/json"
        assert headers["authorization"] == "Bearer test-token"
        assert headers["content-type"] == "application/json"

    def test_get_headers_no_token(self):
        """Test that missing token raises auth error."""
        client = SunoClient(api_token="", base_url="https://api.test.com")
        with pytest.raises(SunoAuthError, match="not configured"):
            client._get_headers()

    def test_with_async_callback_injects_default_callback(self, client):
        """Test async submission injects an internal callback when missing."""
        payload = client._with_async_callback({"action": "generate"})
        assert payload["async"] is True

    def test_with_async_callback_preserves_explicit_callback(self, client):
        """Test async submission preserves a user-provided callback."""
        payload = client._with_async_callback(
            {"action": "generate", "callback_url": "https://example.com/webhook"}
        )
        assert payload["callback_url"] == "https://example.com/webhook"

    @pytest.mark.asyncio
    async def test_request_success(self, client, mock_audio_response):
        """Test successful API request."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_audio_response

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.return_value = mock_response
            mock_client.return_value.__aenter__.return_value = mock_instance

            result = await client.request("/suno/audios", {"action": "generate"})
            assert result == mock_audio_response

    @pytest.mark.asyncio
    @pytest.mark.parametrize("model", ["default", "remi-v1"])
    async def test_generate_lyrics_payload_contract(self, client, mock_lyrics_response, model):
        """Lyrics requests should use the dedicated endpoint contract."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_lyrics_response

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.return_value = mock_response
            mock_client.return_value.__aenter__.return_value = mock_instance

            await client.generate_lyrics(prompt="A song about code", model=model)

        mock_instance.post.assert_awaited_once()
        request = mock_instance.post.await_args
        assert request.args[0] == "https://api.test.com/suno/lyrics"
        payload = request.kwargs["json"]
        assert isinstance(payload["prompt"], str)
        assert payload["model"] in {"default", "remi-v1"}
        assert "action" not in payload

    @pytest.mark.asyncio
    async def test_get_mp3_uses_mp3_endpoint(self, client, mock_audio_response):
        """MP3 requests should target /suno/mp3 and default to async mode."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_audio_response

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.return_value = mock_response
            mock_client.return_value.__aenter__.return_value = mock_instance

            await client.get_mp3(audio_id="audio-1")

        request = mock_instance.post.await_args
        assert request.args[0] == "https://api.test.com/suno/mp3"
        assert request.kwargs["json"] == {"audio_id": "audio-1", "async": True}

    @pytest.mark.asyncio
    @pytest.mark.parametrize("id_field", ["audio_id", "persona_id"])
    async def test_availability_is_authenticated_and_synchronous(
        self, client, mock_availability_response, id_field
    ):
        response = httpx.Response(200, json=mock_availability_response)
        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.return_value = response
            mock_client.return_value.__aenter__.return_value = mock_instance

            result = await client.check_audio_availability(
                **{id_field: mock_availability_response["data"]["id"]}
            )

        assert result == mock_availability_response
        mock_instance.post.assert_awaited_once_with(
            "https://api.test.com/suno/availability",
            json={id_field: mock_availability_response["data"]["id"]},
            headers=client._get_headers(),
            timeout=client.timeout,
        )
        assert (
            mock_instance.post.await_args.kwargs["headers"]["authorization"] == "Bearer test-token"
        )

    @pytest.mark.asyncio
    @pytest.mark.parametrize("retryable", [True, False, None])
    async def test_error_retryability_is_preserved_without_automatic_resubmission(
        self, client, retryable
    ):
        error = {"code": "suno_processing_unavailable", "message": "Processing unavailable"}
        if retryable is not None:
            error["retryable"] = retryable
        response = httpx.Response(
            500, json={"error": error, "task_id": "task-1", "trace_id": "trace-1"}
        )
        with patch("httpx.AsyncClient") as mock_client:
            request = AsyncMock(return_value=response)
            mock_client.return_value.__aenter__.return_value.post = request
            with pytest.raises(SunoAPIError) as exc_info:
                await client.generate_audio(action="generate", prompt="test")
        assert exc_info.value.retryable is retryable
        assert exc_info.value.task_id == "task-1"
        assert exc_info.value.trace_id == "trace-1"
        if retryable is None:
            assert "retryable=" not in str(exc_info.value)
        else:
            assert f"retryable={str(retryable).lower()}" in str(exc_info.value)
        request.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_availability_unknown_preserves_error_and_identifiers(
        self, client, mock_availability_response
    ):
        response = httpx.Response(
            503,
            json={
                "error": {"code": "availability_unknown", "message": "Availability unknown"},
                "task_id": mock_availability_response["task_id"],
                "trace_id": mock_availability_response["trace_id"],
            },
        )
        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.return_value = response
            mock_client.return_value.__aenter__.return_value = mock_instance

            with pytest.raises(SunoAPIError) as exc_info:
                await client.check_audio_availability(
                    audio_id=mock_availability_response["data"]["id"]
                )

        assert exc_info.value.status_code == 503
        assert exc_info.value.code == "availability_unknown"
        assert exc_info.value.task_id == mock_availability_response["task_id"]
        assert exc_info.value.trace_id == mock_availability_response["trace_id"]
        mock_instance.post.assert_awaited_once()

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("operation", "method", "arguments"),
        [
            ("list_personas", "get", {"user_id": "user-uuid", "limit": 50, "offset": 0}),
            (
                "delete_persona",
                "delete",
                {"persona_id": "eae26f89-b64b-404d-a80c-761996660b1c", "user_id": None},
            ),
            (
                "delete_persona",
                "delete",
                {"persona_id": "eae26f89-b64b-404d-a80c-761996660b1c", "user_id": "user-uuid"},
            ),
        ],
    )
    async def test_persona_management_uses_free_methods_with_normal_headers(
        self, client, operation, method, arguments
    ):
        response = MagicMock(status_code=200)
        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            request = getattr(mock_instance, method)
            request.return_value = response
            mock_client.return_value.__aenter__.return_value = mock_instance

            result = await getattr(client, operation)(**arguments)

        assert result is response.json.return_value
        request.assert_awaited_once_with(
            "https://api.test.com/suno/persona",
            params={key: value for key, value in arguments.items() if value is not None},
            headers={
                "accept": "application/json",
                "authorization": "Bearer test-token",
                "content-type": "application/json",
            },
            timeout=client.timeout,
        )
        mock_instance.post.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_persona_creation_keeps_post_contract(self, client, mock_persona_response):
        response = httpx.Response(200, json=mock_persona_response)
        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.return_value = response
            mock_client.return_value.__aenter__.return_value = mock_instance

            result = await client.create_persona(audio_id="audio-id-1", name="My Voice")

        assert result == mock_persona_response
        mock_instance.post.assert_awaited_once_with(
            "https://api.test.com/suno/persona",
            json={"audio_id": "audio-id-1", "name": "My Voice"},
            headers=client._get_headers(),
            timeout=client.timeout,
        )
        mock_instance.get.assert_not_awaited()
        mock_instance.delete.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_custom_models_uses_endpoint_and_idempotency_header(
        self, client, mock_audio_response
    ):
        """Custom model requests should target /suno/custom-models."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_audio_response

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.return_value = mock_response
            mock_client.return_value.__aenter__.return_value = mock_instance

            await client.custom_models(
                idempotency_key="retry-key",
                action="create",
                name="My Model",
                audio_urls=["https://example.com/song.mp3"],
            )

        request = mock_instance.post.await_args
        assert request.args[0] == "https://api.test.com/suno/custom-models"
        assert request.kwargs["json"] == {
            "action": "create",
            "name": "My Model",
            "audio_urls": ["https://example.com/song.mp3"],
            "async": True,
        }
        assert request.kwargs["headers"]["Idempotency-Key"] == "retry-key"

    @pytest.mark.asyncio
    async def test_request_auth_error_401(self, client):
        """Test 401 response raises auth error."""
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.json.return_value = {
            "error": {"code": "unauthorized", "message": "Invalid API token"}
        }
        mock_response.headers = {"content-type": "application/json"}
        mock_response.text = "Invalid API token"

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.return_value = mock_response
            mock_client.return_value.__aenter__.return_value = mock_instance

            with pytest.raises(SunoAuthError, match="Invalid API token"):
                await client.request("/suno/audios", {})

    @pytest.mark.asyncio
    async def test_request_forbidden_error_403(self, client):
        """Test 403 response raises API error with the response code."""
        mock_response = MagicMock()
        mock_response.status_code = 403
        mock_response.json.return_value = {
            "error": {
                "code": "used_up",
                "message": "Your balance is not sufficient for current request.",
            }
        }
        mock_response.headers = {"content-type": "application/json"}
        mock_response.text = "Forbidden"

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.return_value = mock_response
            mock_client.return_value.__aenter__.return_value = mock_instance

            with pytest.raises(SunoAPIError, match="not sufficient") as exc_info:
                await client.request("/suno/audios", {})

            assert exc_info.value.code == "used_up"
            assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("code", "message"),
        [
            ("api_error", "the account may have been offline"),
            (
                "suno_processing_unavailable",
                "Music processing is unavailable. Contact support with the trace ID.",
            ),
            (
                "suno_model_unavailable",
                "The selected model is unavailable for this operation. Contact support with the trace ID.",
            ),
            (
                "suno_processing_failed",
                "Music processing returned no audio. Contact support with the trace ID.",
            ),
        ],
    )
    @pytest.mark.parametrize("task_id", [None, "test-task-123"])
    async def test_processing_errors_preserve_support_identifiers(
        self, client, code, message, task_id
    ):
        body = {"error": {"code": code, "message": message}, "trace_id": "test-trace-456"}
        if task_id is not None:
            body["task_id"] = task_id
        response = httpx.Response(500, json=body)

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.return_value = response
            mock_client.return_value.__aenter__.return_value = mock_instance

            with pytest.raises(SunoAPIError) as exc_info:
                await client.generate_audio(action="cover", audio_id="audio-1")

        error = exc_info.value
        assert error.code == code
        assert error.message == message
        assert error.status_code == 500
        assert error.task_id == task_id
        assert error.trace_id == "test-trace-456"
        assert code in str(error)
        assert "trace_id=test-trace-456" in str(error)
        if task_id is not None:
            assert f"task_id={task_id}" in str(error)
        mock_instance.post.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_trial_concurrency_error_does_not_retry_or_block_task_polling(
        self, client, mock_task_response
    ):
        response = httpx.Response(
            429,
            json={
                "error": {"code": "too_many_requests"},
                "trace_id": "test-trace-456",
            },
        )
        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.side_effect = [
                response,
                httpx.Response(200, json=mock_task_response),
            ]
            mock_client.return_value.__aenter__.return_value = mock_instance

            with pytest.raises(SunoAPIError) as exc_info:
                await client.generate_audio(action="generate")

            assert exc_info.value.status_code == 429
            assert exc_info.value.code == "too_many_requests"
            assert exc_info.value.trace_id == "test-trace-456"
            mock_instance.post.assert_awaited_once()

            result = await client.query_task(action="retrieve", id=mock_task_response["id"])

        assert result == mock_task_response
        assert mock_instance.post.await_count == 2
        assert mock_instance.post.await_args.args[0] == "https://api.test.com/suno/tasks"
        assert mock_instance.post.await_args.kwargs["json"] == {
            "action": "retrieve",
            "id": mock_task_response["id"],
        }

    @pytest.mark.asyncio
    async def test_request_timeout(self, client):
        """Test timeout raises timeout error."""
        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.side_effect = httpx.TimeoutException("Timeout")
            mock_client.return_value.__aenter__.return_value = mock_instance

            with pytest.raises(SunoTimeoutError, match="timed out"):
                await client.request("/suno/audios", {})

        mock_instance.post.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_request_http_error(self, client):
        """Test HTTP error raises API error."""
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.json.return_value = {
            "error": {"code": "internal_error", "message": "Internal Server Error"}
        }
        mock_response.headers = {"content-type": "application/json"}
        mock_response.text = "Internal Server Error"

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.post.return_value = mock_response
            mock_client.return_value.__aenter__.return_value = mock_instance

            with pytest.raises(SunoAPIError, match="Internal Server Error") as exc_info:
                await client.request("/suno/audios", {})

            assert exc_info.value.status_code == 500
