"""Safe resolution of the one approved resume file.

The only input is the approved artifact entry (``resume_references[<i>]``). The
path comes from the verified candidate profile, must be relative, and must
resolve inside ``<base>/candidate_data/resumes``. The full path is never
reported or logged; only the filename is shown.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

from app.candidate_profile.models import CandidateProfile
from app.form_discovery.models import DiscoveredField
from app.mapping_review import digest
from app.mapping_review.models import ApprovedFieldEntry

MAX_RESUME_BYTES = 10 * 1024 * 1024
DEFAULT_EXTENSIONS = frozenset({".pdf", ".doc", ".docx", ".rtf", ".txt"})
_MIME_EXTENSIONS = {
    "application/pdf": {".pdf"},
    "application/msword": {".doc"},
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": {".docx"},
    "application/rtf": {".rtf"},
    "text/rtf": {".rtf"},
    "text/plain": {".txt"},
}
_SOURCE = re.compile(r"^resume_references\[(\d+)\]$")


@dataclass(frozen=True)
class ResumeFile:
    filename: str
    path: Path  # internal use only; never shown, logged or serialized
    size: int
    sha256: str


class ResumeProblem(Exception):
    """The resume cannot be uploaded. ``code`` is a stable reason; the path is never included."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def accepted_extensions(accept: str | None) -> frozenset[str]:
    """Extensions allowed by the input's ``accept`` attribute, never wider than the default document set."""
    if not accept or not accept.strip():
        return DEFAULT_EXTENSIONS
    allowed: set[str] = set()
    for token in (part.strip().lower() for part in accept.split(",")):
        if token.startswith("."):
            allowed.add(token)
        else:
            allowed |= _MIME_EXTENSIONS.get(token, set())
    return frozenset(allowed & DEFAULT_EXTENSIONS)


def resolve_resume(
    *,
    entry: ApprovedFieldEntry,
    field: DiscoveredField,
    profile_loader: Callable[[], CandidateProfile],
    expected_profile_fingerprint: str,
    base_dir: Path,
) -> ResumeFile:
    """Return the approved resume file or raise ``ResumeProblem``."""
    match = _SOURCE.match(entry.candidate_source_path or "")
    if match is None:
        raise ResumeProblem("resume_reference_invalid")
    try:
        profile = profile_loader()
    except Exception:
        raise ResumeProblem("resume_profile_unavailable") from None
    if digest.profile_fingerprint(profile) != expected_profile_fingerprint:
        raise ResumeProblem("resume_reference_invalidated")
    index = int(match.group(1))
    if index >= len(profile.resume_references):
        raise ResumeProblem("resume_reference_invalidated")
    reference = profile.resume_references[index]
    if reference.label.strip() != entry.approved_value.strip():
        raise ResumeProblem("resume_reference_invalidated")

    raw = reference.path.strip()
    if (not raw or "\x00" in raw or PureWindowsPath(raw).is_absolute() or PurePosixPath(raw).is_absolute()
            or PureWindowsPath(raw).drive or ".." in PureWindowsPath(raw).parts or ".." in PurePosixPath(raw).parts):
        raise ResumeProblem("resume_path_rejected")

    root = (base_dir / "candidate_data" / "resumes").resolve()
    try:
        resolved = (base_dir / raw).resolve(strict=True)
    except (OSError, RuntimeError):
        raise ResumeProblem("resume_file_missing") from None
    if not resolved.is_relative_to(root):
        raise ResumeProblem("resume_path_rejected")
    if not resolved.is_file():
        raise ResumeProblem("resume_file_missing")
    if resolved.suffix.lower() not in accepted_extensions(field.accept):
        raise ResumeProblem("resume_extension_not_accepted")
    try:
        data = resolved.read_bytes()
    except OSError:
        raise ResumeProblem("resume_file_unreadable") from None
    if len(data) > MAX_RESUME_BYTES:
        raise ResumeProblem("resume_file_too_large")
    return ResumeFile(filename=resolved.name, path=resolved, size=len(data), sha256=hashlib.sha256(data).hexdigest())


def still_unchanged(resume: ResumeFile) -> bool:
    """True if the file at the resolved path still has the bytes that were previewed."""
    try:
        data = resume.path.read_bytes()
    except OSError:
        return False
    return len(data) == resume.size and hashlib.sha256(data).hexdigest() == resume.sha256
