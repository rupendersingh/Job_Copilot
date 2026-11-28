"""Candidate-profile contracts and local YAML storage."""

from app.candidate_profile.models import CandidateProfile
from app.candidate_profile.service import ProfileService

__all__ = ["CandidateProfile", "ProfileService"]
