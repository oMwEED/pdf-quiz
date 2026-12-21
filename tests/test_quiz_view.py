from streamlit.testing.v1 import AppTest
from test_repair_pipeline import Reviewed
from src.repair import generate
from src.content_selector import Chunk


def test_navigation_grading_and_reset():
    at = AppTest.from_file("../app.py").run()
    at.session_state.quiz = generate(Reviewed(), [Chunk("c", 1, "教材原文")], "single_choice", "easy", 5)
    at.session_state.material = "教材.pdf"
    at.session_state.quiz.questions[0].options[0].text = "從 $5 到 $10"
    at.session_state.answers = {}
    at.session_state.index = 0
    at.session_state.submitted = False
    at.session_state.attempt = 1
    at.run()
    def press(label):
        next(b for b in at.button if b.label == label).click().run()
        assert not at.exception
    assert not any("正確答案：" in t.value for t in at.text)
    assert at.radio[0].options[0] == r"A. 從 \$5 到 \$10"
    at.radio[0].set_value("A").run()
    press("下一題")
    press("上一題")
    assert at.radio[0].value == "A"
    press("交卷")
    assert at.metric[0].value == "1 / 5"
    assert any("教材第 1 頁" in t.value for t in at.text)
    assert not at.radio
    press("重新作答")
    assert at.radio[0].value is None
