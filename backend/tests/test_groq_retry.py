"""Mocked Groq HTTP tests; no external provider calls or credentials are used."""
import httpx
import pytest

from app.core.config import Settings
from app.services.agent import AgentError, GroqProvider


def settings(**overrides):
    values = {"groq_api_key": "test-key-not-real", "groq_model": "test-model",
              "groq_retry_max_attempts": 3, "groq_retry_max_wait_seconds": 10,
              "groq_retry_base_delay_seconds": 0.25}
    values.update(overrides)
    return Settings(**values)


def success_response(request):
    return httpx.Response(200, json={"choices": [{"message": {"content": "ready"}}],
                                    "usage": {"total_tokens": 4}})


@pytest.mark.anyio
async def test_429_retry_respects_retry_after_and_then_succeeds():
    requests = []
    delays = []

    def handler(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(429, headers={"Retry-After": "1", "x-request-id": "mock-request-1"},
                                  text="private provider detail")
        return success_response(request)

    async def sleep(delay):
        delays.append(delay)

    provider = GroqProvider(settings(), transport=httpx.MockTransport(handler), sleep=sleep)
    reply = await provider.complete([{"role": "user", "content": "ready?"}], [])
    assert reply.content == "ready"
    assert len(requests) == 2
    assert delays == [1.0]


@pytest.mark.anyio
async def test_429_without_retry_after_uses_limited_exponential_backoff():
    requests = []
    delays = []

    def handler(request):
        requests.append(request)
        if len(requests) < 3:
            return httpx.Response(429, headers={"x-request-id": f"mock-backoff-{len(requests)}"})
        return success_response(request)

    async def sleep(delay):
        delays.append(delay)

    provider = GroqProvider(settings(), transport=httpx.MockTransport(handler), sleep=sleep,
                            jitter_fn=lambda lo, hi: 0.0)
    reply = await provider.complete([{"role": "user", "content": "ready?"}], [])
    assert reply.content == "ready"
    assert reply.latency_ms >= 0
    assert len(requests) == 3
    assert delays == [0.25, 0.5]


@pytest.mark.anyio
async def test_429_backoff_adds_bounded_jitter():
    requests = []
    delays = []

    def handler(request):
        requests.append(request)
        if len(requests) < 3:
            return httpx.Response(429, headers={"x-request-id": f"mock-jitter-{len(requests)}"})
        return success_response(request)

    async def sleep(delay):
        delays.append(delay)

    provider = GroqProvider(settings(), transport=httpx.MockTransport(handler), sleep=sleep,
                            jitter_fn=lambda lo, hi: hi)
    reply = await provider.complete([{"role": "user", "content": "ready?"}], [])
    assert reply.content == "ready"
    assert len(delays) == 2
    assert delays[0] == pytest.approx(0.25 * 1.25)
    assert delays[1] == pytest.approx(0.5 * 1.25)


@pytest.mark.anyio
async def test_401_auth_failure_is_classified_without_exposing_key():
    def handler(request):
        return httpx.Response(401, headers={"x-request-id": "mock-auth-id"}, text="invalid key secret")

    provider = GroqProvider(settings(), transport=httpx.MockTransport(handler))
    with pytest.raises(AgentError) as error:
        await provider.complete([{"role": "user", "content": "hi"}], [])
    assert error.value.status_code == 502
    assert error.value.error_class == "auth_error"
    assert "test-key-not-real" not in error.value.detail
    assert "invalid key secret" not in error.value.detail


@pytest.mark.anyio
async def test_transient_network_error_retries_then_succeeds():
    attempts = 0
    delays = []

    def handler(request):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.ConnectError("connection dropped")
        return success_response(request)

    async def sleep(delay):
        delays.append(delay)

    provider = GroqProvider(settings(), transport=httpx.MockTransport(handler), sleep=sleep)
    reply = await provider.complete([{"role": "user", "content": "hi"}], [])
    assert reply.content == "ready"
    assert attempts == 2
    assert len(delays) == 1


@pytest.mark.anyio
async def test_429_retry_count_is_bounded_and_user_error_is_sanitized(caplog):
    requests = []
    delays = []

    def handler(request):
        requests.append(request)
        return httpx.Response(429, headers={"Retry-After": "0", "x-request-id": "mock-rate-request"},
                              text="provider detail must stay private")

    async def sleep(delay):
        delays.append(delay)

    provider = GroqProvider(settings(groq_retry_max_attempts=2),
                            transport=httpx.MockTransport(handler), sleep=sleep)
    with pytest.raises(AgentError) as error:
        await provider.complete([{"role": "user", "content": "hello"}], [])
    assert error.value.status_code == 429
    assert "provider detail" not in error.value.detail
    assert len(requests) == 2
    assert delays == [0.0]
    assert "mock-rate-request" in caplog.text
    assert "test-key-not-real" not in caplog.text


@pytest.mark.anyio
async def test_retry_after_beyond_wait_budget_does_not_retry_early():
    requests = []
    delays = []

    def handler(request):
        requests.append(request)
        return httpx.Response(429, headers={"Retry-After": "30"})

    async def sleep(delay):
        delays.append(delay)

    provider = GroqProvider(settings(groq_retry_max_attempts=3, groq_retry_max_wait_seconds=2),
                            transport=httpx.MockTransport(handler), sleep=sleep)
    with pytest.raises(AgentError) as error:
        await provider.complete([{"role": "user", "content": "hello"}], [])
    assert error.value.status_code == 429
    assert len(requests) == 1
    assert delays == []


@pytest.mark.anyio
async def test_non_rate_limit_provider_error_is_not_retried_or_exposed():
    requests = []
    delays = []

    def handler(request):
        requests.append(request)
        return httpx.Response(500, headers={"x-request-id": "mock-failure-id"},
                              text="private provider detail")

    async def sleep(delay):
        delays.append(delay)

    provider = GroqProvider(settings(), transport=httpx.MockTransport(handler), sleep=sleep)
    with pytest.raises(AgentError) as error:
        await provider.complete([{"role": "user", "content": "hello"}], [])
    assert error.value.status_code == 502
    assert error.value.detail == "Genie model request failed."
    assert len(requests) == 1
    assert delays == []


@pytest.mark.anyio
async def test_malformed_tool_call_json_is_bounded_and_controlled():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(
            400,
            headers={"x-request-id": "mock-tool-json"},
            json={"error": {
                "code": "tool_use_failed",
                "message": "Failed to parse tool call arguments as JSON",
            }},
        )

    provider = GroqProvider(
        settings(groq_retry_max_attempts=2),
        transport=httpx.MockTransport(handler),
        sleep=lambda delay: __import__("asyncio").sleep(0),
    )
    with pytest.raises(AgentError) as error:
        await provider.complete(
            [{"role": "user", "content": "call a tool"}],
            [{"type": "function", "function": {"name": "view_cart", "parameters": {"type": "object"}}}],
        )
    assert error.value.status_code == 502
    assert error.value.error_class == "invalid_response"
    assert len(requests) == 2


@pytest.mark.anyio
async def test_invalid_provider_response_shape_is_controlled():
    def handler(request):
        return httpx.Response(200, json={"unexpected": "shape"}, headers={"x-request-id": "mock-payload"})

    provider = GroqProvider(settings(), transport=httpx.MockTransport(handler))
    with pytest.raises(AgentError) as error:
        await provider.complete([{"role": "user", "content": "hello"}], [])
    assert error.value.status_code == 502
    assert error.value.error_class == "invalid_response"


@pytest.mark.anyio
async def test_malformed_tool_arguments_return_non_dict_for_backend_guard():
    def handler(request):
        return httpx.Response(200, json={
            "choices": [{"message": {
                "content": "",
                "tool_calls": [{"id": "call-1", "function": {
                    "name": "add_to_cart",
                    "arguments": "{not-json",
                }}],
            }}],
        })

    provider = GroqProvider(settings(), transport=httpx.MockTransport(handler))
    reply = await provider.complete([{"role": "user", "content": "add dosa"}], [])
    assert len(reply.tool_calls) == 1
    assert reply.tool_calls[0].arguments is None
