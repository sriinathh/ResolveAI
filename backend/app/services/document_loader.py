from dataclasses import dataclass
from pathlib import Path
import zipfile
import fitz
from docx import Document as DocxDocument
from .text_cleaner import clean_text

class DocumentExtractionError(ValueError): pass
class OCRRequiredError(DocumentExtractionError): pass

@dataclass(frozen=True)
class ExtractedPage:
    text: str
    page_number: int | None = None

def extract_pdf(path: Path) -> list[ExtractedPage]:
    pages=[]
    try:
        with fitz.open(path) as pdf:
            for index,page in enumerate(pdf, start=1):
                text=clean_text(page.get_text("text"))
                if text: pages.append(ExtractedPage(text,index))
    except Exception as exc:
        raise DocumentExtractionError("Could not read this PDF file") from exc
    if not pages: raise OCRRequiredError("This PDF has no extractable text. OCR is required before it can be indexed.")
    return pages

def extract_docx(path: Path) -> list[ExtractedPage]:
    try:
        if not zipfile.is_zipfile(path): raise DocumentExtractionError("The DOCX file is not a valid Office document")
        doc=DocxDocument(path)
        blocks=[p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells=[clean_text(cell.text) for cell in row.cells]
                line=" | ".join(cell for cell in cells if cell)
                if line: blocks.append(line)
        text=clean_text("\n\n".join(blocks))
    except DocumentExtractionError: raise
    except Exception as exc: raise DocumentExtractionError("Could not read this DOCX file") from exc
    if not text: raise DocumentExtractionError("This DOCX file contains no extractable text")
    return [ExtractedPage(text,None)]

def extract_txt(path: Path) -> list[ExtractedPage]:
    raw=path.read_bytes()
    if b"\x00" in raw: raise DocumentExtractionError("The TXT file contains binary data")
    try: text=raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try: text=raw.decode("cp1252")
        except UnicodeDecodeError as exc: raise DocumentExtractionError("The TXT file encoding is not supported") from exc
    text=clean_text(text)
    if not text: raise DocumentExtractionError("The TXT file is empty")
    return [ExtractedPage(text,None)]

def load_document(path: Path, file_type: str) -> list[ExtractedPage]:
    kind=file_type.lower().lstrip(".")
    if kind=="pdf": return extract_pdf(path)
    if kind=="docx": return extract_docx(path)
    if kind=="txt": return extract_txt(path)
    raise DocumentExtractionError("Only PDF, DOCX, and TXT files are supported")
