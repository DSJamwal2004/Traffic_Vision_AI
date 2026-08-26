"""
ml/data/adapters package.

Provides unified dataset adapters for international benchmarks and Indian traffic datasets.
"""
from ml.data.adapters.base_adapter import (
    BaseTrafficAdapter,
    CanonicalTrafficRecord,
)
from ml.data.adapters.pems_adapter import PemsAdapter
from ml.data.adapters.pune_adapter import PuneAdapter

__all__ = [
    "BaseTrafficAdapter",
    "CanonicalTrafficRecord",
    "PemsAdapter",
    "PuneAdapter",
]
