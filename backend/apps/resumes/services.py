"""Resume validation and text extraction.

Parsing untrusted documents is a risk, so we: validate size, extension and magic bytes (never the client-declared
type), cap zip expansion for DOCX, cap PDF pages and extracted text, never execute or render content, and treat
every parser failure as a normal FAILED status instead of an error.
"""
import hashlib
import io
import re
import zipfile

from django.conf import settings

ALLOWED = {".pdf": "application/pdf",
           ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
MAX_RESUMES_PER_CANDIDATE = 5
MAX_DOCX_UNCOMPRESSED = 50 * 1024 * 1024
MAX_DOCX_ENTRIES = 2000
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ResumeError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def validate_upload(upload) -> tuple[str, bytes]:
    """Returns (extension, file bytes) or raises ResumeError."""
    name = (upload.name or "").lower()
    ext = "." + name.rsplit(".", 1)[-1] if "." in name else ""
    if ext not in ALLOWED:
        raise ResumeError("Only PDF and DOCX resumes are supported.")
    if upload.size > settings.RESUME_MAX_BYTES:
        raise ResumeError(f"File is too large. The limit is {settings.RESUME_MAX_BYTES // (1024 * 1024)} MB.", 413)
    if upload.size == 0:
        raise ResumeError("The file is empty.")
    data = upload.read(settings.RESUME_MAX_BYTES + 1)
    upload.seek(0)
    if len(data) > settings.RESUME_MAX_BYTES:
        raise ResumeError("File is too large.", 413)
    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise ResumeError("This file is not a valid PDF.")
    else:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                infos = archive.infolist()
                if len(infos) > MAX_DOCX_ENTRIES or sum(i.file_size for i in infos) > MAX_DOCX_UNCOMPRESSED:
                    raise ResumeError("This DOCX file is not acceptable.")
                if "word/document.xml" not in archive.namelist():
                    raise ResumeError("This file is not a valid DOCX document.")
        except zipfile.BadZipFile as exc:
            raise ResumeError("This file is not a valid DOCX document.") from exc
    return ext, data


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _clean(text: str) -> str:
    text = _CONTROL.sub(" ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()[: settings.RESUME_TEXT_MAX_CHARS]


def extract_text(ext: str, data: bytes) -> tuple[str, int]:
    """Returns (text, page_count). Raises ResumeError with a user-safe message on failure."""
    try:
        if ext == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data), strict=False)
            if reader.is_encrypted:
                raise ResumeError("Password-protected PDFs are not supported.")
            pages = reader.pages[: settings.RESUME_MAX_PAGES]
            text = "\n".join((page.extract_text() or "") for page in pages)
            return _clean(text), len(reader.pages)
        from docx import Document

        document = Document(io.BytesIO(data))
        parts = [p.text for p in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
        return _clean("\n".join(parts)), 0
    except ResumeError:
        raise
    except Exception as exc:
        raise ResumeError("We could not read text from this file. Try exporting it again as PDF or DOCX.") from exc


def create_resume(user, upload):
    from .models import Resume

    if user.resumes.count() >= MAX_RESUMES_PER_CANDIDATE:
        raise ResumeError(f"You can keep up to {MAX_RESUMES_PER_CANDIDATE} resumes. Delete one first.", 409)
    ext, data = validate_upload(upload)
    digest = sha256_of(data)
    if user.resumes.filter(sha256=digest).exists():
        raise ResumeError("You already uploaded this exact file.", 409)

    status, error, text, pages = Resume.Status.PROCESSED, "", "", 0
    try:
        text, pages = extract_text(ext, data)
        if len(text) < 50:
            status, error = Resume.Status.FAILED, "Very little text was found. Scanned images are not supported yet."
    except ResumeError as exc:
        status, error = Resume.Status.FAILED, exc.message

    resume = Resume(candidate=user, original_name=(upload.name or "resume")[:255], content_type=ALLOWED[ext],
                    size_bytes=len(data), sha256=digest, extracted_text=text, page_count=pages, status=status,
                    error=error, is_primary=not user.resumes.exists())
    resume.file.save(upload.name, upload, save=False)
    resume.save()
    return resume


def usable_primary_resume(user):
    """The resume interviews are generated from: primary (or newest) with extracted text."""
    qs = user.resumes.filter(status="PROCESSED").exclude(extracted_text="")
    return qs.filter(is_primary=True).first() or qs.first()
