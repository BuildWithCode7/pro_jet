import pytest
from pathlib import Path
from docx import Document
from app.tools.exporting import export_docx

def test_branded_docx_export(tmp_path):
    output_file = tmp_path / "test_proposal.docx"
    
    title = "Acme Corp — Enterprise Operations Platform Proposal"
    sections = [
        {
            "title": "Executive Summary",
            "content": "Nexora Technologies is pleased to present this enterprise document operations proposal.\nOur platform enforces end-to-end provenance and verifiable human approvals."
        },
        {
            "title": "Security & Architecture",
            "content": "Our modular monolith architecture isolates multi-tenant data with PostgreSQL Row-Level Security.\nAll claims are linked to immutable database chunk IDs."
        }
    ]
    citations = [
        {
            "claim_id": "claim_001",
            "text": "Our platform guarantees 99.9% availability.",
            "status": "verified",
            "evidence_chunk_ids": ["c123-abc"]
        }
    ]
    metadata = {
        "client_name": "Acme Corp",
        "date": "2026-12-31"
    }

    path = export_docx(
        title=title,
        sections=sections,
        output_path=str(output_file),
        metadata=metadata,
        citations=citations
    )

    assert Path(path).exists()
    assert Path(path).stat().st_size > 0

    # Read back generated DOCX to verify structure
    doc = Document(path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    assert any("Acme Corp" in p for p in paragraphs)
    assert any("Executive Summary" in p for p in paragraphs)
    assert any("Security & Architecture" in p for p in paragraphs)
    assert len(doc.tables) >= 2  # Metadata table + Citation Appendix table
