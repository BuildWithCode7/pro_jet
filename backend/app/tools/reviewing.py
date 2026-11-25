from typing import Any
from app.agents.schemas import ReviewResult
from app.llm.base import LLMService

async def review_document(
    draft: dict[str, Any],
    requirements: dict[str, Any],
    llm: LLMService,
) -> ReviewResult:
    """
    Evaluates draft proposal against extracted requirements.
    Detects missing sections, factual inconsistencies, and unsupported claims.
    """
    prompt = f"""Review this business proposal against client requirements.

ORIGINAL REQUIREMENTS:
{requirements}

PROPOSAL DRAFT:
{draft}

Check:
- Mandatory requirement coverage
- Missing sections
- Contradictions
- Unsupported factual claims
- Inconsistent dates, prices, and names
- Professional tone & compliance requirements

Do not assume that an unverified citation proves a claim.
Return structured ReviewResult findings.
"""
    return await llm.generate_structured(prompt, ReviewResult)
