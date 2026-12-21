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


MAX_TOTAL_BYTES = 50 * 1024 * 1024


def read_documents(files):
    documents = {}
    total_bytes = total_pages = 0
    for name, data in files:
        label = name
        serial = 1
        while label in documents:
            serial += 1
            label = f"{name} ({serial})"
        try:
            if len(data) > MAX_BYTES:
                raise ValueError("PDF 超過 20 MB，請縮小檔案。")
            total_bytes += len(data)
            if total_bytes > MAX_TOTAL_BYTES:
                raise ValueError("上傳總大小超過 50 MB。")
            pages = read_pages(data)
            total_pages += len(pages)
            if total_pages > MAX_PAGES:
                raise ValueError("上傳講義合計超過 500 頁。")
            documents[label] = pages
        except ValueError as exc:
            raise ValueError(f"{label}：{exc}") from exc
    return documents
