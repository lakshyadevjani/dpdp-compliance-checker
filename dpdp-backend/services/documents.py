"""Only TXT / text-bearing PDF policies, with explicit size and page limits."""
from io import BytesIO
from pathlib import PurePath
from pypdf import PdfReader

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_POLICY_CHARS = 200_000
MAX_PDF_PAGES = 50


class DocumentError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def extract_policy(filename: str, content: bytes) -> str:
    if not content:
        raise DocumentError("Upload a non-empty policy document.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise DocumentError("Maximum upload size is 5 MiB.", 413)
    suffix = PurePath(filename or "").suffix.lower()
    if suffix == ".txt":
        try:
            text = content.decode("utf-8-sig", errors="strict")
        except UnicodeError:
            raise DocumentError("Text files must use UTF-8 encoding.", 415) from None
        if "\x00" in text:
            raise DocumentError("Invalid text document.", 415)
    elif suffix == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise DocumentError("The file does not have a valid PDF signature.", 415)
        try:
            reader = PdfReader(BytesIO(content), strict=True)
            if reader.is_encrypted:
                raise DocumentError("Encrypted PDFs are not supported.")
            if len(reader.pages) > MAX_PDF_PAGES:
                raise DocumentError("PDFs must have at most 50 pages.", 413)
            chunks, count = [], 0
            for page in reader.pages:
                piece = page.extract_text() or ""
                count += len(piece)
                if count > MAX_POLICY_CHARS:
                    raise DocumentError("Extracted policy text is too large.", 413)
                chunks.append(piece)
            text = "\n".join(chunks)
        except DocumentError:
            raise
        except Exception:
            raise DocumentError("Unable to extract text from this PDF. Scanned PDFs require OCR first.") from None
    else:
        raise DocumentError("Only UTF-8 TXT and PDF files are supported.", 415)
    text = text.strip()
    if len(text) > MAX_POLICY_CHARS:
        raise DocumentError("Extracted policy text is too large.", 413)
    if len(text) < 21:
        raise DocumentError("No substantial policy text was found.")
    return text
