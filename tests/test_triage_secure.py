"""Unit tests for PatchPilot Triage and PatchPilot Secure engines."""

from __future__ import annotations

import httpx
import pytest
from app.github_auth import apply_pr_labels, build_review_summary_card
from app.security import mask_secret, sanitize_diff_text, scan_diff_for_secrets
from app.triage import compute_pr_triage, compute_size_tier


# -----------------------------------------------------------------------------
# 1. PatchPilot Secure (Secret Scanner & Diff Sanitizer) Tests
# -----------------------------------------------------------------------------

def test_mask_secret():
    """Verify masking utility conceals secret bodies while retaining small hints."""
    raw = "AKIAIOSFODNN7EXAMPLE"
    masked = mask_secret(raw)
    assert "AKIA" in masked
    assert "LE" in masked
    assert "*" in masked
    assert len(masked) == len(raw)

    short_secret = "12345"
    assert mask_secret(short_secret) == "*****"


def test_secret_scanner_detection():
    """Verify scanner flags AWS, GitHub, OpenAI, and Private Keys in diff additions."""
    diff_with_secrets = """diff --git a/app/config.py b/app/config.py
--- a/app/config.py
+++ b/app/config.py
@@ -10,3 +10,8 @@
+AWS_KEY = "AKIA1234567890ABCDEF"
+GITHUB_TOKEN = "ghp_abcdefghijklmnopqrstuvwxyz1234567890"
+OPENAI_KEY = "sk-proj-1234567890abcdefghijklmnopqrstuvwxyz12"
+KEY = "-----BEGIN RSA PRIVATE KEY-----"
-OLD_KEY = "none"
"""
    findings = scan_diff_for_secrets(diff_with_secrets)
    assert len(findings) == 4

    types = {f.secret_type for f in findings}
    assert "AWS Access Key ID" in types
    assert "GitHub Personal Access Token" in types
    assert "OpenAI API Key" in types
    assert "Private Encryption Key" in types

    for f in findings:
        assert f.file_path == "app/config.py"
        assert f.severity == ("POTENTIAL" if f.secret_type == "Private Encryption Key" else "CRITICAL")
        assert "*" in f.matched_text_masked


def test_security_module_diff_does_not_self_trigger_scanner():
    """Ensure app/security.py contains no literal fixture secrets that trigger self-scans."""
    from pathlib import Path

    lines = Path("app/security.py").read_text(encoding="utf-8").splitlines()
    diff = (
        "diff --git a/app/security.py b/app/security.py\n"
        "--- /dev/null\n"
        "+++ b/app/security.py\n"
        f"@@ -0,0 +1,{len(lines)} @@\n"
        + "\n".join(f"+{line}" for line in lines)
    )
    assert scan_diff_for_secrets(diff) == []


def test_prompt_privacy_exemption_only_allows_synthetic_fixtures():
    """Verify tests/test_prompt_privacy.py stays clean while real RSA keys in that path still fail."""
    from pathlib import Path

    privacy_lines = Path("tests/test_prompt_privacy.py").read_text(encoding="utf-8").splitlines()
    privacy_diff = (
        "diff --git a/tests/test_prompt_privacy.py b/tests/test_prompt_privacy.py\n"
        "--- /dev/null\n"
        "+++ b/tests/test_prompt_privacy.py\n"
        f"@@ -0,0 +1,{len(privacy_lines)} @@\n"
        + "\n".join(f"+{line}" for line in privacy_lines)
    )
    assert scan_diff_for_secrets(privacy_diff) == []

    pem_header = "-----BEGIN " + "RSA PRIVATE KEY-----"
    pem_footer = "-----END " + "RSA PRIVATE KEY-----"
    pem_body = "MIIBOgIBAAJBAKj34GkxFhD90vcNLYLInFEX6Ppy1tPf9Cnzj4p4WGeKLs1Pt8Qu"
    leaked_in_test_diff = (
        "+++ b/tests/test_prompt_privacy.py\n"
        "@@ -1,0 +1,4 @@\n"
        f"+{pem_header}\n"
        f"+{pem_body}\n"
        f"+{pem_body}\n"
        f"+{pem_footer}\n"
    )
    findings = scan_diff_for_secrets(leaked_in_test_diff)
    assert len(findings) == 1
    assert findings[0].secret_type == "Private Encryption Key"
    assert findings[0].severity == "CRITICAL"


