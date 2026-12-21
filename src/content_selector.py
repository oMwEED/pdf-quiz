import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    id: str
    page: int
    text: str


def chunks(pages, first, last, size=1800):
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
                result.append(Chunk(f"p{page:03}-c{n:02}", page, part))
    if not result:
        raise ValueError("所選頁碼沒有文字，請調整範圍。")
    return result


def select_chunk(parts, index, count):
    return parts[round(index * (len(parts) - 1) / max(count - 1, 1))]
