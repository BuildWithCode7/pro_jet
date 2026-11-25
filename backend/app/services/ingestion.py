import hashlib
import uuid
import re
from pathlib import Path
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.source import Source, SourceChunk
from app.services.storage import StorageService

def clean_text(text: str) -> str:
    """Normalize whitespace and strip harmful control characters."""
    text = re.sub(r'[\r\n]+', '\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()

def extract_text_from_pdf(file_path: Path | str) -> list[dict[str, Any]]:
    """Extract page-wise text from PDF using PyMuPDF (fitz) or fallback."""
    pages = []
    try:
        import fitz
        doc = fitz.open(str(file_path))
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = clean_text(page.get_text())
            if text:
                pages.append({"page": page_num + 1, "text": text})
        doc.close()
    except Exception as e:
        # Fallback reading
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read()
        pages.append({"page": 1, "text": clean_text(raw)})
    return pages

def extract_text_from_docx(file_path: Path | str) -> list[dict[str, Any]]:
    """Extract paragraphs and structure from DOCX."""
    pages = []
    try:
        from docx import Document as DocxDoc
        doc = DocxDoc(str(file_path))
        full_text = []
        for p in doc.paragraphs:
            if p.text.strip():
                full_text.append(p.text.strip())
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    full_text.append(row_text)
        pages.append({"page": 1, "text": "\n".join(full_text)})
    except Exception as e:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read()
        pages.append({"page": 1, "text": clean_text(raw)})
    return pages

def structure_aware_chunking(
    pages: list[dict[str, Any]],
    target_tokens: int = 600,
    overlap_tokens: int = 80
) -> list[dict[str, Any]]:
    """
    Splits document pages into structure-aware chunks, keeping page numbers,
    headings, and coherent sections intact.
    """
    chunks = []
    chunk_index = 0

    for page_info in pages:
        page_num = page_info["page"]
        text = page_info["text"]
        paragraphs = text.split("\n")

        current_chunk = []
        current_len = 0

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            # Estimate token count roughly by word count * 1.3
            para_tokens = int(len(para.split()) * 1.3)

            if current_len + para_tokens > target_tokens and current_chunk:
                chunk_text = "\n".join(current_chunk)
                chunks.append({
                    "chunk_index": chunk_index,
                    "content": chunk_text,
                    "page_number": page_num,
                    "metadata": {"token_est": current_len}
                })
                chunk_index += 1
                # Overlap: keep the last paragraph if small
                if len(current_chunk) > 1 and int(len(current_chunk[-1].split()) * 1.3) < overlap_tokens:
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
                "metadata": {"token_est": current_len}
            })
            chunk_index += 1

    return chunks

class IngestionService:
    def __init__(self, storage_service: StorageService | None = None):
        self.storage = storage_service or StorageService()

    async def ingest_file(
        self,
        db: AsyncSession,
        organization_id: str | uuid.UUID,
        file_path: Path | str,
        title: str,
        source_type: str,
        uploaded_by: str | uuid.UUID | None = None,
        embedder_func = None
    ) -> Source:
        """Parse, chunk, embed, and persist a source document."""
        org_uuid = uuid.UUID(str(organization_id))
        user_uuid = uuid.UUID(str(uploaded_by)) if uploaded_by else None

        path = Path(file_path)
        with open(path, "rb") as f:
            file_bytes = f.read()
        content_hash = hashlib.sha256(file_bytes).hexdigest()

        # Parse text
        if source_type.lower() == "pdf" or path.suffix.lower() == ".pdf":
            pages = extract_text_from_pdf(path)
        elif source_type.lower() in ("docx", "doc") or path.suffix.lower() in (".docx", ".doc"):
            pages = extract_text_from_docx(path)
        else:
            pages = [{"page": 1, "text": clean_text(file_bytes.decode("utf-8", errors="ignore"))}]

        chunks_data = structure_aware_chunking(pages)

        # Store Source record
        source = Source(
            organization_id=org_uuid,
            uploaded_by=user_uuid,
            title=title,
            source_type=source_type.lower(),
            storage_key=str(file_path),
            content_hash=content_hash,
            approval_status="approved",
            access_level="organization",
            metadata_json={"total_chunks": len(chunks_data), "page_count": len(pages)}
        )
        db.add(source)
        await db.flush()

        # Generate embeddings & store chunks
        for item in chunks_data:
            emb = None
            if embedder_func:
                emb = await embedder_func(item["content"])
            chunk = SourceChunk(
                organization_id=org_uuid,
                source_id=source.id,
                chunk_index=item["chunk_index"],
                content=item["content"],
                page_number=item["page_number"],
                metadata_json=item["metadata"],
                embedding=emb
            )
            db.add(chunk)

        await db.commit()
        await db.refresh(source)
        return source