@pytest.mark.parametrize("fmt", ["multiline", "single_line", "concatenated"])
def test_complete_private_key_is_critical_and_blocks_review(fmt):
    """Complete PEM blocks must remain CRITICAL and BLOCK, unlike standalone headers."""
    from app.review_format import finalize_review, render_review

    pem_header = "-----BEGIN " + "RSA PRIVATE KEY-----"
    pem_footer = "-----END " + "RSA PRIVATE KEY-----"
    pem_body = "MIIBOgIBAAJBAKj34GkxFhD90vcNLYLInFEX6Ppy1tPf9Cnzj4p4WGeKLs1Pt8Qu"
    if fmt == "single_line":
        added = f'+PRIVATE_KEY = "{pem_header}\\n{pem_body}\\n{pem_footer}"\n'
    elif fmt == "concatenated":
        added = f'+    "{pem_header}\\n"\n+    "{pem_body}\\n"\n+    "{pem_footer}\\n"\n'
    else:
        added = f"+{pem_header}\n+{pem_body}\n+{pem_footer}\n"
    diff = f"+++ b/app/key.pem\n@@ -0,0 +1,3 @@\n{added}"
    findings = scan_diff_for_secrets(diff)
    assert len(findings) == 1
    assert findings[0].severity == "CRITICAL"

    review = finalize_review({
        "verdict": "PASS",
        "summary": "Added key configuration.",
        "findings": [{
            "file": findings[0].file_path,
            "line": findings[0].line_number,
            "severity": "bug",
            "title": f"Secret Leak Detected: {findings[0].secret_type}",
            "source": "scanner",
            "confidence": findings[0].severity,
            "explanation": "Rotate exposed key immediately.",
        }],
    })
    assert review["verdict"] == "BLOCK"
    assert review["findings"][0]["severity"] == "bug"
    assert "Rotate exposed key immediately." in review["findings"][0]["explanation"]
    rendered = render_review({**review, "commit_sha": "abcdef123456"})
    assert "`BLOCK`" in rendered
    assert "Potential private-key pattern" not in rendered


def test_secret_scanner_ignores_placeholders():
    """Verify scanner ignores common placeholder/dummy strings."""
    diff_with_dummy = """diff --git a/docs/README.md b/docs/README.md
--- a/docs/README.md
+++ b/docs/README.md
@@ -1,3 +1,3 @@
+# Example config
+export OPENAI_API_KEY="your_api_key_here"
+export AWS_KEY="dummy_key_example"
"""
    findings = scan_diff_for_secrets(diff_with_dummy)
    assert len(findings) == 0


# Built at runtime so this file holds no literal key for the self-scan or for secret scanners.
ANTHROPIC_KEY = "sk-ant-" + "api03-" + "AbCdEfGhIjKlMnOpQrStUvWxYz0123456789_-AbCdEfGh"
STRIPE_LIVE_KEY = "sk_" + "live_" + "51AbCdEfGhIjKlMnOpQrStUv0123"


def _diff(*lines: str) -> str:
    body = "\n".join(lines)
    return f"diff --git a/app/keys.py b/app/keys.py\n--- a/app/keys.py\n+++ b/app/keys.py\n@@ -1,2 +1,2 @@\n{body}\n"


@pytest.mark.parametrize(
    ("key", "secret_type", "redaction"),
    [
        (ANTHROPIC_KEY, "Anthropic API Key", "[REDACTED_ANTHROPIC_API_KEY]"),
        (STRIPE_LIVE_KEY, "Stripe Live Secret Key", "[REDACTED_STRIPE_LIVE_SECRET_KEY]"),
    ],
)
def test_new_key_formats_on_added_lines_are_found_once_and_redacted(key, secret_type, redaction):
    diff = _diff(f'+API_KEY = "{key}"')
    findings = scan_diff_for_secrets(diff)
    assert [f.secret_type for f in findings] == [secret_type]
    assert key not in findings[0].matched_text_masked and "*" in findings[0].matched_text_masked
    sanitized = sanitize_diff_text(diff, findings)
    assert key not in sanitized
    assert redaction in sanitized


@pytest.mark.parametrize("key", [ANTHROPIC_KEY, STRIPE_LIVE_KEY])
def test_new_key_formats_on_removed_lines_are_not_findings_but_are_redacted(key):
    diff = _diff(f'-API_KEY = "{key}"', '+API_KEY = os.environ["API_KEY"]')
    assert scan_diff_for_secrets(diff) == []
    assert key not in sanitize_diff_text(diff)


def test_anthropic_key_is_not_also_reported_as_openai():
    findings = scan_diff_for_secrets(_diff(f'+KEY = "{ANTHROPIC_KEY}"'))
    assert "OpenAI API Key" not in {f.secret_type for f in findings}
    openai = "sk-" + "proj-" + "1234567890abcdefghijklmnopqrstuvwxyz12"
    assert [f.secret_type for f in scan_diff_for_secrets(_diff(f'+KEY = "{openai}"'))] == ["OpenAI API Key"]


