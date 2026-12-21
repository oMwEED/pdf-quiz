from pathlib import Path

import pytest

from src import pdf_reader
from src.content_selector import document_chunks
from src.quiz_generator import slots

FILES = [Path("demo/statistics.pdf"), Path("tests/fixtures/閱讀策略.pdf")]


def inputs():
    return [(path.name, path.read_bytes()) for path in FILES]


def test_real_documents_rotate():
    docs = pdf_reader.read_documents(inputs())
    parts = document_chunks(docs)
    assert len({part.id for part in parts}) == len(parts)
    selected = [part.source_file for part, *_ in slots(parts, "mixed", "medium", 5)]
    assert selected == [FILES[i % 2].name for i in range(5)]


def test_duplicate_and_limits(monkeypatch):
    first, second = inputs()
    docs = pdf_reader.read_documents([first, (first[0], second[1])])
    assert len(docs) == len(set(docs)) == 2
    for limit, maximum in [("MAX_TOTAL_BYTES", len(first[1])), ("MAX_PAGES", len(docs[first[0]]))]:
        with monkeypatch.context() as patch:
            patch.setattr(pdf_reader, limit, maximum)
            with pytest.raises(ValueError, match=second[0]):
                pdf_reader.read_documents([first, second])


@pytest.mark.parametrize("data", [b"broken", None])
def test_named_failure(data):
    from test_pdf_reader import pdf_bytes
    with pytest.raises(ValueError, match="problem.pdf"):
        pdf_reader.read_documents([inputs()[0], ("problem.pdf", data or pdf_bytes(""))])


def test_source_validation_and_proofreader():
    from src.proofreader import Issue, corrected
    from src.quiz_generator import candidate
    from src.validators import validate
    from test_quiz_pipeline import Fake

    chunk = document_chunks(pdf_reader.read_documents(inputs()))[0]
    raw = candidate(Fake(), chunk, "single_choice", "medium", 1, [])
    question = validate(raw, chunk, "single_choice", "medium", [])
    assert question.source_file == chunk.source_file
    with pytest.raises(ValueError):
        validate(dict(raw, source_file=FILES[1].name), chunk, "single_choice", "medium", [])
    for field in ("source_file", "source_page", "evidence_quote", "correct_answer"):
        issue = Issue(field=field, original="原", suggestion="改", severity="low", reason="校對")
        assert corrected(question, [issue], chunk) is None


def test_multi_ui(monkeypatch):
    from src import llm_client
    from test_repair_pipeline import Reviewed
    from test_ui_revision import press, start

    monkeypatch.setattr(llm_client, "CompatibleClient", Reviewed)
    app = start()
    files = [(name, data, "application/pdf") for name, data in inputs()]
    app.file_uploader[0].set_value(files).run()
    lines = [item.value for item in app.text]
    assert any("共 2 份講義" in line for line in lines)
    for name, *_ in files:
        assert any(line.startswith(name + " · ") for line in lines)
    press(app, "產生練習題")
    press(app, "交卷")
    questions = app.session_state.quiz.questions
    assert {q.source_file for q in questions} == {file[0] for file in files}
    for q in questions:
        assert f"來源：{q.source_file} · 第 {q.source_page} 頁" in [t.value for t in app.text]
    app.file_uploader[0].set_value(files[:1]).run()
    assert "quiz" not in app.session_state and not app.session_state.submitted
    press(app, "產生練習題")
    app.file_uploader[0].set_value(files).run()
    assert "quiz" not in app.session_state
    app.radio[0].set_value("不連續頁碼").run()
    next(s for s in app.selectbox if s.label == "選擇講義").set_value(files[0][0]).run()
    next(t for t in app.text_input if "頁碼範圍" in t.label).set_value("1-2, 5").run()
    assert "出題範圍：statistics.pdf · 第 1、2、5 頁" in [t.value for t in app.text]
    press(app, "產生練習題")
    assert {q.source_page for q in app.session_state.quiz.questions} == {1, 2, 5}
    assert {q.source_file for q in app.session_state.quiz.questions} == {files[0][0]}


@pytest.mark.parametrize("reported", [None, "", "   ", "./notes.pdf (2)", r" C:\uploads\notes.pdf (2) "])
def test_model_source_aliases(reported):
    from src.content_selector import Chunk
    from src.quiz_generator import candidate
    from src.validators import validate
    from test_quiz_pipeline import Fake

    chunk = Chunk("f002-p001-c01", 1, "原文段落", "notes.pdf (2)")
    raw = candidate(Fake(), chunk, "single_choice", "medium", 1, [])
    q = validate(dict(raw, source_file=reported), chunk, "single_choice", "medium", [])
    assert q.source_file == chunk.source_file
    for wrong in ("notes.pdf", "other.pdf"):
        with pytest.raises(ValueError, match="來源檔名、頁碼、區塊或引文無法核對"):
            validate(dict(raw, source_file=wrong), chunk, "single_choice", "medium", [])


def test_single_file_limit_takes_priority(monkeypatch):
    monkeypatch.setattr(pdf_reader, "MAX_BYTES", 2)
    monkeypatch.setattr(pdf_reader, "MAX_TOTAL_BYTES", 5)
    with pytest.raises(ValueError, match="big.pdf.*20 MB"):
        pdf_reader.read_documents([("big.pdf", b"123456")])
