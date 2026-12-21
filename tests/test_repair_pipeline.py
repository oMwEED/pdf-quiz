import pytest
from src.content_selector import Chunk
from src.prompts import GENERATE
from src.proofreader import PROOF
from src.reviewer import SOLVE, EXPLAIN
from src.repair import generate
from test_quiz_pipeline import Fake


class Reviewed(Fake):
    def __init__(self, fault=""):
        self.fault = fault
        self.proofs = 0

    def request(self, instruction, data):
        if instruction == GENERATE:
            raw = super().request(instruction, data)
            raw["stem"] += "請選擇正卻的 API"
            if self.fault == "missing":
                del raw["stem"]
            elif self.fault == "option":
                raw["options"][1]["text"] = raw["options"][0]["text"]
            elif self.fault == "page":
                raw["source_page"] += 1
            elif self.fault == "answer":
                raw["correct_answer"] = "Z"
            elif self.fault == "chunk":
                raw["source_chunk_id"] = "fake"
            return raw
        if instruction == PROOF:
            self.proofs += 1
            issues = []
            if self.fault in ("typo", "changed", "term") and "正卻" in data["text"]["stem"]:
                old, new = ("API", "介面") if self.fault == "term" else ("正卻", "正確")
                issues.append(dict(field="stem", original=old, suggestion=new, reason="校對", severity="low"))
            return dict(issues=issues)
        if instruction == SOLVE:
            assert "correct_answer" not in data and "explanation" not in data
            answer = data["options"][0]["id"]
            supported = {"multi": ["A","B"], "none": [], "wrong": ["B"], "changed": ["A","B"]}.get(self.fault, [answer])
            if data["type"] == "multiple_choice":
                supported = ["C", "A"]
            return dict(supported=supported, clear=True, reason="依據教材")
        assert instruction == EXPLAIN
        return dict(consistent=self.fault != "explanation", reason="解析核對")


@pytest.mark.parametrize("fault", ["missing","option","answer","page","chunk","multi","none","wrong","explanation","changed"])
def test_exclude(fault):
    report = generate(Reviewed(fault), [Chunk("c", 1, "API 教材")], "single_choice", "easy", 1)
    assert not report.questions and report.excluded == 1 and len(report.history) == 3


def test_correct_and_recheck():
    client = Reviewed("typo")
    report = generate(client, [Chunk("c", 1, "API 教材")], "single_choice", "easy", 1)
    assert client.proofs == 2 and "正確" in report.questions[0].stem
    assert [e["status"] for e in report.history] == ["REVISE","PASS"]


def test_unclear_question_retries_next_teaching_page_with_reason():
    class Reviewer(Reviewed):
        def request(self, instruction, data):
            if instruction == SOLVE and data["source"].startswith("第一"):
                return dict(clear=False, supported=[], reason="題幹依賴原頁")
            if instruction == GENERATE and data["source"]["page"] == 2:
                assert "題幹依賴原頁" in data["feedback"]
            return super().request(instruction, data)

    parts = [Chunk("p1", 1, "第一段介紹反向傳播如何計算各層的梯度。"),
             Chunk("p2", 2, "第二段解釋梯度下降如何更新模型參數。")]
    report = generate(Reviewer(), parts, "single_choice", "easy", 1)
    assert report.regenerated == 1
    assert report.questions[0].source_page == 2
