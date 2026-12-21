import re
from typing import Literal
from pydantic import Field
from .schemas import ReviewRecord
from .llm_client import review_reply

PROOF = """校對題幹、選項與解析的錯漏字、多字、標點、簡繁與語句。回傳 {"issues":[]} ，issues 為問題陣列，每項含
field (stem/options.B.text/explanation)、original、suggestion、reason、severity (low/high)。
僅明確、不改變語意的錯字或標點列 low。保護教材術語、名稱、變數與公式，不確定列 high。"""


class Issue(ReviewRecord):
    field: str
    original: str
    suggestion: str = Field(min_length=0)
    reason: str
    severity: Literal["low", "high"]


class Proof(ReviewRecord):
    issues: list[Issue]


def proofread(client, q, chunk):
    data = q.model_dump(include={"stem", "options", "explanation"})
    return review_reply(Proof, client, PROOF, {"text": data, "source": chunk.text}).issues


def corrected(q, issues, chunk, retained=None):
    raw = q.model_dump()
    for issue in issues:
        old, new = issue.original, issue.suggestion
        if issue.severity != "low" or old == new:
            return None
        target, key = raw, issue.field
        if key not in ("stem", "explanation"):
            match = re.fullmatch(r"options\.([ABCD])\.text", key)
            if not match or q.type != "single_choice":
                return None
            target, key = raw["options"]["ABCD".index(match[1])], "text"
        if target[key].count(old) != 1:
            return None
        if old in chunk.text and (re.search(r"[A-Za-z0-9=+×÷∑√]", old) or re.fullmatch(r"[\u3400-\u9fff]{2,}", old)):
            if retained is not None:
                retained.append(old)
            continue
        if not re.fullmatch(r"[\u3400-\u9fff。，、！？；：「」『』（）《》〈〉【】…—]+", old + new):
            return None
        target[key] = target[key].replace(old, new)
    return raw
