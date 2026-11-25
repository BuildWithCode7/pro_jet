from typing import Any, TypedDict

class DocumentState(TypedDict, total=False):
    # Identity
    organization_id: str
    user_id: str
    document_id: str
    thread_id: str
    title: str

    # Inputs
    request: str
    document_type: str
    input_mode: str  # 'rfp' or 'scratch'
    source_text: str
    template_id: str | None
    template: dict[str, Any] | None

    # Extraction and planning
    requirements: dict[str, Any]
    outline: list[dict[str, Any]]
    missing_information: list[str]
    user_inputs: dict[str, Any]

    # Retrieval
    retrieved_chunks: list[dict[str, Any]]

    # Drafting
    sections: list[dict[str, Any]]
    draft: dict[str, Any]
    citations: list[dict[str, Any]]

    # Review
    review_report: dict[str, Any]
    review_attempts: int

    # Human checkpoints
    version_id: str
    version_hash: str
    approval: dict[str, Any]
    approved_version_hash: str

    # Output
    exported_file: str
    workflow_status: str
    errors: list[str]
