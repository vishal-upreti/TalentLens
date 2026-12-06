"""In-memory PDF and Word extraction. A separate process bounds parsing time."""
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import zipfile

MAX_FILE = 4 * 1024 * 1024
MAX_FILES = 10
MAX_PAGES = 40
MAX_TEXT = 120_000


class DocumentError(ValueError):
    pass


def extract_pdf_text(data):
    from pypdf import PdfReader

    if not data.startswith(b"%PDF-"):
        raise DocumentError("The document does not have a PDF signature.")
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted:
        raise DocumentError("Save an unencrypted copy before uploading.")
    if len(reader.pages) > MAX_PAGES:
        raise DocumentError("Use a resume with 40 pages or fewer.")
    return "\n".join(page.extract_text() or "" for page in reader.pages).strip()


def extract_docx_text(data):
    from docx import Document

    with zipfile.ZipFile(BytesIO(data)) as z:
        info = z.infolist()
        if not {"word/document.xml", "[Content_Types].xml"} <= set(z.namelist()):
            raise DocumentError("Choose a Word DOCX document.")
        if len(info) > 350 or sum(i.file_size for i in info) > 24 * 1024 * 1024:
            raise DocumentError("The expanded Word document is too large.")
        if any(i.flag_bits & 1 or "vbaproject" in i.filename.lower() or i.filename.lower().startswith("word/embeddings/") for i in info):
            raise DocumentError("Remove encryption, macros and embedded files.")
    doc = Document(BytesIO(data))
    lines = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            lines.append(" | ".join(c.text.strip() for c in row.cells if c.text.strip()))
    return "\n".join(lines).strip()


def extract_resume_text(filename, data):
    extension = Path(filename).suffix.lower()
    if extension not in (".pdf", ".docx"):
        raise DocumentError("Choose a PDF or DOCX resume.")
    if not 0 < len(data) <= MAX_FILE:
        raise DocumentError("Use a nonempty document up to 4 MiB.")
    try:
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), extension],
                                input=data, capture_output=True, timeout=15)
        if result.returncode:
            raise DocumentError("The parser could not read this document.")
        parsed = json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        raise DocumentError("The document took too long to read. Try a simpler copy.") from None
    if "error" in parsed:
        raise DocumentError(parsed["error"])
    return parsed["text"]


def worker():
    if sys.platform.startswith("linux"):
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
    try:
        data = sys.stdin.buffer.read(MAX_FILE + 1)
        if not 0 < len(data) <= MAX_FILE:
            raise DocumentError("Use a nonempty document up to 4 MiB.")
        text = extract_pdf_text(data) if sys.argv[1] == ".pdf" else extract_docx_text(data)
        if len(text.strip()) < 30:
            raise DocumentError("Too little selectable text. Export a text PDF or DOCX. Scanned images need OCR.")
        if len(text) > MAX_TEXT:
            raise DocumentError("Use a resume with at most 120,000 characters.")
        result = {"text": text}
    except DocumentError as exc:
        result = {"error": str(exc)}
    except Exception:
        result = {"error": "The document could not be read. Save a fresh copy and try again."}
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=True).encode("ascii"))


if __name__ == "__main__":
    worker()
