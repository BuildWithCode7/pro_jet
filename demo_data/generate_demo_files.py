import os
from pathlib import Path

DEMO_DIR = Path(__file__).parent
DEMO_DIR.mkdir(parents=True, exist_ok=True)

def generate_files():
    print(f"Generating Nexora Technologies sample demo files in {DEMO_DIR}...")

    # 1. Sample_RFP text
    rfp_text = """REQUEST FOR PROPOSAL (RFP)
CLIENT: Global Logistics Enterprise Systems Inc.
PROJECT: Enterprise Document Operations & Proposal Governance Platform
SUBMISSION DEADLINE: 2026-12-31
SUBMISSION CONTACT: procurement@globallogistics.example.com

1. BACKGROUND & PURPOSE
Global Logistics Enterprise Systems Inc. requires a modern, controlled document-production platform with an agentic workflow. The platform must transition our bid engineering team away from uncontrolled chat-based text generation to an audited, verifiable document operations platform.

2. MANDATORY REQUIREMENTS
The selected vendor's proposal must explicitly satisfy the following eight mandatory requirements:
REQ-01: Executive Summary & Architecture Overview. Clear articulation of system architecture and agentic governance model.
REQ-02: Multi-Tenant Data Isolation. Robust multi-tenant architecture with organization-level authorization and document access controls.
REQ-03: Guaranteed High Availability. Explicit contractual commitment for platform monthly availability of not less than 99.9%.
REQ-04: Security & Regulatory Compliance. Documented compliance with SOC 2 Type II, GDPR, and ISO 27001 standards.
REQ-05: Structure-Aware RFP Ingestion. Autonomous extraction of RFP requirements with protection against prompt injection in untrusted files.
REQ-06: Verifiable Claim Citations. All material factual claims in drafted proposals must link to verified internal company knowledge chunk UUIDs.
REQ-07: Cryptographic Approval Gate. Export must be strictly locked until an authorized human signs off on an immutable document version content hash.
REQ-08: Branded DOCX Deliverable. Automated generation of branded corporate proposals adhering to company layout and typography.

3. EVALUATION CRITERIA
Proposals will be evaluated according to:
- Technical Architecture & SLA Guarantees (40%)
- Information Security & Citation Provenance (35%)
- Cost Efficiency & Commercial Viability (25%)

4. REQUIRED DELIVERABLES
- Comprehensive Technical Proposal Document
- Information Security Audit Attestation
- Detailed 12-Week Implementation Plan

5. COMMERCIAL & BUDGET INQUIRY
Vendors must state their annual software subscription licensing structure and SLA support tiers.
"""

    rfp_file = DEMO_DIR / "Sample_RFP.txt"
    with open(rfp_file, "w", encoding="utf-8") as f:
        f.write(rfp_text)

    # 2. Company Profile
    profile_text = """NEXORA TECHNOLOGIES — COMPANY PROFILE
Founded in 2021, Nexora Technologies is the pioneer of Governed Document Operations platforms.
Headquartered in San Francisco, CA with engineering hubs in New York and London.

CORE CAPABILITIES:
- Enterprise Agent Orchestration with LangGraph.
- Provenance-First RAG with PostgreSQL and pgvector.
- Cryptographically Verified Approvals with SHA-256 Content Hash Binding.
- Deterministic Citation Auditing rejecting hallucinated source references.
"""
    with open(DEMO_DIR / "Company_Profile.txt", "w", encoding="utf-8") as f:
        f.write(profile_text)

    # 3. Product Capabilities
    product_text = """NEXORA PRODUCT CAPABILITIES & PLATFORM ARCHITECTURE
The Nexora Document Operations Agent is designed as a modular monolith:
1. Fast, typed backend powered by Python and FastAPI.
2. PostgreSQL source of truth storing organization metadata, immutable version snapshots, and append-only audit trails.
3. Hybrid semantic retrieval with pgvector vector cosine search combined with metadata access filtering.
4. Deterministic LangGraph state machine with interrupt-driven checkpoints for missing information and human approval.
5. Structural citation verification matching every claim ID to approved chunk UUIDs.
"""
    with open(DEMO_DIR / "Product_Capabilities.txt", "w", encoding="utf-8") as f:
        f.write(product_text)

    # 4. Case Study
    case_study_text = """CASE STUDY: GLOBAL FINANCIAL SERVICES FIRM
Client: Fortune 100 Financial Services Conglomerate
Challenge: Proposal team was hallucinating SLAs and citing outdated contract clauses.
Solution: Deployed Nexora Document Operations Agent with verified citation pipeline.
Results:
- Measured 99.95% production uptime over 18 months of operation.
- 100% elimination of unverified claim assertions.
- Completed comprehensive SOC 2 Type II audit with zero exceptions.
- Reduced RFP turnaround cycle time from 14 days to 48 hours.
"""
    with open(DEMO_DIR / "Case_Study_01.txt", "w", encoding="utf-8") as f:
        f.write(case_study_text)

    # 5. Pricing Policy
    pricing_text = """NEXORA TECHNOLOGIES — APPROVED COMMERCIAL PRICING POLICY
Effective Date: 2026-01-01
Approved by: Nexora Commercial Operations

LICENSING TIERS:
- Enterprise SaaS Tier: $120,000 / year (Includes unlimited proposals, 50 seats, pgvector knowledge vault).
- Dedicated Cluster Deployment: $240,000 / year (Isolated infrastructure, customer-managed keys).
- Implementation & Onboarding: $35,000 fixed fee for 12-week deployment.

SLA COMMITMENT:
All Enterprise SaaS agreements include a 99.9% monthly availability commitment with financial credits for downtime.
"""
    with open(DEMO_DIR / "Pricing_Policy.txt", "w", encoding="utf-8") as f:
        f.write(pricing_text)

    # Try creating PDF and DOCX binaries if libraries available
    try:
        import fitz
        for txt_file in [rfp_file, DEMO_DIR / "Product_Capabilities.txt", DEMO_DIR / "Case_Study_01.txt", DEMO_DIR / "Pricing_Policy.txt"]:
            pdf_path = txt_file.with_suffix(".pdf")
            doc = fitz.open()
            page = doc.new_page()
            with open(txt_file, "r", encoding="utf-8") as tf:
                content = tf.read()
            page.insert_text((50, 50), content, fontsize=10)
            doc.save(str(pdf_path))
            doc.close()
            print(f"Generated PDF: {pdf_path.name}")
    except Exception as e:
        print(f"PDF generation skipped (will generate when fitz installed): {e}")

    try:
        from docx import Document
        for txt_file in [DEMO_DIR / "Company_Profile.txt", DEMO_DIR / "Proposal_Template.txt"]:
            docx_path = txt_file.with_suffix(".docx")
            doc = Document()
            with open(txt_file, "r", encoding="utf-8") as tf:
                content = tf.read()
            for line in content.split("\n"):
                if line.strip():
                    doc.add_paragraph(line.strip())
            doc.save(str(docx_path))
            print(f"Generated DOCX: {docx_path.name}")
    except Exception as e:
        print(f"DOCX generation skipped: {e}")

    print("Demo files generation complete.")

if __name__ == "__main__":
    generate_files()
