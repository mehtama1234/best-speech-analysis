#!/usr/bin/env python3
"""PII-safe, fail-closed pilot submission validator (pure Python 3.12 stdlib).

Validates pilot submission JSON/JSONL files across all 6 Repo 1 & Repo 2 formats:
1. `paired_blinded_listener_bundle` (canonical Repo 2 paired cohort bundle)
2. `blinded_listener_outcome` (+ optional `horizon3_pilot_cohort_packet` blinding key)
3. `learner_pilot_record` (Repo 1 learner pilot export)
4. `independent_review_record` (Repo 1 independent expert review export)
5. `communication_job_listener_outcome_observation` (Repo 2 listener protocol export)
6. `communication_job_learner_observation` (Repo 2 learner protocol export)
(plus JSON arrays of supported observations)

Enforces:
- Fail-closed recursive PII leak detection across all keys and string values,
  reporting exact JSON paths with REDACTED snippets so reports never re-leak PII.
- Fail-closed blinding & pair completeness integrity (reusing helpers from
  `scripts/aggregate_pilot_cohort.py`).
- Schema validation against the 18 canonical communication jobs from
  `research/shared-lesson-cards.json`.
- Strict epistemic guardrails: all 18 jobs remain `provisional`, `promoted_jobs == 0`,
  `total_jobs == 18`, `promotion_eligible == False`.
- Read-only by default (writes files ONLY when `--json-out` or `--md-out` is passed).

Exit codes:
  0: Clean validation pass (0 PII, 0 blinding, 0 schema violations)
  1: Validation failure (any PII, blinding, pair, consent, synthetic, or schema violation)
  2: CLI argument error, missing input file, empty input directory, or parse error
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.aggregate_pilot_cohort import (  # noqa: E402
    BLINDED_CONDITION_MARKERS,
    CLARITY_ALIGNMENT_SCORES,
    STIMULUS_LEAKAGE_RE,
    _extract_assignments,
    _iter_input_files,
    _load_json_or_jsonl,
    _load_protocol_stimulus_map,
    _parse_blinding_key_entries,
    normalize_condition,
)
from scripts.run_pilot_cycle import (  # noqa: E402
    DEFAULT_SHARED_CARDS_PATH,
    load_canonical_jobs,
)

SCHEMA_VERSION = "1.0"
RECORD_TYPE = "pilot_submission_validation_report"
TOTAL_CANONICAL_JOBS = 18
PROMOTED_JOBS = 0
EPISTEMIC_STATUS = "provisional"
PROMOTION_ELIGIBLE = False

CLAIM_BOUNDARY = (
    "This validator verifies PII safety, blinding/pair integrity, and schema compliance "
    "for local pilot submissions only. Passing validation never promotes any communication "
    "job; all 18 canonical communication jobs remain strictly provisional (0/18 promoted, "
    "promotion_eligible=False)."
)

SUPPORTED_RECORD_TYPES = frozenset(
    {
        "paired_blinded_listener_bundle",
        "blinded_listener_outcome",
        "learner_pilot_record",
        "independent_review_record",
        "communication_job_listener_outcome_observation",
        "communication_job_learner_observation",
    }
)
SUPPORTED_PACKET_TYPES = frozenset({"horizon3_pilot_cohort_packet"})

# --- PII Detection Patterns & Constants ---

FORBIDDEN_PII_KEYS = frozenset(
    {
        "email",
        "e_mail",
        "email_address",
        "user_email",
        "contact_email",
        "phone",
        "phone_number",
        "mobile",
        "mobile_number",
        "tel",
        "telephone",
        "cell",
        "cell_phone",
        "ssn",
        "social_security",
        "social_security_number",
        "tax_id",
        "tin",
        "ein",
        "full_name",
        "first_name",
        "last_name",
        "middle_name",
        "real_name",
        "legal_name",
        "given_name",
        "family_name",
        "surname",
        "participant_name",
        "listener_name",
        "reviewer_name",
        "speaker_name",
        "facilitator_name",
        "user_name",
        "username",
        "address",
        "street_address",
        "home_address",
        "mailing_address",
        "postal_address",
        "zip_code",
        "zipcode",
        "ip",
        "ip_address",
        "client_ip",
        "remote_ip",
        "source_ip",
        "user_agent",
        "dob",
        "date_of_birth",
        "birth_date",
        "birthday",
        "linkedin",
        "linkedin_url",
        "twitter",
        "twitter_handle",
        "x_handle",
        "instagram",
        "instagram_handle",
        "github_handle",
        "github_username",
        "social_handle",
        "handle",
        "passport",
        "passport_number",
        "drivers_license",
        "driver_license",
    }
)

PSEUDONYMOUS_ID_KEYS = frozenset(
    {
        "listener_id",
        "learner_id",
        "speaker_id",
        "subject_id",
        "rater_id",
        "participant_code",
        "participant_id",
        "reviewer_id",
        "facilitator_code",
        "scorer_id_or_blind_code",
    }
)

ALLOWED_DIGITLESS_PLACEHOLDER_IDS = frozenset(
    {
        "synthetic",
        "synthetic-local-user",
        "anonymous",
    }
)

PSEUDONYMOUS_TOKEN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,47}$")
HONORIFIC_ID_PREFIX_RE = re.compile(r"(?i)^(?:mr|mrs|ms|miss|dr|prof)(?:[._\-\s]|$)")

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
URL_RE = re.compile(r"(?i)\b(?:https?://|www\.|mailto:)\S+")
SOCIAL_HANDLE_RE = re.compile(
    r"(?:^|[\s(\[,;_:/'\"-])@([A-Za-z0-9_]{2,30})\b(?![A-Za-z0-9.-]*\.[A-Za-z]{2,})"
)
SSN_HYPHEN_RE = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")
SSN_LABELED_RE = re.compile(
    r"(?i)\b(?:ssn|social\s+security(?:\s+number)?|tax\s+id)\s*[:#=-]?\s*\d{9}\b"
)
IPV4_RE = re.compile(
    r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)(?!\d|\.\d)"
)

# Guard masks for phone detection so ISO-8601 dates/timestamps and UUIDs never false-positive
ISO_TIMESTAMP_RE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?\b"
)
UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
US_PHONE_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:\+?1[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]\d{3}[\s.-]\d{4}(?![A-Za-z0-9])"
)
INTL_PHONE_RE = re.compile(
    r"(?<![A-Za-z0-9])\+[1-9]\d{0,2}[\s.-]?(?:\(\d{1,4}\)[\s.-]?)?(?:\d[\s.-]?){7,13}\d(?![A-Za-z0-9])"
)

# Free-text self-identification patterns
SELF_ID_MY_NAME_RE = re.compile(
    r"(?i)\bmy\s+name\s+is\s+[A-Za-z][A-Za-z'-]{1,24}(?:\s+[A-Za-z][A-Za-z'-]{1,24})?\b"
)
SELF_ID_IAM_NAME_RE = re.compile(
    r"(?i:\b(?:i\s+am|i'm)\s+)(?:(?i:(?:mr|mrs|ms|miss|dr|prof)\.?)\s+)?[A-Z][a-z]{1,24}\s+[A-Z][a-z]{1,24}\b"
)
SELF_ID_CONTACT_RE = re.compile(
    r"(?i)\b(?:contact\s+me\s+at|call\s+me\s+at|reach\s+me\s+at|text\s+me\s+at|email\s+me\s+at)\s+\S+"
)
HONORIFIC_NAME_RE = re.compile(
    r"\b(?:Mr|Mrs|Ms|Dr|Prof)\.\s+[A-Z][a-z]{1,24}(?:\s+[A-Z][a-z]{1,24})?\b"
)


REAL_NAME_SPACE_RE = re.compile(r"\b[A-Z][a-z]{1,24}\s+[A-Z][a-z]{1,24}\b")


def _redact_snippet(category: str, raw_value: str) -> str:
    """Return a strictly redacted placeholder containing zero raw PII characters."""
    return f"[REDACTED:{category} len={len(raw_value)}]"


def _has_intl_phone(masked_text: str) -> bool:
    for match in INTL_PHONE_RE.finditer(masked_text):
        digits_only = re.sub(r"\D", "", match.group(0))
        if 8 <= len(digits_only) <= 15:
            return True
    return False


def _safe_label(raw_value: Any, *, is_id: bool = False) -> str:
    """Redact any accidental PII before echoing an identifier in non-PII violation details."""
    if raw_value is None:
        return "None"
    text = str(raw_value)
    masked = UUID_RE.sub(" ", ISO_TIMESTAMP_RE.sub(" ", text))
    if (
        EMAIL_RE.search(text)
        or URL_RE.search(text)
        or SOCIAL_HANDLE_RE.search(text)
        or SSN_HYPHEN_RE.search(text)
        or SSN_LABELED_RE.search(text)
        or IPV4_RE.search(text)
        or US_PHONE_RE.search(masked)
        or _has_intl_phone(masked)
        or SELF_ID_MY_NAME_RE.search(text)
        or SELF_ID_IAM_NAME_RE.search(text)
        or SELF_ID_CONTACT_RE.search(text)
        or HONORIFIC_NAME_RE.search(text)
        or REAL_NAME_SPACE_RE.search(text)
    ):
        return _redact_snippet("pii_in_field", text)
    if is_id:
        stripped = text.strip()
        if not stripped or any(ch.isspace() for ch in stripped):
            return _redact_snippet("pii_in_field", text)
        if ":" in stripped:
            parts = stripped.split(":")
            listener_part = parts[-1]
            prefix_parts = parts[:-1]
            if not _is_valid_pseudonymous_id(listener_part):
                return _redact_snippet("pii_in_field", text)
            for part in prefix_parts:
                if (
                    not part
                    or not PSEUDONYMOUS_TOKEN_RE.match(part)
                    or HONORIFIC_ID_PREFIX_RE.search(part)
                ):
                    return _redact_snippet("pii_in_field", text)
        elif not _is_valid_pseudonymous_id(stripped):
            return _redact_snippet("pii_in_field", text)
    return text


def _sanitize_text_for_pii(text: str) -> str:
    """Redact any PII pattern matches inside free-form detail or report strings."""
    if not text:
        return text
    out = text
    for pattern, category in (
        (EMAIL_RE, "email"),
        (URL_RE, "url"),
        (SSN_HYPHEN_RE, "ssn"),
        (SSN_LABELED_RE, "ssn"),
        (IPV4_RE, "ipv4"),
        (SELF_ID_MY_NAME_RE, "self_identification"),
        (SELF_ID_IAM_NAME_RE, "self_identification"),
        (SELF_ID_CONTACT_RE, "self_identification"),
        (HONORIFIC_NAME_RE, "self_identification"),
    ):
        out = pattern.sub(lambda m, cat=category: _redact_snippet(cat, m.group(0)), out)
    out = SOCIAL_HANDLE_RE.sub(
        lambda m: (m.group(0)[0] if not m.group(0).startswith("@") else "")
        + _redact_snippet("social_handle", "@" + m.group(1)),
        out,
    )
    # Guard ISO timestamps and UUIDs before redacting phone patterns
    placeholders: dict[str, str] = {}

    def _stash(match: re.Match[str]) -> str:
        key = f"\x00SAFE{len(placeholders)}\x00"
        placeholders[key] = match.group(0)
        return key

    guarded = UUID_RE.sub(_stash, ISO_TIMESTAMP_RE.sub(_stash, out))
    guarded = US_PHONE_RE.sub(lambda m: _redact_snippet("phone", m.group(0)), guarded)

    def _redact_intl(match: re.Match[str]) -> str:
        digits_only = re.sub(r"\D", "", match.group(0))
        if 8 <= len(digits_only) <= 15:
            return _redact_snippet("phone", match.group(0))
        return match.group(0)

    guarded = INTL_PHONE_RE.sub(_redact_intl, guarded)
    for key, orig in placeholders.items():
        guarded = guarded.replace(key, orig)
    return guarded


def _parse_blinding_key_entries_safe(
    raw_key: Any,
    stimulus_to_condition: dict[str, str],
    stimulus_to_job: dict[str, str],
    blinding_violations: list[dict[str, Any]],
    source_label: str,
) -> None:
    """Invoke _parse_blinding_key_entries and sanitize all emitted violations against PII leakage."""
    raw_violations: list[dict[str, Any]] = []
    _parse_blinding_key_entries(
        raw_key,
        stimulus_to_condition,
        stimulus_to_job,
        raw_violations,
        source_label,
    )
    for violation in raw_violations:
        sanitized = dict(violation)
        detail = str(sanitized.get("detail", ""))
        for field in ("stimulus_code", "stimulus_x_code", "stimulus_y_code", "canonical_job"):
            raw_val = sanitized.get(field)
            if isinstance(raw_val, str) and raw_val:
                safe_val = _safe_label(raw_val)
                sanitized[field] = safe_val
                if safe_val != raw_val:
                    detail = detail.replace(raw_val, safe_val)
        detail = re.sub(
            r"(Unrecognized condition ')(.*?)(' for stimulus ')",
            lambda m: m.group(1) + _safe_label(m.group(2)) + m.group(3),
            detail,
        )
        sanitized["detail"] = _sanitize_text_for_pii(detail)
        blinding_violations.append(sanitized)


def _normalize_key_name(key: str) -> str:
    return re.sub(r"[\s-]+", "_", key.strip().lower())


def _is_non_empty_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return True


def _is_valid_pseudonymous_id(value: str) -> bool:
    """Check whether an ID value is safely pseudonymous (rejects real names & titles)."""
    stripped = value.strip()
    if not stripped:
        return False
    if any(ch.isspace() for ch in stripped):
        return False
    if "@" in stripped or "." in stripped:
        return False
    if HONORIFIC_ID_PREFIX_RE.search(stripped):
        return False
    if not PSEUDONYMOUS_TOKEN_RE.match(stripped):
        return False
    if stripped.lower() in ALLOWED_DIGITLESS_PLACEHOLDER_IDS:
        return True
    # Require at least one digit so First_Last / First-Last / JaneDoe / Alice fail closed
    if not any(ch.isdigit() for ch in stripped):
        return False
    return True


def _scan_string_for_pii(
    text: str,
    *,
    source: str,
    path: str,
    key_name: str | None,
    violations: list[dict[str, Any]],
) -> None:
    """Scan a single string value for all PII categories (fail closed, redacted)."""
    if not text or not text.strip():
        return

    # 1. Pseudonymous ID validation on designated ID keys
    if key_name and _normalize_key_name(key_name) in PSEUDONYMOUS_ID_KEYS:
        if not _is_valid_pseudonymous_id(text):
            violations.append(
                {
                    "type": "real_name_or_non_pseudonymous_id",
                    "source": source,
                    "path": path,
                    "redacted_snippet": _redact_snippet("non_pseudonymous_id", text),
                    "detail": (
                        f"Identifier field '{key_name}' must be a pseudonymous code "
                        "(e.g. BLD-01, P-01, EXT-R01) with no spaces, titles, or real names."
                    ),
                }
            )

    # 2. Email addresses
    for match in EMAIL_RE.finditer(text):
        violations.append(
            {
                "type": "email_address",
                "source": source,
                "path": path,
                "redacted_snippet": _redact_snippet("email", match.group(0)),
                "detail": "Detected email address in pilot submission.",
            }
        )

    # 3. URLs (http://, https://, www., mailto:)
    for match in URL_RE.finditer(text):
        violations.append(
            {
                "type": "url_leak",
                "source": source,
                "path": path,
                "redacted_snippet": _redact_snippet("url", match.group(0)),
                "detail": "Detected URL or mailto link in pilot submission.",
            }
        )

    # 4. Social handles (@handle; guarded against email addresses)
    for match in SOCIAL_HANDLE_RE.finditer(text):
        handle_token = "@" + match.group(1)
        violations.append(
            {
                "type": "social_handle",
                "source": source,
                "path": path,
                "redacted_snippet": _redact_snippet("social_handle", handle_token),
                "detail": "Detected social media handle in pilot submission.",
            }
        )

    # 5. SSNs / Tax IDs
    ssn_spans: list[tuple[int, int]] = []
    for match in SSN_HYPHEN_RE.finditer(text):
        ssn_spans.append(match.span())
        violations.append(
            {
                "type": "ssn_or_tax_id",
                "source": source,
                "path": path,
                "redacted_snippet": _redact_snippet("ssn", match.group(0)),
                "detail": "Detected SSN / Tax ID pattern in pilot submission.",
            }
        )
    for match in SSN_LABELED_RE.finditer(text):
        violations.append(
            {
                "type": "ssn_or_tax_id",
                "source": source,
                "path": path,
                "redacted_snippet": _redact_snippet("ssn", match.group(0)),
                "detail": "Detected labeled SSN / Tax ID in pilot submission.",
            }
        )

    # 6. Phone numbers (US & international), guarded against ISO-8601 timestamps & UUIDs
    masked = UUID_RE.sub(" ", ISO_TIMESTAMP_RE.sub(" ", text))
    phone_spans: list[tuple[int, int]] = []
    for match in US_PHONE_RE.finditer(masked):
        phone_spans.append(match.span())
        violations.append(
            {
                "type": "phone_number",
                "source": source,
                "path": path,
                "redacted_snippet": _redact_snippet("phone", match.group(0)),
                "detail": "Detected phone number in pilot submission.",
            }
        )
    for match in INTL_PHONE_RE.finditer(masked):
        span = match.span()
        # Avoid double-counting a +1 US number already caught by US_PHONE_RE
        if any(not (span[1] <= s[0] or span[0] >= s[1]) for s in phone_spans):
            continue
        digits_only = re.sub(r"\D", "", match.group(0))
        if 8 <= len(digits_only) <= 15:
            violations.append(
                {
                    "type": "phone_number",
                    "source": source,
                    "path": path,
                    "redacted_snippet": _redact_snippet("phone", match.group(0)),
                    "detail": "Detected international phone number in pilot submission.",
                }
            )

    # 7. IPv4 addresses (4 octets required; 2-part version strings like 1.0 / 2.3 are safe)
    for match in IPV4_RE.finditer(text):
        violations.append(
            {
                "type": "ipv4_address",
                "source": source,
                "path": path,
                "redacted_snippet": _redact_snippet("ipv4", match.group(0)),
                "detail": "Detected IPv4 address in pilot submission.",
            }
        )

    # 8. Free-text self-identification phrases & honorific real names
    self_id_matched = False
    for pattern in (SELF_ID_MY_NAME_RE, SELF_ID_IAM_NAME_RE, SELF_ID_CONTACT_RE, HONORIFIC_NAME_RE):
        for match in pattern.finditer(text):
            self_id_matched = True
            violations.append(
                {
                    "type": "self_identification_phrase",
                    "source": source,
                    "path": path,
                    "redacted_snippet": _redact_snippet("self_identification", match.group(0)),
                    "detail": "Detected self-identification phrase or honorific name in text.",
                }
            )
            break
        if self_id_matched:
            break


def scan_payload_for_pii(
    payload: Any,
    *,
    source: str,
    violations: list[dict[str, Any]],
    path: str = "$",
    parent_key: str | None = None,
) -> None:
    """Recursively scan any JSON payload (all dict keys & string values) for PII leaks."""
    if isinstance(payload, dict):
        for raw_key, value in payload.items():
            key_str = str(raw_key)
            safe_key = _safe_label(key_str)
            child_path = f"{path}.{safe_key}" if path != "$" else safe_key
            norm_key = _normalize_key_name(key_str)
            key_violations_before = len(violations)
            _scan_string_for_pii(
                key_str,
                source=source,
                path=child_path,
                key_name=None,
                violations=violations,
            )
            if len(violations) == key_violations_before and REAL_NAME_SPACE_RE.search(key_str):
                violations.append(
                    {
                        "type": "real_name_in_key",
                        "source": source,
                        "path": child_path,
                        "redacted_snippet": _redact_snippet("real_name_in_key", key_str),
                        "detail": "Detected potential real name in JSON object key.",
                    }
                )
            if norm_key in FORBIDDEN_PII_KEYS and _is_non_empty_value(value):
                violations.append(
                    {
                        "type": "forbidden_pii_key",
                        "source": source,
                        "path": child_path,
                        "key": key_str,
                        "redacted_snippet": _redact_snippet("forbidden_key_value", str(value)),
                        "detail": (
                            f"Forbidden identifying metadata key '{key_str}' has a non-empty value."
                        ),
                    }
                )
                # Still scan nested containers if dict/list so nested keys are also surfaced
                if isinstance(value, (dict, list)):
                    scan_payload_for_pii(
                        value,
                        source=source,
                        violations=violations,
                        path=child_path,
                        parent_key=key_str,
                    )
                continue

            scan_payload_for_pii(
                value,
                source=source,
                violations=violations,
                path=child_path,
                parent_key=key_str,
            )
    elif isinstance(payload, list):
        for idx, item in enumerate(payload):
            child_path = f"{path}[{idx}]"
            scan_payload_for_pii(
                item,
                source=source,
                violations=violations,
                path=child_path,
                parent_key=None,
            )
    elif isinstance(payload, str):
        _scan_string_for_pii(
            payload,
            source=source,
            path=path,
            key_name=parent_key,
            violations=violations,
        )


def _validate_scores_or_alignment(
    responses: dict[str, Any],
    *,
    source: str,
    path: str,
    schema_violations: list[dict[str, Any]],
) -> bool:
    """Validate rubric scores in [0.0, 2.0] (no bool/NaN/Inf) or clarity_alignment."""
    raw_scores: dict[str, Any] = {}
    has_score_container = False

    if "scores" in responses:
        if not isinstance(responses["scores"], dict):
            schema_violations.append(
                {
                    "type": "invalid_score",
                    "source": source,
                    "path": f"{path}.scores",
                    "detail": "'scores' field must be a JSON object mapping task IDs to numbers in [0.0, 2.0].",
                }
            )
            return False
        has_score_container = True
        raw_scores.update(responses["scores"])

    for key, value in responses.items():
        if key.startswith("score_"):
            has_score_container = True
            raw_scores[key[6:]] = value

    if has_score_container:
        valid_count = 0
        has_error = False
        for task_id, value in raw_scores.items():
            if value is None:
                continue
            safe_task_id = _safe_label(task_id)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                schema_violations.append(
                    {
                        "type": "invalid_score",
                        "source": source,
                        "path": f"{path}.scores.{safe_task_id}",
                        "detail": f"Rubric score for '{safe_task_id}' must be a finite number in [0.0, 2.0], not {type(value).__name__}.",
                    }
                )
                has_error = True
                continue
            fval = float(value)
            if not math.isfinite(fval) or not (0.0 <= fval <= 2.0):
                schema_violations.append(
                    {
                        "type": "invalid_score",
                        "source": source,
                        "path": f"{path}.scores.{safe_task_id}",
                        "detail": f"Rubric score for '{safe_task_id}' ({fval}) is out of allowed range [0.0, 2.0].",
                    }
                )
                has_error = True
                continue
            valid_count += 1
        if valid_count == 0 and not has_error:
            schema_violations.append(
                {
                    "type": "missing_score",
                    "source": source,
                    "path": f"{path}.scores",
                    "detail": "Listener observation has no non-null rubric scores.",
                }
            )
            return False
        return not has_error

    if "clarity_alignment" in responses:
        alignment = responses.get("clarity_alignment")
        if alignment is None or not isinstance(alignment, str) or not alignment.strip():
            schema_violations.append(
                {
                    "type": "missing_score",
                    "source": source,
                    "path": f"{path}.clarity_alignment",
                    "detail": "clarity_alignment must be one of 'missed', 'partial', or 'matched'.",
                }
            )
            return False
        raw_alignment = alignment.strip()
        token = raw_alignment.lower()
        if token not in CLARITY_ALIGNMENT_SCORES:
            safe_alignment = _safe_label(raw_alignment)
            safe_token = safe_alignment if safe_alignment != raw_alignment else _safe_label(token)
            schema_violations.append(
                {
                    "type": "invalid_clarity_alignment",
                    "source": source,
                    "path": f"{path}.clarity_alignment",
                    "detail": f"Invalid clarity_alignment '{safe_token}'; expected one of missed, partial, matched.",
                }
            )
            return False
        return True

    schema_violations.append(
        {
            "type": "missing_score",
            "source": source,
            "path": path,
            "detail": "Listener observation must include numeric 'scores'/'score_*' in [0.0, 2.0] or 'clarity_alignment'.",
        }
    )
    return False


def _validate_accessibility_issue(
    responses: dict[str, Any],
    *,
    source: str,
    path: str,
    schema_violations: list[dict[str, Any]],
) -> None:
    if "accessibility_issue" not in responses or responses["accessibility_issue"] is None:
        return
    val = responses["accessibility_issue"]
    if not isinstance(val, str) or val.strip().lower() not in {"yes", "no"}:
        schema_violations.append(
            {
                "type": "invalid_accessibility_issue",
                "source": source,
                "path": f"{path}.accessibility_issue",
                "detail": "accessibility_issue must be 'yes' or 'no'.",
            }
        )


def _check_blinding_key_leakage_and_jobs(
    stimulus_to_condition: dict[str, str],
    stimulus_to_job: dict[str, str],
    valid_jobs: set[str],
    blinding_violations: list[dict[str, Any]],
    schema_violations: list[dict[str, Any]],
    seen_leaked_codes: set[str],
) -> None:
    for code in sorted(stimulus_to_condition.keys()):
        if code in seen_leaked_codes:
            continue
        leak_match = STIMULUS_LEAKAGE_RE.search(code)
        if leak_match:
            seen_leaked_codes.add(code)
            safe_code = _safe_label(code)
            blinding_violations.append(
                {
                    "type": "stimulus_code_leakage",
                    "source": "blinding_key",
                    "stimulus_code": safe_code,
                    "leaked_token": leak_match.group(1),
                    "detail": (
                        f"Blinding key stimulus code '{safe_code}' leaks condition token "
                        f"'{leak_match.group(1)}'."
                    ),
                }
            )
    for code, job in sorted(stimulus_to_job.items()):
        if job and job not in valid_jobs:
            safe_code = _safe_label(code)
            safe_job = _safe_label(job)
            schema_violations.append(
                {
                    "type": "invalid_canonical_job",
                    "source": "blinding_key",
                    "path": f"blinding_key[{safe_code}].canonical_job",
                    "canonical_job": safe_job,
                    "detail": f"Blinding key references unknown canonical_job '{safe_job}'.",
                }
            )


def _validate_learner_pilot_record(
    record: dict[str, Any],
    *,
    source: str,
    path: str,
    valid_jobs: set[str],
    allow_synthetic: bool,
    schema_violations: list[dict[str, Any]],
) -> None:
    participant_id = str(
        record.get("participant_id") or record.get("participant_code") or ""
    ).strip()
    if not participant_id:
        schema_violations.append(
            {
                "type": "missing_required_field",
                "source": source,
                "path": f"{path}.participant_id",
                "detail": "learner_pilot_record requires non-empty participant_id.",
            }
        )

    job = str(record.get("canonical_job", "")).strip()
    if not job:
        schema_violations.append(
            {
                "type": "missing_canonical_job",
                "source": source,
                "path": f"{path}.canonical_job",
                "detail": "learner_pilot_record requires canonical_job.",
            }
        )
    elif job not in valid_jobs:
        safe_job = _safe_label(job)
        schema_violations.append(
            {
                "type": "invalid_canonical_job",
                "source": source,
                "path": f"{path}.canonical_job",
                "canonical_job": safe_job,
                "detail": f"Unknown canonical_job '{safe_job}' (must be one of the 18 canonical jobs).",
            }
        )

    consent_val = record.get("consent_confirmed")
    if consent_val is None and "consent" in record:
        consent_val = record.get("consent")
    if consent_val is not True:
        schema_violations.append(
            {
                "type": "missing_consent",
                "source": source,
                "path": f"{path}.consent_confirmed",
                "detail": "learner_pilot_record requires consent_confirmed=true.",
            }
        )

    if record.get("synthetic") is True and not allow_synthetic:
        schema_violations.append(
            {
                "type": "synthetic_not_allowed",
                "source": source,
                "path": f"{path}.synthetic",
                "detail": "Synthetic record rejected in real-submission mode (pass --allow-synthetic for dry runs).",
            }
        )


def _validate_independent_review_record(
    record: dict[str, Any],
    *,
    source: str,
    path: str,
    valid_jobs: set[str],
    allow_synthetic: bool,
    schema_violations: list[dict[str, Any]],
) -> None:
    reviewer_id = str(record.get("reviewer_id", "")).strip()
    if not reviewer_id:
        schema_violations.append(
            {
                "type": "missing_required_field",
                "source": source,
                "path": f"{path}.reviewer_id",
                "detail": "independent_review_record requires non-empty reviewer_id.",
            }
        )

    job = str(record.get("canonical_job", "")).strip()
    if not job:
        schema_violations.append(
            {
                "type": "missing_canonical_job",
                "source": source,
                "path": f"{path}.canonical_job",
                "detail": "independent_review_record requires canonical_job.",
            }
        )
    elif job not in valid_jobs:
        safe_job = _safe_label(job)
        schema_violations.append(
            {
                "type": "invalid_canonical_job",
                "source": source,
                "path": f"{path}.canonical_job",
                "canonical_job": safe_job,
                "detail": f"Unknown canonical_job '{safe_job}' (must be one of the 18 canonical jobs).",
            }
        )

    decision = str(record.get("decision", "")).strip()
    if not decision:
        schema_violations.append(
            {
                "type": "missing_required_field",
                "source": source,
                "path": f"{path}.decision",
                "detail": "independent_review_record requires non-empty decision.",
            }
        )

    if "consent_confirmed" in record and record["consent_confirmed"] is False:
        schema_violations.append(
            {
                "type": "missing_consent",
                "source": source,
                "path": f"{path}.consent_confirmed",
                "detail": "independent_review_record has consent_confirmed=false.",
            }
        )

    if record.get("synthetic") is True and not allow_synthetic:
        schema_violations.append(
            {
                "type": "synthetic_not_allowed",
                "source": source,
                "path": f"{path}.synthetic",
                "detail": "Synthetic record rejected in real-submission mode (pass --allow-synthetic for dry runs).",
            }
        )


def _validate_repo2_learner_observation(
    record: dict[str, Any],
    *,
    source: str,
    path: str,
    valid_jobs: set[str],
    allow_synthetic: bool,
    schema_violations: list[dict[str, Any]],
) -> None:
    responses = record.get("responses")
    if not isinstance(responses, dict):
        schema_violations.append(
            {
                "type": "malformed_record",
                "source": source,
                "path": f"{path}.responses",
                "detail": "communication_job_learner_observation requires a 'responses' object.",
            }
        )
        return

    for req_key in ("participant_code", "facilitator_code"):
        if not str(responses.get(req_key, "")).strip():
            schema_violations.append(
                {
                    "type": "missing_required_field",
                    "source": source,
                    "path": f"{path}.responses.{req_key}",
                    "detail": f"communication_job_learner_observation requires responses.{req_key}.",
                }
            )

    if responses.get("consent") is not True:
        schema_violations.append(
            {
                "type": "missing_consent",
                "source": source,
                "path": f"{path}.responses.consent",
                "detail": "communication_job_learner_observation requires responses.consent=true.",
            }
        )

    job = str(record.get("canonical_job") or responses.get("canonical_job") or "").strip()
    if job and job not in valid_jobs:
        safe_job = _safe_label(job)
        schema_violations.append(
            {
                "type": "invalid_canonical_job",
                "source": source,
                "path": f"{path}.canonical_job",
                "canonical_job": safe_job,
                "detail": f"Unknown canonical_job '{safe_job}' (must be one of the 18 canonical jobs).",
            }
        )

    is_synthetic = record.get("synthetic") is True or responses.get("synthetic") is True
    if is_synthetic and not allow_synthetic:
        schema_violations.append(
            {
                "type": "synthetic_not_allowed",
                "source": source,
                "path": f"{path}.synthetic",
                "detail": "Synthetic record rejected in real-submission mode (pass --allow-synthetic for dry runs).",
            }
        )

    for key, val in responses.items():
        if "_score_" in key and val is not None:
            safe_key = _safe_label(key)
            if isinstance(val, bool):
                schema_violations.append(
                    {
                        "type": "invalid_score",
                        "source": source,
                        "path": f"{path}.responses.{safe_key}",
                        "detail": f"Learner score '{safe_key}' must be 0, 1, or 2 (not bool).",
                    }
                )
            elif isinstance(val, (int, float)):
                if not math.isfinite(float(val)) or not (0.0 <= float(val) <= 2.0):
                    schema_violations.append(
                        {
                            "type": "invalid_score",
                            "source": source,
                            "path": f"{path}.responses.{safe_key}",
                            "detail": f"Learner score '{safe_key}' out of [0.0, 2.0].",
                        }
                    )
            elif isinstance(val, str):
                if val.strip() not in {"0", "1", "2"}:
                    schema_violations.append(
                        {
                            "type": "invalid_score",
                            "source": source,
                            "path": f"{path}.responses.{safe_key}",
                            "detail": f"Learner score '{safe_key}' must be '0', '1', or '2'.",
                        }
                    )
            else:
                schema_violations.append(
                    {
                        "type": "invalid_score",
                        "source": source,
                        "path": f"{path}.responses.{safe_key}",
                        "detail": f"Learner score '{safe_key}' has invalid type {type(val).__name__}.",
                    }
                )
        elif key.endswith("_safety_issue") and val is not None:
            safe_key = _safe_label(key)
            if not isinstance(val, str) or val.strip().lower() not in {"yes", "no"}:
                schema_violations.append(
                    {
                        "type": "invalid_accessibility_issue",
                        "source": source,
                        "path": f"{path}.responses.{safe_key}",
                        "detail": f"Safety issue flag '{safe_key}' must be 'yes' or 'no'.",
                    }
                )


def build_self_check_fixture(
    cards_path: Path = DEFAULT_SHARED_CARDS_PATH,
) -> dict[str, Any]:
    """Build a deterministic, clean, non-synthetic in-memory fixture for `--self-check`."""
    jobs = load_canonical_jobs(cards_path)
    selected_jobs = jobs[:2]
    blinding_key: list[dict[str, str]] = []
    stimulus_assignments: list[dict[str, Any]] = []
    observations: list[dict[str, Any]] = []

    listeners = ("BLD-01", "BLD-02")
    for j_idx, job in enumerate(selected_jobs, start=1):
        stim_b = f"STIM-SC{j_idx:02d}-X"
        stim_a = f"STIM-SC{j_idx:02d}-Y"
        blinding_key.append(
            {
                "canonical_job": job,
                "stimulus_x_code": stim_b,
                "stimulus_x_condition": "condition_b_control_baseline",
                "stimulus_y_code": stim_a,
                "stimulus_y_condition": "condition_a_lesson_scaffold",
            }
        )
        for l_idx, listener_id in enumerate(listeners):
            before_first = (j_idx + l_idx) % 2 == 0
            order = [stim_b, stim_a] if before_first else [stim_a, stim_b]
            stimulus_assignments.append(
                {
                    "canonical_job": job,
                    "listener_id": listener_id,
                    "presentation_order": order,
                }
            )
            pair_id = f"SC-J{j_idx:02d}-P01"
            for stim_code, score_val in ((stim_b, 1.0), (stim_a, 1.5)):
                observations.append(
                    {
                        "pair_id": pair_id,
                        "listener_id": listener_id,
                        "canonical_job": job,
                        "stimulus_code": stim_code,
                        "condition": "unknown_or_blinded",
                        "presentation_order": order,
                        "recorded_at": "2026-12-06T19:00:00Z",
                        "scores": {"main_point_recall": score_val, "clarity_rating": score_val},
                        "accessibility_issue": "no",
                        "consent_confirmed": True,
                        "synthetic": False,
                        "blinding_broken": False,
                        "notes": "Clear structure and pacing on second take.",
                    }
                )

    return {
        "schema_version": "1.0",
        "record_type": "paired_blinded_listener_bundle",
        "cohort_id": "self-check-clean-fixture-v1",
        "synthetic": False,
        "blinding_key": blinding_key,
        "stimulus_assignments": stimulus_assignments,
        "observations": observations,
    }


def validate_pilot_submissions(
    input_payloads: list[tuple[str, Any]],
    *,
    blinding_key_payload: Any | None = None,
    allow_synthetic: bool = False,
    allow_unpaired: bool = False,
    mode: str | None = None,
    files_scanned: int | None = None,
    cards_path: Path = DEFAULT_SHARED_CARDS_PATH,
    protocol_path: Path | None = None,
) -> dict[str, Any]:
    """Validate pilot submission payloads for PII safety, blinding/pair integrity, and schema."""
    canonical_jobs = load_canonical_jobs(cards_path)
    valid_jobs = set(canonical_jobs)
    protocol_stim_to_job = _load_protocol_stimulus_map(protocol_path)

    pii_violations: list[dict[str, Any]] = []
    blinding_violations: list[dict[str, Any]] = []
    schema_violations: list[dict[str, Any]] = []

    stimulus_to_condition: dict[str, str] = {}
    stimulus_to_job: dict[str, str] = {}
    assignment_orders: dict[tuple[str, str], list[str]] = {}
    seen_leaked_key_codes: set[str] = set()

    # Scan external blinding key payload for PII & parse entries
    if blinding_key_payload is not None:
        scan_payload_for_pii(
            blinding_key_payload,
            source="external_blinding_key",
            violations=pii_violations,
        )
        _parse_blinding_key_entries_safe(
            blinding_key_payload,
            stimulus_to_condition,
            stimulus_to_job,
            blinding_violations,
            "external_blinding_key",
        )
        if isinstance(blinding_key_payload, dict):
            _extract_assignments(
                blinding_key_payload.get("stimulus_assignments"),
                assignment_orders,
            )

    # Raw listener observations collected for blinding & pair validation:
    # (source_label, fmt, path, obs_dict)
    listener_observations: list[tuple[str, str, str, dict[str, Any]]] = []
    records_scanned = 0
    saw_synthetic = False

    def _ingest_dict_record(source_label: str, path: str, item: dict[str, Any]) -> None:
        nonlocal records_scanned, saw_synthetic
        rtype = item.get("record_type")
        ptype = item.get("packet_type")

        if ptype == "horizon3_pilot_cohort_packet" or rtype == "horizon3_pilot_cohort_packet":
            records_scanned += 1
            if "coordinator_only_blinding_key" in item:
                _parse_blinding_key_entries_safe(
                    item.get("coordinator_only_blinding_key"),
                    stimulus_to_condition,
                    stimulus_to_job,
                    blinding_violations,
                    source_label,
                )
            elif "blinding_key" in item:
                _parse_blinding_key_entries_safe(
                    item.get("blinding_key"),
                    stimulus_to_condition,
                    stimulus_to_job,
                    blinding_violations,
                    source_label,
                )
            else:
                schema_violations.append(
                    {
                        "type": "missing_blinding_key",
                        "source": source_label,
                        "path": path,
                        "detail": "horizon3_pilot_cohort_packet is missing coordinator_only_blinding_key.",
                    }
                )
            _extract_assignments(item.get("stimulus_assignments"), assignment_orders)
            if item.get("synthetic") is True:
                saw_synthetic = True
                if not allow_synthetic:
                    schema_violations.append(
                        {
                            "type": "synthetic_not_allowed",
                            "source": source_label,
                            "path": f"{path}.synthetic",
                            "detail": "Synthetic cohort packet rejected in real-submission mode.",
                        }
                    )
            return

        if rtype == "paired_blinded_listener_bundle":
            if item.get("synthetic") is True:
                saw_synthetic = True
                if not allow_synthetic:
                    schema_violations.append(
                        {
                            "type": "synthetic_not_allowed",
                            "source": source_label,
                            "path": f"{path}.synthetic",
                            "detail": "Synthetic bundle rejected in real-submission mode (pass --allow-synthetic for dry runs).",
                        }
                    )
            if "blinding_key" in item:
                _parse_blinding_key_entries_safe(
                    item.get("blinding_key"),
                    stimulus_to_condition,
                    stimulus_to_job,
                    blinding_violations,
                    source_label,
                )
            if "stimulus_assignments" in item:
                _extract_assignments(item.get("stimulus_assignments"), assignment_orders)
            obs_list = item.get("observations")
            if not isinstance(obs_list, list) or len(obs_list) == 0:
                schema_violations.append(
                    {
                        "type": "malformed_record",
                        "source": source_label,
                        "path": f"{path}.observations",
                        "detail": "paired_blinded_listener_bundle requires a non-empty 'observations' list.",
                    }
                )
                return
            for o_idx, obs in enumerate(obs_list):
                obs_path = f"{path}.observations[{o_idx}]" if path != "$" else f"observations[{o_idx}]"
                if not isinstance(obs, dict):
                    schema_violations.append(
                        {
                            "type": "malformed_record",
                            "source": source_label,
                            "path": obs_path,
                            "detail": "Bundle observation entry must be a JSON object.",
                        }
                    )
                    continue
                records_scanned += 1
                listener_observations.append(
                    (source_label, "paired_blinded_listener_bundle", obs_path, obs)
                )
            return

        if rtype == "blinded_listener_outcome":
            records_scanned += 1
            if "coordinator_only_blinding_key" in item:
                blinding_violations.append(
                    {
                        "type": "coordinator_key_embedded_in_listener_record",
                        "source": source_label,
                        "path": f"{path}.coordinator_only_blinding_key",
                        "detail": (
                            "Single-listener blinded_listener_outcome must not embed "
                            "coordinator_only_blinding_key."
                        ),
                    }
                )
            listener_observations.append((source_label, "blinded_listener_outcome", path, item))
            return

        if rtype == "communication_job_listener_outcome_observation":
            records_scanned += 1
            listener_observations.append(
                (source_label, "communication_job_listener_outcome_observation", path, item)
            )
            return

        if rtype == "learner_pilot_record":
            records_scanned += 1
            if item.get("synthetic") is True:
                saw_synthetic = True
            _validate_learner_pilot_record(
                item,
                source=source_label,
                path=path,
                valid_jobs=valid_jobs,
                allow_synthetic=allow_synthetic,
                schema_violations=schema_violations,
            )
            return

        if rtype == "independent_review_record":
            records_scanned += 1
            if item.get("synthetic") is True:
                saw_synthetic = True
            _validate_independent_review_record(
                item,
                source=source_label,
                path=path,
                valid_jobs=valid_jobs,
                allow_synthetic=allow_synthetic,
                schema_violations=schema_violations,
            )
            return

        if rtype == "communication_job_learner_observation":
            records_scanned += 1
            if item.get("synthetic") is True or (
                isinstance(item.get("responses"), dict)
                and item["responses"].get("synthetic") is True
            ):
                saw_synthetic = True
            _validate_repo2_learner_observation(
                item,
                source=source_label,
                path=path,
                valid_jobs=valid_jobs,
                allow_synthetic=allow_synthetic,
                schema_violations=schema_violations,
            )
            return

        # Unknown top-level / array record shape -> fail closed
        safe_rtype = _safe_label(rtype) if rtype is not None else None
        safe_ptype = _safe_label(ptype) if ptype is not None else None
        schema_violations.append(
            {
                "type": "unknown_record_type",
                "source": source_label,
                "path": path,
                "record_type": safe_rtype,
                "detail": (
                    f"Unsupported or missing record_type/packet_type ({safe_rtype!r} / {safe_ptype!r}); "
                    "rejected fail-closed."
                ),
            }
        )

    # Pass 1: Recursive PII scan on every payload + dispatch supported shapes
    for source_label, payload in input_payloads:
        scan_payload_for_pii(payload, source=source_label, violations=pii_violations)
        if isinstance(payload, dict):
            _ingest_dict_record(source_label, "$", payload)
        elif isinstance(payload, list):
            if len(payload) == 0:
                schema_violations.append(
                    {
                        "type": "empty_submission_array",
                        "source": source_label,
                        "path": "$",
                        "detail": "Top-level JSON array contains zero records.",
                    }
                )
                continue
            for idx, item in enumerate(payload):
                item_path = f"$[{idx}]"
                if not isinstance(item, dict):
                    schema_violations.append(
                        {
                            "type": "malformed_record",
                            "source": source_label,
                            "path": item_path,
                            "detail": "Array element must be a JSON object.",
                        }
                    )
                    continue
                if (
                    "record_type" not in item
                    and "packet_type" not in item
                    and ("listener_id" in item or "participant_code" in item)
                    and ("stimulus_code" in item or "stimulus_id" in item)
                    and ("scores" in item or "clarity_alignment" in item)
                ):
                    records_scanned += 1
                    listener_observations.append((source_label, "list_observation", item_path, item))
                    continue
                _ingest_dict_record(source_label, item_path, item)
        else:
            schema_violations.append(
                {
                    "type": "malformed_top_level_payload",
                    "source": source_label,
                    "path": "$",
                    "detail": (
                        f"Top-level JSON payload must be an object or array, got {type(payload).__name__}."
                    ),
                }
            )

    # Check blinding key stimulus codes for condition leakage & valid canonical_job
    _check_blinding_key_leakage_and_jobs(
        stimulus_to_condition,
        stimulus_to_job,
        valid_jobs,
        blinding_violations,
        schema_violations,
        seen_leaked_key_codes,
    )

    # Pass 2: Validate listener observations (blinding, consent, synthetic, job, scores, pairing)
    grouped_by_slot: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)

    for idx, (source_label, fmt, path, raw) in enumerate(listener_observations):
        is_repo2 = fmt == "communication_job_listener_outcome_observation"
        responses = raw.get("responses") if (is_repo2 and isinstance(raw.get("responses"), dict)) else raw
        if is_repo2 and not isinstance(raw.get("responses"), dict):
            schema_violations.append(
                {
                    "type": "malformed_record",
                    "source": source_label,
                    "path": f"{path}.responses",
                    "detail": "communication_job_listener_outcome_observation requires a 'responses' object.",
                }
            )
            continue

        # 1. Explicit blinding break check
        if (
            raw.get("blinding_broken") is True
            or raw.get("unblinded") is True
            or responses.get("blinding_broken") is True
            or responses.get("unblinded") is True
        ):
            blinding_violations.append(
                {
                    "type": "blinding_broken",
                    "source": source_label,
                    "path": path,
                    "record_index": idx,
                    "detail": "Observation explicitly flagged with blinding_broken=true or unblinded=true.",
                }
            )

        # 2. Consent check (fail closed)
        if is_repo2:
            consent_ok = responses.get("consent") is True
        else:
            consent_val = raw.get("consent_confirmed")
            if consent_val is None and "consent" in raw:
                consent_val = raw.get("consent")
            consent_ok = consent_val is True

        if not consent_ok:
            schema_violations.append(
                {
                    "type": "missing_consent",
                    "source": source_label,
                    "path": f"{path}.consent",
                    "detail": "Listener observation requires explicit consent_confirmed=true (or responses.consent=true).",
                }
            )

        # 3. Synthetic check
        is_synthetic = raw.get("synthetic") is True or responses.get("synthetic") is True
        if is_synthetic:
            saw_synthetic = True
            if not allow_synthetic:
                schema_violations.append(
                    {
                        "type": "synthetic_not_allowed",
                        "source": source_label,
                        "path": f"{path}.synthetic",
                        "detail": "Synthetic observation rejected in real-submission mode (pass --allow-synthetic for dry runs).",
                    }
                )

        # 4. Identifiers & canonical_job
        if is_repo2:
            listener_id = str(responses.get("participant_code", "")).strip()
            stimulus_code = str(responses.get("stimulus_id", "")).strip() or None
            canonical_job = (
                str(raw.get("canonical_job") or responses.get("canonical_job") or "").strip()
                or (protocol_stim_to_job.get(stimulus_code, "") if stimulus_code else "")
                or (stimulus_to_job.get(stimulus_code, "") if stimulus_code else "")
            )
            if not canonical_job and stimulus_code and stimulus_code.startswith("draft-"):
                parts = stimulus_code.split("-")
                if len(parts) >= 3:
                    canonical_job = "-".join(parts[1:-1])
            pair_id = str(
                raw.get("pair_id")
                or responses.get("pair_id")
                or (f"{canonical_job}:{listener_id}" if canonical_job and listener_id else "")
            ).strip()
            raw_condition = responses.get("condition")
        else:
            listener_id = str(raw.get("listener_id") or raw.get("participant_code") or "").strip()
            stimulus_code = str(raw.get("stimulus_code") or raw.get("stimulus_id") or "").strip() or None
            canonical_job = (
                str(raw.get("canonical_job", "")).strip()
                or (stimulus_to_job.get(stimulus_code, "") if stimulus_code else "")
            )
            pair_id = str(
                raw.get("pair_id")
                or (f"{canonical_job}:{listener_id}" if canonical_job and listener_id else "")
            ).strip()
            raw_condition = raw.get("condition")

        if not listener_id:
            schema_violations.append(
                {
                    "type": "missing_required_field",
                    "source": source_label,
                    "path": f"{path}.listener_id",
                    "detail": "Listener observation requires non-empty listener_id / participant_code.",
                }
            )
        if not canonical_job:
            schema_violations.append(
                {
                    "type": "missing_canonical_job",
                    "source": source_label,
                    "path": f"{path}.canonical_job",
                    "detail": "Listener observation requires canonical_job.",
                }
            )
        elif canonical_job not in valid_jobs:
            safe_job = _safe_label(canonical_job)
            schema_violations.append(
                {
                    "type": "invalid_canonical_job",
                    "source": source_label,
                    "path": f"{path}.canonical_job",
                    "canonical_job": safe_job,
                    "detail": f"Unknown canonical_job '{safe_job}' (must be one of the 18 canonical jobs).",
                }
            )

        # 5. Rubric scores / clarity_alignment & accessibility_issue
        _validate_scores_or_alignment(
            responses,
            source=source_label,
            path=path,
            schema_violations=schema_violations,
        )
        _validate_accessibility_issue(
            responses,
            source=source_label,
            path=path,
            schema_violations=schema_violations,
        )

        # 6. Condition resolution & blinding integrity checks
        raw_cond_token = "" if raw_condition is None else str(raw_condition).strip().lower()
        needs_unblinding = raw_cond_token in BLINDED_CONDITION_MARKERS

        if stimulus_code and (
            needs_unblinding
            or fmt in {"paired_blinded_listener_bundle", "blinded_listener_outcome"}
            or bool(stimulus_to_condition)
        ):
            leak_match = STIMULUS_LEAKAGE_RE.search(stimulus_code)
            if leak_match:
                safe_stim = _safe_label(stimulus_code)
                blinding_violations.append(
                    {
                        "type": "stimulus_code_leakage",
                        "source": source_label,
                        "path": path,
                        "record_index": idx,
                        "stimulus_code": safe_stim,
                        "leaked_token": leak_match.group(1),
                        "detail": (
                            f"Stimulus code '{safe_stim}' leaks condition token "
                            f"'{leak_match.group(1)}'."
                        ),
                    }
                )
                continue

        if needs_unblinding:
            if not stimulus_code or stimulus_code not in stimulus_to_condition:
                safe_stim = _safe_label(stimulus_code)
                blinding_violations.append(
                    {
                        "type": "unmapped_stimulus_code",
                        "source": source_label,
                        "path": path,
                        "record_index": idx,
                        "stimulus_code": safe_stim,
                        "detail": (
                            f"Blinded observation stimulus_code '{safe_stim}' "
                            "is missing from blinding key."
                        ),
                    }
                )
                continue
            resolved_condition = stimulus_to_condition[stimulus_code]
        else:
            resolved_condition = normalize_condition(raw_condition)
            if resolved_condition is None:
                schema_violations.append(
                    {
                        "type": "invalid_condition",
                        "source": source_label,
                        "path": f"{path}.condition",
                        "detail": f"Unrecognized condition '{_safe_label(str(raw_condition))}'.",
                    }
                )
                continue
            if stimulus_code and stimulus_code in stimulus_to_condition:
                key_cond = stimulus_to_condition[stimulus_code]
                if key_cond != resolved_condition:
                    safe_stim = _safe_label(stimulus_code)
                    blinding_violations.append(
                        {
                            "type": "blinding_key_mismatch",
                            "source": source_label,
                            "path": path,
                            "record_index": idx,
                            "stimulus_code": safe_stim,
                            "detail": (
                                f"Condition '{resolved_condition}' conflicts with blinding key "
                                f"condition '{key_cond}' for stimulus '{safe_stim}'."
                            ),
                        }
                    )
                    continue

        if not listener_id or not canonical_job or not pair_id:
            continue

        pres_order_raw = raw.get("presentation_order") or responses.get("presentation_order")
        pres_order: list[str] | None = None
        if isinstance(pres_order_raw, list) and len(pres_order_raw) >= 2:
            pres_order = [str(x).strip() for x in pres_order_raw]
        elif (canonical_job, listener_id) in assignment_orders:
            pres_order = assignment_orders[(canonical_job, listener_id)]

        grouped_by_slot[(canonical_job, pair_id, listener_id, resolved_condition)].append(
            {
                "source": source_label,
                "path": path,
                "stimulus_code": stimulus_code,
                "presentation_order": pres_order,
            }
        )

    # Pass 3: Duplicate slot detection, pair completeness, & counterbalancing diagnostics
    valid_by_pair: dict[tuple[str, str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
    for (job, pair_id, listener_id, condition), slot_obs in sorted(grouped_by_slot.items()):
        if len(slot_obs) > 1:
            safe_job = _safe_label(job)
            safe_pair_id = _safe_label(pair_id, is_id=True)
            blinding_violations.append(
                {
                    "type": "duplicate_observation",
                    "canonical_job": safe_job,
                    "pair_id": safe_pair_id,
                    "condition": condition,
                    "count": len(slot_obs),
                    "detail": (
                        f"Duplicate observations ({len(slot_obs)}) for "
                        f"pair '{safe_pair_id}', job '{safe_job}', condition '{condition}'."
                    ),
                }
            )
            continue
        valid_by_pair[(job, pair_id, listener_id)][condition] = slot_obs[0]

    complete_pairs = 0
    unpaired_before_only: list[dict[str, str]] = []
    unpaired_after_only: list[dict[str, str]] = []
    before_first_count = 0
    after_first_count = 0

    for (job, pair_id, listener_id), pair_map in sorted(valid_by_pair.items()):
        has_before = "before" in pair_map
        has_after = "after" in pair_map
        if has_before and not has_after:
            safe_job = _safe_label(job)
            safe_pair_id = _safe_label(pair_id, is_id=True)
            unpaired_before_only.append(
                {"canonical_job": safe_job, "pair_id": safe_pair_id, "missing_condition": "after"}
            )
            if not allow_unpaired:
                blinding_violations.append(
                    {
                        "type": "incomplete_pair",
                        "canonical_job": safe_job,
                        "pair_id": safe_pair_id,
                        "present_condition": "before",
                        "missing_condition": "after",
                        "detail": (
                            f"Orphan half-pair for job '{safe_job}', pair '{safe_pair_id}': "
                            "missing 'after' observation."
                        ),
                    }
                )
            continue
        if has_after and not has_before:
            safe_job = _safe_label(job)
            safe_pair_id = _safe_label(pair_id, is_id=True)
            unpaired_after_only.append(
                {"canonical_job": safe_job, "pair_id": safe_pair_id, "missing_condition": "before"}
            )
            if not allow_unpaired:
                blinding_violations.append(
                    {
                        "type": "incomplete_pair",
                        "canonical_job": safe_job,
                        "pair_id": safe_pair_id,
                        "present_condition": "after",
                        "missing_condition": "before",
                        "detail": (
                            f"Orphan half-pair for job '{safe_job}', pair '{safe_pair_id}': "
                            "missing 'before' observation."
                        ),
                    }
                )
            continue

        complete_pairs += 1
        obs_b = pair_map["before"]
        obs_a = pair_map["after"]
        order = obs_b.get("presentation_order") or obs_a.get("presentation_order")
        if isinstance(order, list) and len(order) >= 2:
            first_tok = str(order[0]).strip()
            if obs_b.get("stimulus_code") and first_tok == obs_b["stimulus_code"]:
                before_first_count += 1
            elif obs_a.get("stimulus_code") and first_tok == obs_a["stimulus_code"]:
                after_first_count += 1
            else:
                norm_first = normalize_condition(first_tok)
                if norm_first == "before":
                    before_first_count += 1
                elif norm_first == "after":
                    after_first_count += 1

    max_order = max(before_first_count, after_first_count)
    order_balance_ratio = (
        round(min(before_first_count, after_first_count) / max_order, 6)
        if max_order > 0
        else None
    )

    incomplete_pairs = len(unpaired_before_only) + len(unpaired_after_only)
    resolved_mode = mode or ("synthetic_dry_run" if (allow_synthetic and saw_synthetic) else "real_submission")
    passed = (
        len(pii_violations) == 0
        and len(blinding_violations) == 0
        and len(schema_violations) == 0
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "record_type": RECORD_TYPE,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "epistemic_status": EPISTEMIC_STATUS,
        "promoted_jobs": PROMOTED_JOBS,
        "total_jobs": TOTAL_CANONICAL_JOBS,
        "promotion_eligible": PROMOTION_ELIGIBLE,
        "claim_boundary": CLAIM_BOUNDARY,
        "passed": passed,
        "mode": resolved_mode,
        "summary": {
            "files_scanned": files_scanned if files_scanned is not None else len(input_payloads),
            "records_scanned": records_scanned,
            "complete_pairs": complete_pairs,
            "incomplete_pairs": incomplete_pairs,
            "pii_violations_count": len(pii_violations),
            "blinding_violations_count": len(blinding_violations),
            "schema_violations_count": len(schema_violations),
        },
        "counterbalancing": {
            "before_first_count": before_first_count,
            "after_first_count": after_first_count,
            "order_balance_ratio": order_balance_ratio,
        },
        "pair_integrity": {
            "complete_pairs": complete_pairs,
            "incomplete_pairs": incomplete_pairs,
            "unpaired_before_only": unpaired_before_only,
            "unpaired_after_only": unpaired_after_only,
        },
        "pii_violations": pii_violations,
        "blinding_violations": blinding_violations,
        "schema_violations": schema_violations,
    }


def render_markdown_report(report: dict[str, Any]) -> str:
    """Render a PII-safe Markdown summary of the validation report."""
    summary = report["summary"]
    cb = report["counterbalancing"]
    status = "PASSED" if report["passed"] else "FAILED"
    lines = [
        "# Pilot Submission Validation Report",
        "",
        f"- **Status:** `{status}`",
        f"- **Mode:** `{report['mode']}`",
        f"- **Epistemic Status:** `{report['epistemic_status']}` "
        f"(`{report['promoted_jobs']}/{report['total_jobs']}` promoted, "
        f"`promotion_eligible={report['promotion_eligible']}`)",
        f"- **Generated At:** `{report['generated_at']}`",
        "",
        f"> **Claim Boundary:** {report['claim_boundary']}",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Files scanned | {summary['files_scanned']} |",
        f"| Records scanned | {summary['records_scanned']} |",
        f"| Complete pairs | {summary['complete_pairs']} |",
        f"| Incomplete pairs | {summary['incomplete_pairs']} |",
        f"| PII violations | {summary['pii_violations_count']} |",
        f"| Blinding violations | {summary['blinding_violations_count']} |",
        f"| Schema violations | {summary['schema_violations_count']} |",
        f"| Order counterbalancing (before-first / after-first) | {cb['before_first_count']} / {cb['after_first_count']} |",
        f"| Order balance ratio | {cb['order_balance_ratio']} |",
        "",
    ]

    for heading, key in (
        ("PII Violations (Redacted)", "pii_violations"),
        ("Blinding & Pair Violations", "blinding_violations"),
        ("Schema Violations", "schema_violations"),
    ):
        items = report.get(key, [])
        lines.append(f"## {heading}")
        lines.append("")
        if not items:
            lines.append("- None.")
        else:
            for item in items:
                vtype = item.get("type", "violation")
                path = _sanitize_text_for_pii(str(item.get("path", item.get("source", "$"))))
                snippet = item.get("redacted_snippet")
                detail = _sanitize_text_for_pii(str(item.get("detail", "")))
                extra = f" `{snippet}`" if snippet else ""
                lines.append(f"- **`{vtype}`** at `{path}`{extra}: {detail}")
        lines.append("")

    return "\n".join(lines)


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Fail-closed PII-safe pilot submission validator across all 6 Repo 1 & Repo 2 formats "
            "(pure Python stdlib, read-only by default)."
        )
    )
    parser.add_argument(
        "--input",
        action="append",
        default=[],
        help="Input JSON/JSONL file or directory (repeatable).",
    )
    parser.add_argument(
        "--blinding-key",
        default=None,
        help="Optional external blinding key or horizon3_pilot_cohort_packet JSON file.",
    )
    parser.add_argument(
        "--allow-synthetic",
        action="store_true",
        default=False,
        help="Allow synthetic=true records (for dry-run validation only; never promotes jobs).",
    )
    parser.add_argument(
        "--allow-unpaired",
        action="store_true",
        default=False,
        help="Allow orphan half-pairs without failing validation (default: fail-closed).",
    )
    parser.add_argument(
        "--self-check",
        action="store_true",
        default=False,
        help="Run built-in deterministic clean fixture in memory for fast read-only CI validation.",
    )
    parser.add_argument(
        "--json-out",
        default=None,
        help="Optional path to write JSON validation report.",
    )
    parser.add_argument(
        "--md-out",
        default=None,
        help="Optional path to write Markdown validation report.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_arg_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 2
        return code

    if not args.self_check and not args.input:
        print(
            "Error: provide at least one --input <file-or-dir> or pass --self-check.",
            file=sys.stderr,
        )
        return 2
    if args.self_check and args.input:
        print(
            "Error: --self-check cannot be combined with --input.",
            file=sys.stderr,
        )
        return 2

    try:
        blinding_key_payload: Any | None = None
        if args.blinding_key:
            key_path = Path(args.blinding_key)
            if not key_path.is_file():
                raise FileNotFoundError(f"Blinding key file does not exist: {key_path}")
            loaded_keys = _load_json_or_jsonl(key_path)
            blinding_key_payload = loaded_keys[0] if len(loaded_keys) == 1 else loaded_keys

        if args.self_check:
            fixture = build_self_check_fixture()
            report = validate_pilot_submissions(
                [("self_check_fixture", fixture)],
                blinding_key_payload=blinding_key_payload,
                allow_synthetic=False,
                allow_unpaired=args.allow_unpaired,
                mode="self_check",
                files_scanned=1,
            )
        else:
            input_paths = [Path(p) for p in args.input]
            files = _iter_input_files(input_paths)
            if not files:
                raise FileNotFoundError("No .json or .jsonl files found in provided --input paths.")
            input_payloads: list[tuple[str, Any]] = []
            for fpath in files:
                for item in _load_json_or_jsonl(fpath):
                    input_payloads.append((str(fpath), item))
            report = validate_pilot_submissions(
                input_payloads,
                blinding_key_payload=blinding_key_payload,
                allow_synthetic=args.allow_synthetic,
                allow_unpaired=args.allow_unpaired,
                files_scanned=len(files),
            )
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if args.md_out:
        md_path = Path(args.md_out)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(render_markdown_report(report), encoding="utf-8")

    s = report["summary"]
    status = "PASSED" if report["passed"] else "FAILED"
    print(
        f"pilot_submission_validator {status} ({report['mode']}): "
        f"files={s['files_scanned']}, records={s['records_scanned']}, "
        f"pairs={s['complete_pairs']} (incomplete={s['incomplete_pairs']}), "
        f"pii={s['pii_violations_count']}, blinding={s['blinding_violations_count']}, "
        f"schema={s['schema_violations_count']}, "
        f"epistemic_status={report['epistemic_status']} "
        f"({report['promoted_jobs']}/{report['total_jobs']} promoted, "
        f"promotion_eligible={report['promotion_eligible']})"
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
