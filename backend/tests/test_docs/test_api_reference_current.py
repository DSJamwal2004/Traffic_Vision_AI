"""AUDIT-026: the generated endpoint reference must match the code."""
from scripts.generate_api_reference import OUTPUT, generate


def test_generated_api_reference_is_up_to_date() -> None:
    current = OUTPUT.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert current == generate(), "Run: python scripts/generate_api_reference.py"
