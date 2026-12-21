import json

import httpx
import openai
import pytest

from src import llm_client as llm


KEY = "private-test-key"
MODEL = "z-ai/glm-5.3:free"


def test_reasoning_prefix():
    thought = '<think>```json\n{"guess":1}\n```</think>'
    assert llm.parse_content(thought + '```json\n{"answer":"<think>x</think>"}\n```') == {"answer": "<think>x</think>"}
    with pytest.raises(llm.InvalidReply):
        llm.parse_content('<think>{"guess":1}')


@pytest.mark.parametrize("statuses,detail,hint", [
    ([400, 200], "unsupported reasoning", None),
    ([422, 200], "unknown reasoning parameter", None),
    ([429, 429, 200], "", None),
    ([429, 429, 429], "", "速率上限"),
    ([401], "", "金鑰"), ([403], "", "權限"), ([402], "", "餘額"),
    ([404], "data policy", "Privacy"), ([404], "unknown model", "模型 ID"),
    ([0], "", "逾時"),
])
def test_openrouter_request(monkeypatch, statuses, detail, hint):
    calls, waits = [], []
    def handle(request):
        status = statuses[len(calls)]
        calls.append(json.loads(request.content))
        if status == 0:
            raise httpx.ReadTimeout(KEY, request=request)
        if status == 200:
            return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})
        return httpx.Response(status, json={"error": {"message": f"{detail} Authorization: {KEY}"}})
    transport = httpx.MockTransport(handle)
    monkeypatch.setattr(llm, "OpenAI", lambda **kw: openai.OpenAI(**kw, http_client=httpx.Client(transport=transport)))
    client = llm.CompatibleClient(KEY, llm.OPENROUTER_URL, MODEL, sleep=waits.append)
    with client.api:
        if hint:
            with pytest.raises(llm.ServiceError, match=hint) as caught:
                client.request("", {})
            assert KEY not in str(caught.value) and "Authorization" not in str(caught.value)
        else:
            assert client.request("", {}) == {}
    assert len(calls) == len(statuses)
    assert calls[0]["reasoning"] == {"effort": "low"}
    if statuses[0] in (400, 422):
        assert "reasoning" not in calls[1] and "response_format" in calls[1]
    assert waits == ([1, 2] if statuses[0] == 429 else [])
