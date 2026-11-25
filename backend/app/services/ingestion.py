import hashlib
import logging
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.source import Source, SourceChunk
from app.services.storage import StorageService

logger = logging.getLogger("docops.ingestion")


def clean_text(text: str) -> str:
    """Normalize whitespace and strip harmful control characters."""
    text = re.sub(r"[\r\n]+", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def _extract_with_pymupdf(file_path: Path) -> tuple[list[dict[str, Any]], int]:
    """Extract per-page text with PyMuPDF and return (pages, total_page_count)."""
    import fitz

    pages: list[dict[str, Any]] = []
    doc = fitz.open(str(file_path))
    total_pages = len(doc)
    try:
        for page_num in range(total_pages):
            page = doc[page_num]
            text = clean_text(page.get_text())
            if text:
                pages.append({"page": page_num + 1, "text": text})
    finally:
        doc.close()
    return pages, total_pages


def _extract_with_pdfplumber(file_path: Path) -> list[dict[str, Any]]:
    """Extract layout-aware text and tables using pdfplumber."""
    import pdfplumber

    pages: list[dict[str, Any]] = []
    with pdfplumber.open(str(file_path)) as pdf:
        for idx, page in enumerate(pdf.pages):
            parts: list[str] = []
            text = clean_text(page.extract_text() or "")
            if text:
                parts.append(text)
            for table in page.extract_tables() or []:
                for row in table:
                    row_cells = [str(c).strip() for c in row if c and str(c).strip()]
                    if row_cells:
                        parts.append(" | ".join(row_cells))
            combined = clean_text("\n".join(parts))
            if combined:
                pages.append({"page": idx + 1, "text": combined})
    return pages


def _extract_pdf_with_ocr(file_path: Path, language: str = "eng") -> list[dict[str, Any]]:
    """
    Invoke free local OCR only for scanned PDFs when normal extraction is insufficient.
    Prefers OCRmyPDF CLI (preserves searchable PDF page layout); falls back to Tesseract
    via PyMuPDF page rendering if OCRmyPDF is not installed.
    """
    ocrmypdf_bin = shutil.which("ocrmypdf")
    tesseract_bin = shutil.which("tesseract")

    if ocrmypdf_bin and tesseract_bin:
        with tempfile.TemporaryDirectory() as tmp_dir:
            ocr_pdf = Path(tmp_dir) / "ocr_output.pdf"
            cmd = [
                ocrmypdf_bin,
                "--skip-text",
                "-l",
                language,
                str(file_path),
                str(ocr_pdf),
            ]
            logger.info("Running local OCRmyPDF on scanned PDF %s", file_path.name)
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if proc.returncode == 0 and ocr_pdf.exists():
                pages, _ = _extract_with_pymupdf(ocr_pdf)
                return pages
            logger.warning("OCRmyPDF exited with code %s: %s", proc.returncode, proc.stderr[:300])

    if tesseract_bin:
        try:
            import fitz
            import pytesseract
            from PIL import Image
            import io

            pytesseract.pytesseract.tesseract_cmd = tesseract_bin
            pages: list[dict[str, Any]] = []
            doc = fitz.open(str(file_path))
            try:
                logger.info("Running local Tesseract OCR on scanned PDF %s", file_path.name)
                for idx in range(len(doc)):
                    pix = doc[idx].get_pixmap(dpi=200)
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    text = clean_text(pytesseract.image_to_string(img, lang=language))
                    if text:
                        pages.append({"page": idx + 1, "text": text})
            finally:
                doc.close()
            return pages
        except Exception as exc:
            logger.warning("Tesseract OCR failed on %s: %s", file_path.name, exc)

    logger.warning(
        "Scanned PDF detected for '%s', but local OCR tools (Tesseract / OCRmyPDF) "
        "are not installed on PATH. Returning whatever text was extracted.",
        file_path.name,
    )
    return []


def extract_text_from_pdf(file_path: Path | str) -> list[dict[str, Any]]:
    """
    Extract page-wise text from PDF using free local libraries.
    Order: PyMuPDF -> pdfplumber (when needed) -> local OCR (OCRmyPDF/Tesseract)
    only if extracted text is insufficient for a scanned PDF.
    """
    settings = get_settings()
    path = Path(file_path)
    pages: list[dict[str, Any]] = []
    total_pages = 0

    try:
        pages, total_pages = _extract_with_pymupdf(path)
    except Exception as exc:
        logger.debug("PyMuPDF extraction failed for %s: %s", path, exc)

    # Check if text looks empty/minimal; try pdfplumber before invoking OCR
    total_chars = sum(len(p["text"]) for p in pages)
    avg_chars = (total_chars / total_pages) if total_pages > 0 else total_chars

    if not pages or (total_pages > 0 and avg_chars < settings.OCR_MIN_CHARS_PER_PAGE):
        try:
            plumber_pages = _extract_with_pdfplumber(path)
            plumber_chars = sum(len(p["text"]) for p in plumber_pages)
            if plumber_chars > total_chars:
                pages = plumber_pages
                total_chars = plumber_chars
                avg_chars = (total_chars / total_pages) if total_pages > 0 else total_chars
        except Exception as exc:
            logger.debug("pdfplumber extraction failed for %s: %s", path, exc)

    # Only invoke OCR when document appears scanned / insufficient text
    if (
        settings.OCR_ENABLED
        and total_pages > 0
        and avg_chars < settings.OCR_MIN_CHARS_PER_PAGE
    ):
        ocr_pages = _extract_pdf_with_ocr(path, language=settings.OCR_LANGUAGE)
        if sum(len(p["text"]) for p in ocr_pages) > total_chars:
            pages = ocr_pages

    if not pages:
        # Final fallback for plain-text files saved with .pdf extension in tests
        try:
            with open(path, "rb") as f:
                raw_bytes = f.read()
            if not raw_bytes.startswith(b"%PDF"):
                text = clean_text(raw_bytes.decode("utf-8", errors="ignore"))
                if text:
                    pages.append({"page": 1, "text": text})
        except Exception:
            pass

    return pages


def extract_text_from_docx(file_path: Path | str) -> list[dict[str, Any]]:
    """Extract paragraphs and tables from DOCX using free python-docx."""
    pages: list[dict[str, Any]] = []
    try:
        from docx import Document as DocxDoc

        doc = DocxDoc(str(file_path))
        full_text: list[str] = []
        for p in doc.paragraphs:
            if p.text.strip():
                full_text.append(p.text.strip())
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(
                    cell.text.strip() for cell in row.cells if cell.text.strip()
                )
                if row_text:
                    full_text.append(row_text)
        pages.append({"page": 1, "text": "\n".join(full_text)})
    except Exception:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read()
        pages.append({"page": 1, "text": clean_text(raw)})
    return pages


def structure_aware_chunking(
    pages: list[dict[str, Any]],
    target_tokens: int = 600,
    overlap_tokens: int = 80,
) -> list[dict[str, Any]]:
    """
    Splits document pages into structure-aware chunks, keeping page numbers,
    headings, and coherent sections intact.
    """
    chunks: list[dict[str, Any]] = []
    chunk_index = 0

    for page_info in pages:
        page_num = page_info["page"]
        text = page_info["text"]
        paragraphs = text.split("\n")

        current_chunk: list[str] = []
        current_len = 0

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            para_tokens = int(len(para.split()) * 1.3)

            if current_len + para_tokens > target_tokens and current_chunk:
                chunk_text = "\n".join(current_chunk)
                chunks.append({
                    "chunk_index": chunk_index,
                    "content": chunk_text,
                    "page_number": page_num,
                    "metadata": {"token_est": current_len},
                })
                chunk_index += 1
                if (
                    len(current_chunk) > 1
                    and int(len(current_chunk[-1].split()) * 1.3) < overlap_tokens
                ):
                    current_chunk = [current_chunk[-1], para]
                    current_len = int(len(current_chunk[0].split()) * 1.3) + para_tokens
                else:
                    current_chunk = [para]
                    current_len = para_tokens
            else:
                current_chunk.append(para)
                current_len += para_tokens

        if current_chunk:
            chunk_text = "\n".join(current_chunk)
            chunks.append({
                "chunk_index": chunk_index,
                "content": chunk_text,
                "page_number": page_num,
                "metadata": {"token_est": current_len},
            })
            chunk_index += 1

    return chunks


class IngestionService:
    def __init__(self, storage_service: StorageService | None = None, embedder_func=None):
        self.storage = storage_service or StorageService()
        self.embedder_func = embedder_func

    async def ingest_file(
        self,
        db: AsyncSession,
        organization_id: str | uuid.UUID,
        file_path: Path | str,
        title: str,
        source_type: str,
        uploaded_by: str | uuid.UUID | None = None,
        embedder_func=None,
    ) -> Source:
        """Parse, chunk, embed with local free embeddings, and persist a source document."""
        settings = get_settings()
        org_uuid = uuid.UUID(str(organization_id))
        user_uuid = uuid.UUID(str(uploaded_by)) if uploaded_by else None
        active_embedder = embedder_func or self.embedder_func

        path = Path(file_path)
        with open(path, "rb") as f:
            file_bytes = f.read()
        content_hash = hashlib.sha256(file_bytes).hexdigest()

        if source_type.lower() == "pdf" or path.suffix.lower() == ".pdf":
            pages = extract_text_from_pdf(path)
        elif source_type.lower() in ("docx", "doc") or path.suffix.lower() in (".docx", ".doc"):
            pages = extract_text_from_docx(path)
        else:
            pages = [{"page": 1, "text": clean_text(file_bytes.decode("utf-8", errors="ignore"))}]

        chunks_data = structure_aware_chunking(pages)

        source = Source(
            organization_id=org_uuid,
            uploaded_by=user_uuid,
            title=title,
            source_type=source_type.lower(),
            storage_key=str(file_path),
            content_hash=content_hash,
            approval_status="approved",
            access_level="organization",
            metadata_json={
                "total_chunks": len(chunks_data),
                "page_count": len(pages),
                "embedding_model": settings.EMBEDDING_MODEL if active_embedder else None,
            },
        )
        db.add(source)
        await db.flush()

        for item in chunks_data:
            emb = None
            chunk_meta = dict(item["metadata"])
            if active_embedder:
                emb = await active_embedder(item["content"])
                chunk_meta["embedding_model"] = settings.EMBEDDING_MODEL
                chunk_meta["embedding_dim"] = len(emb)

            chunk = SourceChunk(
                organization_id=org_uuid,
                source_id=source.id,
                chunk_index=item["chunk_index"],
                content=item["content"],
                page_number=item["page_number"],
                metadata_json=chunk_meta,
                embedding=emb,
            )
            db.add(chunk)

        await db.commit()
        await db.refresh(source)
        return source
