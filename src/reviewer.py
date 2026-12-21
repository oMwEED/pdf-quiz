from typing import Annotated

from pydantic import Field

from .prompts import QUALITY
from .validators import UnclearQuestion, multiple_answers
from .schemas import ReviewRecord
from .llm_client import review_reply

SOLVE = """依教材獨立解題，逐項評估。輸出 supported（可成立的選項 id 陣列）、clear（題意清楚且條件充分的布林值）、
reason（理由）。題幹必須自足，直接點名概念，禁止使用「依據此頁面」「根據本段」「上圖」「此投影片中」等依賴原頁的指代。禁止考參考書目（Ref / References）、文獻編號、出版社或書號、ISBN、網址、封面作者或日期、版權、目錄架構、檔名或頁碼本身。違反時回傳 clear=false，並於 reason 說明具體修改理由。JSON 範例 {"supported":["B"],"clear":true,"reason":"教材理由"}。多選題請回傳教材支持的所有正確選項代號陣列。若無解、單選有多解、歧義或超出教材，請如實反映。""" + QUALITY + "違反時回傳 clear=false。"
EXPLAIN = """核對解析是否符合教材、題意與獨立驗答。多選題須確認解析涵蓋每個正解與干擾項，且與標準答案一致。輸出 clear（具實質知識考點的布林值）、consistent（布林值）及 reason（理由）。JSON 範例 {"clear":true,"consistent":true,"reason":"解析符合教材"}。""" + QUALITY + "純考章名、拆字或無學科知識考點時，必須判 clear=false 並說明原因。"


class Solution(ReviewRecord):
    supported: list[str]
    clear: bool
    reason: str


class MultipleSolution(Solution):
    supported: list[str] | Annotated[str, Field(min_length=0)]


class Assessment(ReviewRecord):
    clear: bool = True  # Older review replies contain only consistent and reason.
    consistent: bool
    reason: str


def review(client, q, chunk):
    data = dict(type=q.type, source=chunk.text, stem=q.stem, options=[o.model_dump() for o in q.options])
    solved = review_reply(MultipleSolution if q.type == "multiple_choice" else Solution, client, SOLVE, data)
    if not solved.clear:
        raise UnclearQuestion(f"題意不清或條件不足：{solved.reason}")
    if q.type == "multiple_choice":
        if multiple_answers(solved.supported) != q.correct_answer:
            raise ValueError("獨立驗答與多選答案集合不一致")
    elif len(solved.supported) != 1:
        raise ValueError("存在多個合理答案" if solved.supported else "教材無法支持任何答案")
    elif solved.supported != [q.correct_answer]:
        raise ValueError("獨立驗答與原答案不一致")
    check = review_reply(Assessment, client, EXPLAIN, dict(data, answer=q.correct_answer, explanation=q.explanation))
    if not check.clear:
        raise UnclearQuestion(f"請改考實質知識概念：{check.reason}")
    if not check.consistent:
        raise ValueError("解析與教材不符")
