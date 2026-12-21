import httpx
import openai
import pytest
from src import llm_client


def test_missing_key(monkeypatch):
    monkeypatch.setattr(llm_client, "load_dotenv", lambda: None)
    monkeypatch.delenv("API_KEY", raising=False)
    with pytest.raises(llm_client.ServiceError, match="API_KEY"):
        llm_client.CompatibleClient()


@pytest.mark.parametrize("mode", ["timeout","unavailable","malformed","ok"])
def test_transport(monkeypatch, mode):
    def handle(request):
        if mode == "timeout":
            raise httpx.ReadTimeout("timeout", request=request)
        if mode == "unavailable":
            return httpx.Response(503)
        return httpx.Response(200, json={"choices":[{"message":{"content":"{}" if mode=="ok" else "oops"}}]})
    sdk = openai.OpenAI(api_key="offline", base_url="https://offline.invalid/v1", max_retries=0,
                        http_client=httpx.Client(transport=httpx.MockTransport(handle)))
    monkeypatch.setenv("API_KEY", "offline")
    monkeypatch.setattr(llm_client, "OpenAI", lambda **kwargs: sdk)
    client = llm_client.CompatibleClient()
    with sdk:
        if mode=="ok":
            assert client.request("指令", {}) == {}
        else:
            with pytest.raises(llm_client.InvalidReply if mode=="malformed" else llm_client.ServiceError):
                client.request("指令", {})
