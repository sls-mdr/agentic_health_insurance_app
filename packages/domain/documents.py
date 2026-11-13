"""Text extraction for uploaded notices (design 6.1: no OCR)."""

import io

MIN_TEXT_CHARS = 200


class UnreadableDocument(Exception):
    pass


def extract_text(filename: str, data: bytes) -> str:
    if filename.lower().endswith(".pdf"):
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError

        try:
            reader = PdfReader(io.BytesIO(data))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
        except (PdfReadError, ValueError, KeyError, OSError) as exc:
            raise UnreadableDocument("pdf could not be parsed") from exc
    else:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise UnreadableDocument("too little text")
    return text.strip()