def test_stripe_test_keys_and_short_lookalikes_are_not_flagged():
    diff = _diff('+STRIPE = "sk_' + 'test_51AbCdEfGhIjKlMnOpQrStUv0123"', '+NOTE = "sk_live_short"')
    assert scan_diff_for_secrets(diff) == []


def test_diff_sanitizer():
    """Verify that sensitive secrets are sanitized before external model transmission."""
    diff_text = 'KEY = "AKIA1234567890ABCDEF"'
    findings = scan_diff_for_secrets("+++ b/file.py\n+KEY = \"AKIA1234567890ABCDEF\"")
    assert len(findings) == 1

    sanitized = sanitize_diff_text(diff_text, findings)
    assert "AKIA1234567890ABCDEF" not in sanitized
    assert "[REDACTED_AWS_ACCESS_KEY_ID]" in sanitized


# -----------------------------------------------------------------------------
# 2. PatchPilot Triage Tests
# -----------------------------------------------------------------------------

def test_triage_size_tiers():
    """Verify standard GitHub PR sizing tiers."""
    assert compute_size_tier(25) == "size:XS"
    assert compute_size_tier(150) == "size:S"
    assert compute_size_tier(350) == "size:M"
    assert compute_size_tier(800) == "size:L"
    assert compute_size_tier(1500) == "size:XL"


def test_triage_risk_low_docs():
    """Verify documentation-only changes receive low risk assessment."""
    triage = compute_pr_triage(
        files_changed=["README.md", "docs/architecture.md"],
        additions=20,
        deletions=5,
        has_secret_findings=False,
    )
    assert triage.size_tier == "size:XS"
    assert triage.risk_level == "risk:low"
    assert triage.risk_score <= 20
    assert "size:XS" in triage.labels
    assert "risk:low" in triage.labels


def test_triage_risk_high_security():
    """Verify changes to auth/crypto and database paths elevate risk level."""
    triage = compute_pr_triage(
        files_changed=["app/crypto.py", "app/auth.py", "alembic/versions/001_init.py"],
        additions=180,
        deletions=40,
        has_secret_findings=False,
    )
    assert triage.size_tier == "size:M"
    assert triage.risk_level in ("risk:high", "risk:critical")
    assert "Auth & Cryptography" in triage.impact_areas
    assert "Database & Migrations" in triage.impact_areas


def test_triage_secret_leak_escalation():
    """Verify secret findings immediately escalate triage to critical with alert label."""
    triage = compute_pr_triage(
        files_changed=["app/main.py"],
        additions=10,
        deletions=2,
        has_secret_findings=True,
    )
    assert triage.risk_level == "risk:critical"
    assert triage.risk_score >= 95
    assert "security:alert" in triage.labels


# -----------------------------------------------------------------------------
# 3. Label Dispatcher & Summary Card Tests
# -----------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_apply_pr_labels_api(monkeypatch):
    """Verify apply_pr_labels formats payload and handles GitHub API response."""
    captured = {}

    async def mock_post(url, headers=None, json=None):
        captured["url"] = url
        captured["json"] = json
        return httpx.Response(200, json=[{"name": "size:S"}, {"name": "risk:low"}])

    async with httpx.AsyncClient() as client:
        monkeypatch.setattr(client, "post", mock_post)
        labels = await apply_pr_labels(
            token="ghp_test",
            repo_full_name="89Aman/PatchPilot",
            pr_number=42,
            labels=["size:S", "risk:low"],
            client=client,
        )
        assert labels == ["size:S", "risk:low"]
        assert captured["url"] == "https://api.github.com/repos/89Aman/PatchPilot/issues/42/labels"
        assert captured["json"] == {"labels": ["size:S", "risk:low"]}


def test_build_review_summary_card_with_triage_and_security():
    """Verify review summary card renders triage metrics and secret alerts without emojis."""
    card = build_review_summary_card(
        verdict="PASS",
        commit_sha="abcdef123456",
        summary="Clean refactoring.",
        bug_count=0,
        risk_count=1,
        nit_count=2,
        triage_summary="**PatchPilot Triage**: `size:S` • `risk:low`",
        secret_alerts_count=0,
    )
    assert "PatchPilot AI PR Review" in card
    assert "Triage & Impact" in card
    assert "`size:S`" in card
    assert "0 scanner alerts" in card
    assert "Clean (0 exposed keys)" not in card

    # Test alert status when secrets detected
    card_alert = build_review_summary_card(
        verdict="BLOCK",
        commit_sha="abcdef123456",
        summary="Blocked due to credentials.",
        bug_count=1,
        risk_count=0,
        nit_count=0,
        secret_alerts_count=1,
    )
    assert "1 scanner alerts" in card_alert
    assert "`BLOCK`" in card_alert
