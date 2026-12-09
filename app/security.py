"""PatchPilot Security Engine: Pre-LLM secret scanning, entropy analysis, and SAST detection."""

from __future__ import annotations

import re
import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class SecretFinding:
    secret_type: str
    file_path: str
    line_number: int | None
    matched_text_masked: str
    raw_snippet: str
    severity: str = "CRITICAL"


# Common high-risk secret patterns
SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("AWS Access Key ID", re.compile(r"\b(?:AKIA|AGPA|AIDA|AROA|AIPA|ANPA|ANVA|ASIA)[A-Z0-9]{16}\b")),
    ("GitHub Personal Access Token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[a-zA-Z0-9]{36,255}\b")),
    ("GitHub Fine-Grained Token", re.compile(r"\bgithub_pat_[a-zA-Z0-9]{22}_[a-zA-Z0-9]{59}\b")),
    # sk-ant- is Anthropic's prefix; without the lookahead an Anthropic key also matched as OpenAI.
    ("OpenAI API Key", re.compile(r"\bsk-(?!ant-)(?:proj-|admin-|svcacct-)?[a-zA-Z0-9_\-]{32,128}\b")),
    ("Anthropic API Key", re.compile(r"\bsk-ant-api03-[a-zA-Z0-9_\-]{32,128}\b")),
    ("Stripe Live Secret Key", re.compile(r"\bsk_live_[0-9a-zA-Z]{24,99}\b")),
    ("Google Cloud API Key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("Slack API Token", re.compile(r"\bxox[baprs]-[0-9a-zA-Z]{10,48}\b")),
    ("Private Encryption Key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
]


def mask_secret(secret: str) -> str:
    """Mask sensitive string leaving only edge characters visible."""
    s = secret.strip()
    if len(s) <= 8:
        return "*" * len(s)
    prefix_len = min(4, len(s) // 4)
    suffix_len = min(2, len(s) // 6)
    masked_middle = "*" * (len(s) - prefix_len - suffix_len)
    return f"{s[:prefix_len]}{masked_middle}{s[-suffix_len:]}"


# SHA-256 digests of exact synthetic test lines in tests/test_prompt_privacy.py
FIXTURE_LINE_HASHES = {
    "e55557d490530e50de80ab2e604477c9f038e3bd47f153e82895fcc532bbbc4c",
    "9fb1cb6331440711221982729d0e6d2a3e5113cf910eb1b7a835089542be325f",
}

_PRIVATE_KEY_END_RE = re.compile(r"-----END (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")


def _has_private_key_material(raw_lines: list[str], line_idx: int, header_end: int) -> bool:
    """Return True when a PEM header is accompanied by base64 private-key material."""
    tail = raw_lines[line_idx][1:][header_end:]
    expanded_tail = tail.replace("\\r\\n", "\n").replace("\\n", "\n")
    stripped_tail = expanded_tail.strip()
    if "\n" not in expanded_tail and stripped_tail[:1] in ('"', "'") and not stripped_tail.startswith(('"""', "'''")):
        return False

    chunks = [expanded_tail]
    has_end = bool(_PRIVATE_KEY_END_RE.search(expanded_tail))
    if not has_end:
        for next_line in raw_lines[line_idx + 1 : line_idx + 128]:
            if next_line.startswith(("diff --git ", "+++ ", "--- a/", "@@ ")):
                break
            if next_line.startswith("-"):
                continue
            content = next_line[1:] if next_line.startswith(("+", " ")) else next_line
            chunks.append(content)
            if _PRIVATE_KEY_END_RE.search(content):
                has_end = True
                break

    block = "\n".join(chunks).replace("\\r\\n", "\n").replace("\\n", "\n")
    end_match = _PRIVATE_KEY_END_RE.search(block)
    if end_match:
        block = block[: end_match.start()]

    b64_chars = 0
    for candidate in block.splitlines():
        cleaned = candidate.strip().strip("\"'`,;\\")
        if not cleaned or ":" in cleaned:
            continue
        if re.fullmatch(r"[A-Za-z0-9+/=]{16,}", cleaned):
            b64_chars += len(cleaned)
        elif not has_end:
            break
    return b64_chars >= 32


def scan_diff_for_secrets(raw_diff: str) -> list[SecretFinding]:
    """Scan newly added diff lines in memory for exposed secrets and tokens."""
    findings: list[SecretFinding] = []
    current_file = "unknown"
    current_line = 0

    hunk_regex = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
    raw_lines = raw_diff.splitlines()

    for idx, line in enumerate(raw_lines):
        # Track active target file
        if line.startswith("+++ b/"):
            current_file = line[6:].strip()
            continue
        elif line.startswith("+++ "):
            current_file = line[4:].strip()
            continue

        # Track diff line numbers
        hunk_match = hunk_regex.match(line)
        if hunk_match:
            try:
                current_line = int(hunk_match.group(1)) - 1
            except ValueError:
                current_line = 0
            continue

        # Only inspect added lines
        if line.startswith("+") and not line.startswith("+++"):
            current_line += 1
            code_line = line[1:]
            stripped_line = code_line.strip()

            if (
                current_file == "tests/test_prompt_privacy.py"
                and hashlib.sha256(stripped_line.encode()).hexdigest() in FIXTURE_LINE_HASHES
            ):
                continue

            for secret_name, pattern in SECRET_PATTERNS:
                match = pattern.search(code_line)
                if match:
                    raw_secret = match.group(0)
                    masked = mask_secret(raw_secret)
                    severity = "CRITICAL"
                    if secret_name == "Private Encryption Key" and not _has_private_key_material(
                        raw_lines, idx, match.end()
                    ):
                        severity = "POTENTIAL"
                    findings.append(
                        SecretFinding(
                            secret_type=secret_name,
                            file_path=current_file,
                            line_number=current_line,
                            matched_text_masked=masked,
                            raw_snippet=stripped_line,
                            severity=severity,
                        )
                    )
        elif not line.startswith("-"):
            current_line += 1

    return findings


_PRIVATE_KEY_BLOCK_RE = re.compile(
    r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----.*?"
    r"(?:-----END (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----|\Z)",
    re.DOTALL,
)


def sanitize_diff_text(diff_text: str, findings: list[SecretFinding] | None = None) -> str:
    """Redact known patterns regardless of added-line findings, once per pattern.

    Findings remain accepted for caller compatibility; context and deleted lines
    also need redaction even when no newly added secret was reported.
    """
    def redact_key_block(match: re.Match) -> str:
        # Preserve diff line prefixes/counts so excerpting cannot detach a PEM
        # body from its header or move subsequent GitHub line numbers.
        result = []
        for index, line in enumerate(match.group(0).splitlines(keepends=True)):
            prefix = ""
            if index:
                prefix = re.match(r"(?:\[L\d+\] |\[DEL\] )?[ +\-]?", line).group(0)
            ending = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
            result.append(prefix + "[REDACTED_PRIVATE_ENCRYPTION_KEY]" + ending)
        return "".join(result)

    sanitized = _PRIVATE_KEY_BLOCK_RE.sub(redact_key_block, diff_text)
    for secret_type, pattern in SECRET_PATTERNS:
        sanitized = pattern.sub(f"[REDACTED_{secret_type.upper().replace(' ', '_')}]", sanitized)
    return sanitized


# -----------------------------------------------------------------------------
# PatchPilot Wallet Shield & Anti-Abuse Controls
# -----------------------------------------------------------------------------

MAX_DIFF_CHARS = 80_000
TRUSTED_AUTHOR_ASSOCIATIONS = {"OWNER", "MEMBER", "COLLABORATOR"}


def check_pr_authorization(
    author_association: str | None,
    is_fork: bool,
    is_private: bool = False,
    allow_forks: bool = False,
) -> tuple[bool, str]:
    """Verify if a PR is authorized for automatic LLM review to protect user API token balances."""
    # Private repositories are internal and safe
    if is_private:
        return True, "Authorized (Private Repository)"

    # If repo explicitly enables external forks
    if allow_forks:
        return True, "Authorized (allow_forks enabled)"

    assoc_clean = (author_association or "NONE").upper().strip()
    if assoc_clean in TRUSTED_AUTHOR_ASSOCIATIONS:
        return True, f"Authorized (Trusted Association: {assoc_clean})"

    # External contributor on public repository / fork
    if is_fork:
        return (
            False,
            "Wallet Shield blocked automatic review: PR from external fork on public repository. "
            "A maintainer must trigger review manually via `@patchpilot review` to protect API credit.",
        )

    return (
        False,
        f"Wallet Shield blocked automatic review: Author association '{assoc_clean}' is not trusted for automatic reviews on public repository. "
        "Maintainer review command required.",
    )


class RateLimiter:
    """Simple in-memory rolling-window rate limiter for webhook PR review requests."""

    def __init__(self) -> None:
        import time
        from collections import defaultdict

        self._time = time
        self._history: dict[str, list[float]] = defaultdict(list)

    def check_and_increment(
        self,
        key: str,
        max_requests: int = 20,
        window_seconds: int = 3600,
    ) -> tuple[bool, str]:
        """Check if request count for key within window is below threshold and record event."""
        now = self._time.time()
        cutoff = now - window_seconds
        records = [ts for ts in self._history[key] if ts > cutoff]

        if len(records) >= max_requests:
            self._history[key] = records
            return False, f"Rate limit reached ({len(records)}/{max_requests} reviews per {window_seconds // 60}m). Skipping to conserve token budget."

        records.append(now)
        self._history[key] = records
        return True, "OK"

    def reset(self, key: str | None = None) -> None:
        """Reset rate limiter records."""
        if key:
            self._history.pop(key, None)
        else:
            self._history.clear()


global_rate_limiter = RateLimiter()

