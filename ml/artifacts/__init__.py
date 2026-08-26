"""
ml/artifacts package.

Handles model serialization, metadata management, and model card export.
"""
from ml.artifacts.packager import (
    ModelCardMetadata,
    generate_unified_model_card_markdown,
    package_and_save_model,
)

__all__ = [
    "ModelCardMetadata",
    "generate_unified_model_card_markdown",
    "package_and_save_model",
]
