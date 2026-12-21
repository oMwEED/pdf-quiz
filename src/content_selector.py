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
