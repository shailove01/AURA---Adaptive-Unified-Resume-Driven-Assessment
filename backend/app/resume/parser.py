from io import BytesIO
from zipfile import ZipFile

from docx import Document
from pypdf import PdfReader


MAX_RESUME_SIZE_BYTES = 10 * 1024 * 1024
MAX_RESUME_TEXT_CHARACTERS = 100_000
MAX_DOCX_EXPANDED_SIZE_BYTES = 20 * 1024 * 1024
MAX_DOCX_ENTRIES = 500
MAX_PDF_PAGES = 50


class ResumeParseError(ValueError):
    """Raised when a resume is unsupported or cannot be safely read."""


def extract_resume_text(file_name: str, content: bytes) -> str:
    extension = file_name.lower().rsplit(".", maxsplit=1)[-1]

    if not content:
        raise ResumeParseError("The selected file is empty.")

    if len(content) > MAX_RESUME_SIZE_BYTES:
        raise ResumeParseError("Resume must be 10 MB or smaller.")

    if extension == "pdf":
        text = _extract_pdf_text(content)
    elif extension == "docx":
        text = _extract_docx_text(content)
    else:
        raise ResumeParseError("Choose a PDF or DOCX resume.")

    cleaned_text = "\n".join(line.strip() for line in text.splitlines() if line.strip())

    if not cleaned_text:
        raise ResumeParseError("No readable text found. Please use a text-based PDF or DOCX.")

    if len(cleaned_text) > MAX_RESUME_TEXT_CHARACTERS:
        raise ResumeParseError("Resume contains too much text. Please use a shorter document.")

    return cleaned_text


def _extract_pdf_text(content: bytes) -> str:
    if not content.startswith(b"%PDF-"):
        raise ResumeParseError("The file content is not a valid PDF.")

    try:
        reader = PdfReader(BytesIO(content), strict=False)
        if reader.is_encrypted:
            raise ResumeParseError("Password-protected PDFs are not supported.")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ResumeParseError("Resume must have 50 pages or fewer.")

        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except ResumeParseError:
        raise
    except Exception as exc:
        raise ResumeParseError("The PDF could not be read.") from exc


def _extract_docx_text(content: bytes) -> str:
    try:
        with ZipFile(BytesIO(content)) as document_zip:
            entries = document_zip.infolist()
            expanded_size = sum(entry.file_size for entry in entries)
            if len(entries) > MAX_DOCX_ENTRIES:
                raise ResumeParseError("The DOCX file has too many contents.")
            if expanded_size > MAX_DOCX_EXPANDED_SIZE_BYTES:
                raise ResumeParseError("The DOCX file expands beyond the safe limit.")
            if "word/document.xml" not in document_zip.namelist():
                raise ResumeParseError("The file content is not a valid DOCX.")

        document = Document(BytesIO(content))
        paragraph_text = [paragraph.text for paragraph in document.paragraphs]
        table_text = [
            cell.text
            for table in document.tables
            for row in table.rows
            for cell in row.cells
        ]
        return "\n".join(paragraph_text + table_text)
    except ResumeParseError:
        raise
    except Exception as exc:
        raise ResumeParseError("The DOCX file could not be read.") from exc
