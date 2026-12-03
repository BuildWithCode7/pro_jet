import hashlib
import json


def calculate_content_hash(content: dict) -> str:
    """Calculate deterministic SHA-256 hash using canonical JSON."""
    canonical = json.dumps(
        content,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
