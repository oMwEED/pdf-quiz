from .schemas import ReviewRecord
from .llm_client import review_reply

SOLVE = """依教材獨立解題，逐項評估。輸出 supported（可成立的選項 id 陣列）、clear（題意清楚且條件充分的布林值）、
reason（理由）。JSON 範例 {"supported":["B"],"clear":true,"reason":"教材理由"}。若無解、多解、歧義或超出教材，請如實反映。"""
EXPLAIN = """核對解析是否符合教材、題意與獨立驗答。輸出 consistent（布林值）及 reason（理由）。JSON 範例 {"consistent":true,"reason":"解析符合教材"}。"""


class Solution(ReviewRecord):
    supported: list[str]
    clear: bool
    reason: str


class Assessment(ReviewRecord):
    consistent: bool
    reason: str


def review(client, q, chunk):
    data = dict(source=chunk.text, stem=q.stem, options=[o.model_dump() for o in q.options])
    solved = review_reply(Solution, client, SOLVE, data)
    if not solved.clear:
        raise ValueError("題意不清或條件不足")
    if len(solved.supported) != 1:
        raise ValueError("存在多個合理答案" if solved.supported else "教材無法支持任何答案")
    if solved.supported != [q.correct_answer]:
        raise ValueError("獨立驗答與原答案不一致")
    check = review_reply(Assessment, client, EXPLAIN, dict(data, answer=q.correct_answer, explanation=q.explanation))
    if not check.consistent:
        raise ValueError("解析與教材不符")
