import re
from .schemas import Question


def normalize(text):
    cjk = r"\u3400-\u9fff\u3000-\u303f，。！？；：「」『』（）、《》"
    return re.sub(fr"(?<=[{cjk}])\s+(?=[{cjk}])", "", " ".join(text.split()))


def validate(raw, chunk, kind, level, previous):
    q = Question.model_validate(raw)
    ids = [o.id for o in q.options]
    labels = [normalize(o.text) for o in q.options]
    expected = ["A", "B", "C", "D"] if kind == "single_choice" else ["正確", "錯誤"]
    if q.type != kind or q.difficulty != level or ids != expected or q.correct_answer not in ids:
        raise ValueError("題型、難度、選項或答案格式不符")
    if len(set(labels)) != len(ids) or (kind == "true_false" and labels != expected):
        raise ValueError("選項重複或是非選項不符")
    if normalize(q.stem) in {normalize(s) for s in previous}:
        raise ValueError("題目重複")
    if len("".join(q.evidence_quote.split())) < min(4, len("".join(chunk.text.split()))):
        raise ValueError("教材引文過短")
    if (chunk.id != q.source_chunk_id or chunk.page != q.source_page or
            normalize(q.evidence_quote) not in normalize(chunk.text)):
        raise ValueError("來源頁碼、區塊或引文無法核對")
    return q
