from streamlit.testing.v1 import AppTest
from src.demo import DIRECTORY, DemoClient
from src import llm_client


def test_upload_to_score(monkeypatch):
    monkeypatch.setattr(llm_client, "CompatibleClient", DemoClient)
    at = AppTest.from_file("../app.py").run()
    at.file_uploader[0].upload("lesson.pdf",(DIRECTORY/"statistics.pdf").read_bytes(),"application/pdf").run()
    def press(label):
        next(b for b in at.button if b.label==label).click().run()
        assert not at.exception
    press("產生練習題")
    assert len(at.session_state.quiz.questions)==5
    assert at.session_state.quiz.regenerated == 1
    at.run()
    press("交卷")
    assert at.metric[0].value == "0 / 5"
    assert any("來源：lesson.pdf · 第 5 頁" in t.value for t in at.text)


def test_shortage_does_not_release_questions(monkeypatch):
    from test_repair_pipeline import Reviewed
    monkeypatch.setattr(llm_client, "CompatibleClient", lambda: Reviewed("multi"))
    at = AppTest.from_file("../app.py").run()
    at.file_uploader[0].upload("lesson.pdf", (DIRECTORY/"statistics.pdf").read_bytes(), "application/pdf").run()
    next(b for b in at.button if b.label=="產生練習題").click().run()
    assert not at.exception
    assert "缺少 5 題" in at.warning[0].value
    assert not any(b.label=="交卷" for b in at.button)
