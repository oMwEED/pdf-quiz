import pytest
from streamlit.errors import StreamlitSecretNotFoundError

from src import llm_client


def test_cloud_config(monkeypatch):
    captured = {}
    monkeypatch.setattr(llm_client, "load_dotenv", lambda: None)
    monkeypatch.setattr(llm_client, "OpenAI", lambda **kwargs: captured.update(kwargs))
    monkeypatch.setenv("API_KEY", " local-key ")
    monkeypatch.setenv("BASE_URL", "  ")
    monkeypatch.delenv("MODEL", raising=False)
    monkeypatch.setattr(llm_client.st, "secrets", {
        "API_KEY": "cloud-key", "BASE_URL": " https://example.org/v1 ", "MODEL": " cloud "
    })
    client = llm_client.CompatibleClient()
    assert captured["api_key"] == "local-key"
    assert captured["base_url"] == "https://example.org/v1"
    assert client.model == "cloud"


@pytest.mark.parametrize("missing_file", [True, False])
def test_missing_credentials(monkeypatch, missing_file):
    class MissingSecrets:
        def get(self, key):
            raise StreamlitSecretNotFoundError("No secrets file")

    monkeypatch.setattr(llm_client, "load_dotenv", lambda: None)
    monkeypatch.setenv("API_KEY", "   ")
    monkeypatch.setattr(llm_client.st, "secrets", MissingSecrets() if missing_file else {"API_KEY": "  "})
    with pytest.raises(llm_client.ServiceError, match="API_KEY"):
        llm_client.CompatibleClient()

def test_byok_and_server_key_scope(monkeypatch):
    monkeypatch.setenv("API_KEY", "fixture-server-key")
    monkeypatch.setenv("BASE_URL", "https://server.example/v1")
    monkeypatch.setenv("MODEL", "server-model")
    client = llm_client.CompatibleClient(" visitor-key ", " https://custom.example/v1 ", " custom/model ")
    with client.api:
        assert client.api.api_key == "visitor-key"
        assert str(client.api.base_url) == "https://custom.example/v1/"
        assert client.model == "custom/model"
    with pytest.raises(llm_client.ServiceError, match="API Key"):
        llm_client.CompatibleClient(base_url="https://custom.example/v1")


def test_sidebar_key_and_custom_model(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from src.demo import DemoClient, DIRECTORY

    monkeypatch.setenv("API_KEY", "fixture-server-key")
    captured = {}
    def create(**overrides):
        captured.update(overrides)
        return DemoClient()

    monkeypatch.setattr(llm_client, "CompatibleClient", create)
    app = AppTest.from_file("../app.py").run()
    assert app.text_input[0].value == ""
    assert "fixture-server-key" not in str(app.main.proto)
    assert any("已偵測到環境預設金鑰" in item.value for item in app.caption)
    widget = lambda group, label: next(item for item in group if item.label == label)
    widget(app.selectbox, "供應商").select("自訂相容端點").run()
    widget(app.text_input, "自訂 Base URL").input("https://visitor.example/v1")
    widget(app.text_input, "API Key").input("fixture-visitor")
    widget(app.selectbox, "模型").select("自訂模型 ID").run()
    widget(app.text_input, "自訂模型 ID").input("custom/model")
    app.file_uploader[0].upload("lesson.pdf", (DIRECTORY / "statistics.pdf").read_bytes(), "application/pdf").run()
    widget(app.button, "產生練習題").click().run()
    assert captured == dict(base_url="https://visitor.example/v1", api_key="fixture-visitor", model="custom/model")
    assert not app.exception


def test_upload_without_key(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from src.demo import DIRECTORY

    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setattr(llm_client, "load_dotenv", lambda: None)
    app = AppTest.from_file("../app.py").run()
    app.file_uploader[0].upload("lesson.pdf", (DIRECTORY / "statistics.pdf").read_bytes(), "application/pdf").run()
    next(b for b in app.button if b.label == "產生練習題").click().run()
    assert any("API Key" in item.value and "離線展示" in item.value for item in app.warning)
    assert not app.exception

@pytest.mark.parametrize("model_id", [
    "deepseek/deepseek-v4.1-flash-1214", "google/gemini-2.5-flash", "qwen/qwen3-32b:free",
])
def test_custom_model_click_and_provider_roundtrip(monkeypatch, model_id):
    from streamlit.testing.v1 import AppTest
    from src.demo import DIRECTORY, DemoClient

    monkeypatch.setenv("BASE_URL", llm_client.OPENROUTER_URL)
    monkeypatch.setenv("MODEL", "server/model")
    calls = []
    def create(**settings):
        calls.append(settings)
        return DemoClient()

    monkeypatch.setattr(llm_client, "CompatibleClient", create)
    app = AppTest.from_file("../app.py").run()
    def widget(group, label):
        return next(item for item in group if item.label == label)

    app.file_uploader[0].upload("lesson.pdf", (DIRECTORY / "statistics.pdf").read_bytes(), "application/pdf").run()
    widget(app.selectbox, "模型").select("自訂模型 ID").run()
    widget(app.button, "產生練習題").click().run()
    assert any("請輸入自訂模型 ID" in w.value for w in app.warning)
    assert calls == []
    widget(app.text_input, "自訂模型 ID").input(model_id)
    widget(app.button, "產生練習題").click().run()
    assert calls == [{"model": model_id}]
    widget(app.selectbox, "供應商").select("OpenAI").run()
    widget(app.selectbox, "模型").select("自訂模型 ID").run()
    widget(app.text_input, "自訂模型 ID").input("other-model").run()
    widget(app.selectbox, "供應商").select("OpenRouter").run()
    assert widget(app.text_input, "自訂模型 ID").value == model_id
    assert not app.exception
