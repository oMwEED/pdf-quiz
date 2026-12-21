import pytest

from src import llm_client
from src.content_selector import Chunk
from src.demo import DIRECTORY
from src.grading import grade
from src.proofreader import Issue, corrected
from src.prompts import GENERATE
from src.quiz_generator import candidate, slots
from src.repair import generate
from src.reviewer import SOLVE
from src.validators import validate
from test_repair_pipeline import Reviewed
from test_ui_revision import press, start, upload


SOURCE = Chunk("c", 1, "教材原文", "教材.pdf")


def question(answer):
    raw = candidate(Reviewed(), SOURCE, "multiple_choice", "easy", 1, [])
    return validate(dict(raw, correct_answer=answer), SOURCE, "multiple_choice", "easy", [])


LOWERCASE_ANSWERS = [["a", "c"], "a, c", "a、c", "ac", "a;c", "c/a"]


@pytest.mark.parametrize("answer", [*LOWERCASE_ANSWERS, ["C", "A", "A"], ["C", "A"], "A, C", "A、C", "AC", "ABCD"])
def test_model_answers(answer):
    expected = list("ABCD") if answer == "ABCD" else ["A", "C"]
    assert question(answer).correct_answer == expected


@pytest.mark.parametrize("answer", [[], ["A"], "AA", "ACE", ["A", "E"]])
def test_invalid_answers(answer):
    with pytest.raises(ValueError, match="多選"):
        question(answer)


def test_mixed_three():
    assert {kind for _, kind, *_ in slots([SOURCE], "mixed", "easy", 3)} == {
        "single_choice", "true_false", "multiple_choice"
    }


def test_proofreading():
    q = question("AC")
    q.options[3].text = "正卻"
    issue = Issue(field="options.D.text", original="正卻", suggestion="正確", reason="錯字", severity="low")
    assert corrected(q, [issue], SOURCE)["options"][3]["text"] == "正確"
    issue.field = "correct_answer"
    assert corrected(q, [issue], SOURCE) is None


@pytest.mark.parametrize("supported", [*LOWERCASE_ANSWERS, "C、A", "", ["A"], ["A", "B", "C"]])
def test_independent_review(supported):
    class Client(Reviewed):
        def request(self, instruction, data):
            if instruction == GENERATE and data["feedback"]:
                self.retried = True
            if instruction == SOLVE:
                assert data["type"] == "multiple_choice"
                assert "correct_answer" not in data and "explanation" not in data
                return dict(supported=supported, clear=True, reason="依據教材")
            return super().request(instruction, data)

    client = Client()
    report = generate(client, [SOURCE], "multiple_choice", "easy", 1)
    if supported == "C、A" or supported in LOWERCASE_ANSWERS:
        assert len(report.questions) == 1
    else:
        assert client.retried and report.excluded == 1


@pytest.mark.parametrize("answer, score", [(["C", "A"], 1), (["A"], 0), (["A", "B", "C"], 0),
                                          (None, 0), ([], 0)])
def test_grading(answer, score):
    q = question("AC")
    assert grade([q], {q.id: answer}) == (score, 1, score * 100)


def test_checkboxes(monkeypatch):
    monkeypatch.setattr(llm_client, "CompatibleClient", Reviewed)
    app = start()
    upload(app, (DIRECTORY / "statistics.pdf").read_bytes())
    next(s for s in app.selectbox if s.label == "題型").select("多選題").run()
    press(app, "產生練習題")
    app.checkbox[0].check().run()
    assert any("已作答 1 /" in c.value for c in app.sidebar.caption)
    app.checkbox[0].uncheck().run()
    assert any("已作答 0 /" in c.value for c in app.sidebar.caption)
    app.checkbox[0].check().run()
    app.checkbox[2].check().run()
    press(app, "下一題")
    press(app, "上一題")
    assert [c.value for c in app.checkbox] == [True, False, True, False]
    press(app, "交卷")
    assert not app.checkbox and app.metric[0].value == "1 / 5"
    assert any("A. A、C. C" in t.value for t in app.text)
    assert any("未作答" in t.value for t in app.text)
    press(app, "重新作答")
    assert not any(c.value for c in app.checkbox)
    app.checkbox[1].check().run()
    press(app, "交卷")
    press(app, "產生新題目")
    assert not app.session_state.answers
    press(app, "產生練習題")
    assert not any(c.value for c in app.checkbox)
    app.checkbox[1].check().run()
    keys = [c.key for c in app.checkbox]
    app.file_uploader[0].clear().run()
    assert not app.session_state.answers
    assert all(key not in app.session_state for key in keys)
