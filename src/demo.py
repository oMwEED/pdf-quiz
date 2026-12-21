"""固定教材的離線演示。回覆均為範例資料。"""
import json
from pathlib import Path
from .prompts import GENERATE
from .proofreader import PROOF
from .reviewer import SOLVE, EXPLAIN

DIRECTORY = Path(__file__).resolve().parents[1] / "demo"


class DemoClient:
    def __init__(self):
        self.rows = json.loads((DIRECTORY / "lesson.json").read_text(encoding="utf-8"))

    def request(self, instruction, data):
        if instruction == GENERATE:
            n = data["number"]
            term, definition = self.rows[n-1]
            options = [self.rows[(n-1+i) % 5][0] for i in range(4)]
            offset = n % 4
            options = options[offset:] + options[:offset]
            stem = f"哪一個名詞符合這段定義？{definition}"
            if n == 1:
                stem = stem.replace("名詞", "名辭")
            if n == 2 and not data["feedback"]:
                stem = "哪些名詞屬於統計用語？"
            return dict(id=str(n), type="single_choice", difficulty="medium", stem=stem,
                        options=[dict(id=k, text=v) for k,v in zip("ABCD", options)],
                        correct_answer="ABCD"[options.index(term)], explanation=term+"的定義是"+definition,
                        source_chunk_id=data["source"]["id"], source_page=n, evidence_quote=definition)
        if instruction == PROOF:
            issues = []
            if "名辭" in data["text"]["stem"]:
                issues.append(dict(field="stem", original="名辭", suggestion="名詞", reason="用字錯誤", severity="low"))
            return dict(issues=issues)
        if instruction == SOLVE:
            if "哪些名詞" in data["stem"]:
                return dict(supported=["A","B","C","D"], clear=True, reason="四項均為統計用語")
            term = next(t for t,d in self.rows if d in data["stem"])
            return dict(supported=[o["id"] for o in data["options"] if o["text"] == term], clear=True, reason="教材定義")
        assert instruction == EXPLAIN
        return dict(consistent=True, reason="符合固定教材")
