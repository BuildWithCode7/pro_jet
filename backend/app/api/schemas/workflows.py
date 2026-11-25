from typing import Any
from pydantic import BaseModel, Field

class GenerateRequest(BaseModel):
    request: str = "Generate formal RFP proposal"
    template_id: str | None = None
    input_mode: str = "rfp"  # "rfp" or "scratch"
    user_inputs: dict[str, Any] = Field(default_factory=dict)

class ResumeRequest(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)

class WorkflowStateOut(BaseModel):
    status: str
    thread_id: str
    interrupts: list[dict[str, Any]] = Field(default_factory=list)
    result: dict[str, Any] | None = None
