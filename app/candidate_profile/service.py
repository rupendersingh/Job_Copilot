"""Safe load, update, and save operations for local candidate-profile YAML."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

import yaml
from pydantic import ValidationError

from app.candidate_profile.models import CandidateProfile


class ProfileError(Exception):
    """Base error for an explicitly unusable candidate profile."""


class ProfileNotFoundError(ProfileError):
    """Raised when no profile exists at the requested local path."""


class ProfileLoadError(ProfileError):
    """Raised for malformed YAML or a non-mapping YAML document."""


class ProfileValidationError(ProfileError):
    """Raised when YAML fails the typed candidate-profile contract."""


class ProfileSaveError(ProfileError):
    """Raised when a validated profile cannot be written safely."""


class ProfileService:
    """Own local YAML profile lifecycle without inventing or discarding facts."""

    def load(self, path: Path) -> CandidateProfile:
        if not path.is_file():
            raise ProfileNotFoundError(f"Candidate profile not found: {path}")
        try:
            with path.open("r", encoding="utf-8") as source:
                document = yaml.safe_load(source)
        except yaml.YAMLError as error:
            raise ProfileLoadError(f"Candidate profile YAML is malformed: {error}") from error
        except OSError as error:
            raise ProfileLoadError(f"Candidate profile could not be read: {error}") from error

        if not isinstance(document, dict):
            raise ProfileLoadError("Candidate profile YAML must contain one mapping document.")
        try:
            return CandidateProfile.model_validate(document)
        except ValidationError as error:
            raise ProfileValidationError(f"Candidate profile is invalid: {error}") from error

    def save(self, path: Path, profile: CandidateProfile) -> None:
        """Atomically save a fully validated profile; never write partial YAML."""
        try:
            validated = CandidateProfile.model_validate(profile)
            serialized = yaml.safe_dump(
                validated.model_dump(mode="json"),
                allow_unicode=True,
                sort_keys=False,
            )
            path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
                temporary.write(serialized)
                temporary_path = Path(temporary.name)
            os.replace(temporary_path, path)
        except (OSError, yaml.YAMLError, ValidationError) as error:
            if "temporary_path" in locals() and temporary_path.exists():
                temporary_path.unlink()
            raise ProfileSaveError(f"Candidate profile could not be saved: {error}") from error

    def update(self, path: Path, changes: Mapping[str, Any]) -> CandidateProfile:
        """Merge explicit edits into a valid profile, preserving untouched facts."""
        existing = self.load(path)
        merged = self._merge(existing.model_dump(mode="json"), changes)
        try:
            updated = CandidateProfile.model_validate(merged)
        except ValidationError as error:
            raise ProfileValidationError(f"Candidate profile update is invalid: {error}") from error
        self.save(path, updated)
        return updated

    @classmethod
    def _merge(cls, existing: dict[str, Any], changes: Mapping[str, Any]) -> dict[str, Any]:
        result = existing.copy()
        for key, value in changes.items():
            current = result.get(key)
            if isinstance(current, dict) and isinstance(value, Mapping):
                result[key] = cls._merge(current, value)
            else:
                result[key] = value
        return result
