"""Load the validated candidate profile and run one transient mapping."""

from __future__ import annotations

from pathlib import Path

from app.candidate_profile.service import ProfileError, ProfileNotFoundError, ProfileService
from app.field_mapping.mapper import map_fields
from app.field_mapping.models import MappingReport
from app.form_discovery.models import DiscoveryReport


class MappingProfileError(Exception):
    """Base error: the candidate profile cannot be used for mapping."""


class MappingProfileNotFoundError(MappingProfileError):
    """No profile file exists at the configured path."""


class MappingProfileInvalidError(MappingProfileError):
    """The profile exists but is unreadable or fails validation."""


class FieldMappingService:
    """Map one discovery report against the local profile.

    Keeps no reference to any report or profile after ``map`` returns, never
    writes the profile, and never logs candidate values. Profile load errors are
    reported generically because pydantic error text can echo candidate values.
    """

    def __init__(self, profile_path: Path, profile_service: ProfileService | None = None) -> None:
        self._profile_path = profile_path
        self._profiles = profile_service or ProfileService()

    def map(self, report: DiscoveryReport) -> MappingReport:
        try:
            profile = self._profiles.load(self._profile_path)
        except ProfileNotFoundError:
            raise MappingProfileNotFoundError(
                f"Candidate profile not found at {self._profile_path}. Create it from candidate_data/profile.example.yaml."
            ) from None
        except ProfileError:
            raise MappingProfileInvalidError(
                "The candidate profile could not be read or is invalid. Details are withheld so candidate data "
                "is not exposed; run the profile validation locally to see them."
            ) from None
        return map_fields(report, profile)
