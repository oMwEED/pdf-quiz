import re
from .schemas import Question


class UnclearQuestion(ValueError):
    pass


_TITLE_METADATA = re.compile(
    r"章節標題的(?:字面)?組成|作為章節主題名稱時|此章節主題名稱為|"
    r"標題[「『][^」』]{1,80}[」』]呈現的資訊|[」』]是章序標示|"
    r"(?:章名|章節標題|主題名稱)(?:中)?包含.{1,50}(?:兩個詞|字詞)"
)


def normalize(text):
    cjk = r"\u3400-\u9fff\u3000-\u303f，。！？；：「」『』（）、《》"
    return re.sub(fr"(?<=[{cjk}])\s+(?=[{cjk}])", "", " ".join(text.split()))


def multiple_answers(value):
    if isinstance(value, str):
        value = list(re.sub(r"[、,，;/\s]", "", value))
    if not isinstance(value, list) or any(
        not isinstance(item, str) or item.strip().upper() not in ("A", "B", "C", "D") for item in value
    ):
        raise ValueError("多選答案限 A/B/C/D，請回傳正確選項代號陣列")
    answers = sorted({item.strip().upper() for item in value})
    if not 2 <= len(answers) <= 4:
        raise ValueError("多選題需要 2～4 個不同正解")
    return answers


def validate(raw, chunk, kind, level, previous):
    if isinstance(raw, dict):
        if kind == "multiple_choice":
            raw = dict(raw, correct_answer=multiple_answers(raw.get("correct_answer")))
        reported = raw.get("source_file")
        if reported is None or (isinstance(reported, str) and not reported.strip()):
            raw = dict(raw, source_file=chunk.source_file)
        elif isinstance(reported, str) and chunk.source_file is not None:
            basename = re.split(r"[/\\]", reported.strip())[-1].strip()
            if reported == chunk.source_file or basename == chunk.source_file.strip():
                raw = dict(raw, source_file=chunk.source_file)
            else:
                raise ValueError("來源檔名、頁碼、區塊或引文無法核對")
    q = Question.model_validate(raw)
    ids = [o.id for o in q.options]
    labels = [normalize(o.text) for o in q.options]
    expected = ["A", "B", "C", "D"] if kind != "true_false" else ["正確", "錯誤"]
    if q.type != kind or q.difficulty != level or ids != expected or (kind != "multiple_choice" and q.correct_answer not in ids):
        raise ValueError("題型、難度、選項或答案格式不符")
    if len(set(labels)) != len(ids) or (kind == "true_false" and labels != expected):
        raise ValueError("選項重複或是非選項不符")
    if any(_TITLE_METADATA.search(text) for text in [normalize(q.stem), *labels]):
        raise UnclearQuestion("題目僅考章節標題的字面組成，請改考實質知識概念。")
    if normalize(q.stem) in {normalize(s) for s in previous}:
        raise ValueError("題目重複")
    if len("".join(q.evidence_quote.split())) < min(4, len("".join(chunk.text.split()))):
        raise ValueError("教材引文過短")
    if (q.source_file != chunk.source_file or chunk.id != q.source_chunk_id or chunk.page != q.source_page or
            normalize(q.evidence_quote) not in normalize(chunk.text)):
        raise ValueError("來源檔名、頁碼、區塊或引文無法核對")
    return q
