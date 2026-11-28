"""Deterministic, transient field mapping (Milestone 6). Proposes; never fills."""

from app.field_mapping.mapper import MappingInputError, map_fields
from app.field_mapping.models import FieldMappingResult, MappingReport
from app.field_mapping.service import (
    FieldMappingService,
    MappingProfileError,
    MappingProfileInvalidError,
    MappingProfileNotFoundError,
)

__all__ = [
    "FieldMappingResult",
    "FieldMappingService",
    "MappingInputError",
    "MappingProfileError",
    "MappingProfileInvalidError",
    "MappingProfileNotFoundError",
    "MappingReport",
    "map_fields",
]
