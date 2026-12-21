import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    id: str
    page: int
    text: str
    source_file: str | None = None


def chunks(pages, first, last, size=1800, *, source_file=None, file_index=None):
    if not 1 <= first <= last <= len(pages):
        raise ValueError("請確認起迄頁碼。")
    if size < 1:
        raise ValueError('區塊長度必須為正數。')
    result = []
    for page in range(first, last + 1):
        text = pages[page - 1]
        n = 0
        while text:
            end = min(size, len(text))
            if end < len(text):
                window = text[:end]
                boundaries = list(re.finditer(r"\n\s*\n", window)) or list(re.finditer(r"[。！？\n]", window))
                if boundaries:
                    end = boundaries[-1].end()
            part, text = text[:end].strip(), text[end:]
            n += 1
            if part:
                prefix = f"f{file_index:03}-" if file_index is not None else ""
                result.append(Chunk(f"{prefix}p{page:03}-c{n:02}", page, part, source_file))
    if not result:
        raise ValueError("所選頁碼沒有文字，請調整範圍。")
    return result


_NON_CORE_HEADING = re.compile(
    r"^(?:ref(?:erences?)?|bibliography|outline|agenda|table of contents|thank you|thanks|q\s*&\s*a|"
    r"參考文獻|參考書目|參考資料|延伸閱讀|目錄|大綱|謝謝聆聽|問題與討論|copyright|版權聲明)"
    r"(?:\s*[:：]|\s*$)", re.I,
)
_CITATION = re.compile(r"https?://\S+|ISBN[\s:\dXx-]*|(?:旗標|歐萊禮)\s*[A-Z]?\d*", re.I)


def _is_noise(chunk):
    lines = [line.strip() for line in chunk.text.splitlines() if line.strip()]
    content = [line for line in lines if not line.isdecimal()]
    if not content or _NON_CORE_HEADING.match(content[0]):
        return True
    remaining = _CITATION.sub("", chunk.text)
    letters = sum(c.isalpha() for c in remaining)
    if letters < 12:
        return True
    citation_lines = [line for line in content if _CITATION.search(line)]
    if not citation_lines:
        return False
    # Long bibliographies can contain many letters across individual short entries.
    all_entries = len(citation_lines) == len(content) and all(
        sum(c.isalpha() for c in _CITATION.sub("", line)) < 60 for line in content
    )
    return all_entries or (len(citation_lines) * 2 >= len(content) and letters < 80)


_CHAPTER = re.compile(
    r"^(?:第\s*[零〇一二三四五六七八九十百千兩\d ]+\s*[章節]|"
    r"(?:chapter|section|unit|part)\s+(?:\d+|[ivxlcdm]+)\b)", re.I,
)


def _chapter_cover(chunk):
    lines = [line.strip() for line in chunk.text.splitlines() if line.strip() and not line.strip().isdecimal()]
    if not lines or not _CHAPTER.match(lines[0]):
        return False
    # A section heading can introduce a real lesson on the same page.
    body = _CITATION.sub("", "\n".join(lines[1:]))
    return (sum(c.isalpha() for c in body) < 120
            and not re.search(r"[。！？；]|[a-z]{3,}[.!?](?:\s|$)", body))


def is_low_value_chunk(chunk):
    return (_is_noise(chunk) or _chapter_cover(chunk)
            or sum(c.isalpha() for c in _CITATION.sub("", chunk.text)) < 50)


def teaching_chunks(group):
    substantial = [part for part in group if not is_low_value_chunk(part)]
    if substantial:
        return substantial
    short_lessons = [part for part in group if not _is_noise(part) and not _chapter_cover(part)]
    return short_lessons or [part for part in group if not _is_noise(part)] or group


def select_chunk(parts, index, count):
    return parts[round(index * (len(parts) - 1) / max(count - 1, 1))]


def document_chunks(documents, selected=None, page_numbers=None):
    from collections import deque
    groups = deque()
    for index, (name, pages) in enumerate(documents.items(), 1):
        if selected is not None and selected != name:
            continue
        numbers = page_numbers if page_numbers is not None else range(1, len(pages) + 1)
        group = []
        for page in numbers:
            if pages[page - 1].strip():
                group.extend(chunks(pages, page, page, source_file=name, file_index=index))
        if not group:
            raise ValueError(f"{name}：所選頁碼沒有文字，請調整範圍。")
        groups.append(iter(group))
    result = []
    while groups:
        group = groups.popleft()
        part = next(group, None)
        if part is not None:
            result.append(part)
            groups.append(group)
    return result
