"""Versioned, source-grounded dataset records. No media processing on import."""

from .contracts import (ArtifactRef, SourceRecord, ShortRecord, TrainingExample,
                        Preference, HumanEditLog, PerformanceRecord, RepairChange, RepairRequest)

__all__ = ["ArtifactRef", "SourceRecord", "ShortRecord", "TrainingExample",
           "Preference", "HumanEditLog", "PerformanceRecord", "RepairChange", "RepairRequest", "DatasetRegistry"]


def __getattr__(name: str):
    if name == "DatasetRegistry":
        # The metadata contracts are used without opening the POSIX registry.
        from .registry import DatasetRegistry

        return DatasetRegistry
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
