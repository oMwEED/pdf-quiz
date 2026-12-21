import pymupdf

MAX_BYTES = 20 * 1024 * 1024
MAX_PAGES = 500


def read_pages(data: bytes) -> list[str]:
    if len(data) > MAX_BYTES:
        raise ValueError("PDF 超過 20 MB，請縮小檔案。")
    try:
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if not pdf.is_pdf or pdf.needs_pass:
                raise ValueError("請上傳可讀取且未加密的 PDF。")
            if len(pdf) > MAX_PAGES:
                raise ValueError("PDF 超過 500 頁，請分割講義。")
            pages = [p.get_text(sort=True).strip() for p in pdf]
    except (RuntimeError, pymupdf.FileDataError, pymupdf.EmptyFileError) as exc:
        raise ValueError("無法讀取 PDF，請重新選擇檔案。") from exc
    if sum(len("".join(p.split())) for p in pages) < 10:
        raise ValueError("文字過少，可能是掃描 PDF，目前不支援 OCR。")
    return pages
