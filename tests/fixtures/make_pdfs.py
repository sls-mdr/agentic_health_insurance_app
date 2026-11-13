"""Builds the PDF fixtures with the standard library only.

notice.pdf  – text PDF of infra/seed/notices/N001_hilfsmittel_ablehnung.md
scanned.pdf – image-only PDF (no text layer), like a scan without OCR
Run: uv run python tests/fixtures/make_pdfs.py
"""

import zlib
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parents[1]


def _pdf(objects: list[bytes]) -> bytes:
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
            .encode())
    return bytes(out)


def _stream(data: bytes, extra: str = "") -> bytes:
    return f"<< /Length {len(data)} {extra}>>\nstream\n".encode() + data + b"\nendstream"


def _escape(line: str) -> bytes:
    raw = line.encode("cp1252", errors="replace")
    return raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def text_pdf(text: str) -> bytes:
    lines = []
    for para in text.splitlines():
        while len(para) > 95:
            cut = para.rfind(" ", 0, 95)
            lines.append(para[:cut])
            para = para[cut + 1:]
        lines.append(para)
    pages = [lines[i:i + 60] for i in range(0, len(lines), 60)]
    n = len(pages)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(n))
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode(),
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
               b"/Encoding /WinAnsiEncoding >>"]
    for i, page in enumerate(pages):
        content = b"BT /F1 10 Tf 12 TL 50 800 Td " + b" ".join(
            b"(" + _escape(ln) + b") '" for ln in page) + b" ET"
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                       f"/Resources << /Font << /F1 3 0 R >> >> "
                       f"/Contents {5 + 2 * i} 0 R >>".encode())
        objects.append(_stream(content))
    return _pdf(objects)


def image_pdf() -> bytes:
    w, h = 200, 100
    pixels = bytes((x * y) % 256 for y in range(h) for x in range(w))
    image = zlib.compress(pixels)
    content = b"q 400 0 0 200 100 500 cm /Im1 Do Q"
    return _pdf([
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /XObject << /Im1 4 0 R >> >> /Contents 5 0 R >>",
        _stream(image, f"/Type /XObject /Subtype /Image /Width {w} /Height {h} "
                       "/ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode "),
        _stream(content),
    ])


if __name__ == "__main__":
    notice = (ROOT / "infra/seed/notices/N001_hilfsmittel_ablehnung.md").read_text()
    (HERE / "notice.pdf").write_bytes(text_pdf(notice))
    (HERE / "scanned.pdf").write_bytes(image_pdf())
    print("ok")
