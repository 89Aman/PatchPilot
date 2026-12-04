<p align="center">
  <a href="https://patchpilot.noventra.org.in" target="_blank" rel="noopener noreferrer">
    <img src="patchpilot-brand/banners/linkedin-banner-1584x396.png" alt="PatchPilot - AI PR Reviewer" width="100%">
  </a>
</p>

<h1 align="center">PatchPilot</h1>

<p align="center">
  <strong>Automate line-accurate AI pull request reviews on GitHub using your own LLM keys or local Ollama.</strong>
</p>

<p align="center">
  <a href="https://github.com/89Aman/PatchPilot/actions/workflows/ci.yml"><img src="https://github.com/89Aman/PatchPilot/actions/workflows/ci.yml/badge.svg" alt="CI Status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-f59e0b.svg" alt="SPDX License: MIT"></a>
  <a href="https://codespaces.new/89Aman/PatchPilot"><img src="https://img.shields.io/badge/Codespaces-Open_Sandbox-24292f?logo=github" alt="Open in GitHub Codespaces"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/Python-3.12%20%7C%203.13-3776ab?logo=python&logoColor=white" alt="Python 3.12 | 3.13"></a>
</p>

<p align="center">
  <a href="https://patchpilot.noventra.org.in"><img src="https://img.shields.io/badge/Launch_App-patchpilot.noventra.org.in-f97316?style=for-the-badge&logo=googlecloud&logoColor=white" alt="Launch App"></a>
  <a href="https://patchpilot.noventra.org.in/docs"><img src="https://img.shields.io/badge/User_Guide-Documentation-0284c7?style=for-the-badge&logo=gitbook&logoColor=white" alt="User Guide"></a>
  <a href="#supported-ai-providers"><img src="https://img.shields.io/badge/BYOK-Multi--Provider-10b981?style=for-the-badge&logo=openai&logoColor=white" alt="Multi-Provider"></a>
  <a href="#privacy--security"><img src="https://img.shields.io/badge/Vault-AES--256--GCM-8b5cf6?style=for-the-badge&logo=lock&logoColor=white" alt="Security Vault"></a>
</p>

<p align="center">
  <a href="#why-patchpilot">Why PatchPilot</a> •
  <a href="#how-it-works-in-your-prs">In Your PRs</a> •
  <a href="#interactive-chat-commands">PR Commands</a> •
  <a href="#supported-ai-providers">Supported Models</a> •
  <a href="#official-free-tier-models-catalog">Free Models</a> •
  <a href="#sequential-multi-key-failover-pipeline">Multi-Key Failover</a> •
  <a href="#privacy--security">Security & Privacy</a>
</p>

---

## Why PatchPilot

PatchPilot automates pull request reviews on GitHub using your own LLM API keys or a local Ollama instance:

- **Bring Your Own Key (BYOK)**: Use keys from Google Gemini, OpenAI, Groq, xAI, OpenRouter, or a local Ollama instance and pay raw inference costs directly to your provider.
- **Sequential Multi-Key Failover**: Automatically fall back to secondary or tertiary models on rate limits (`429`), quota exhaustion (`401/402/403`), or provider errors (`5xx`).
- **Persistent Masked Key Visibility**: View configured keys and models in your vault with masked previews (`gsk_9x••••••••a81b`).
- **Line-Accurate Feedback**: Inline comments placed directly on changed lines in the unified diff.
- **One-Click Committable Fixes**: Review suggestions formatted as GitHub ```` ```suggestion ```` blocks.
- **Interactive PR Commands**: Mention `@patchpilot explain` or `@patchpilot fix` inside any review comment thread.
- **Encrypted Vault & Pre-LLM Secret Scanner**: API keys are encrypted at rest with **AES-256-GCM**, and added diff lines are scanned and redacted for leaked secrets in memory before calling any external LLM.

---

## How It Works in Your PRs

```mermaid
flowchart LR
    PR["Pull Request"] --> App["GitHub App"]
    App --> Scan["Secret Scan & Triage"]
    Scan --> Engine["AI Review Engine"]
    Engine --> Output["Scorecard & Inline Fixes"]
```

When you open a PR, PatchPilot provides:

1. **Top-Level Scorecard**: A clear summary showing review status, PR size/risk triage labels, and defect breakdown:
   - 🔴 **Bugs**: Potential null pointers, uncaught exceptions, and logical defects.
   - 🟡 **Risks**: Security gaps, performance bottlenecks, and concurrency concerns.
   - 🔵 **Nits**: Style improvements, naming clarity, and idiomatic practices.
2. **Inline Annotations**: Detailed feedback attached directly to relevant lines in the unified diff.
3. **Commit Suggestion Blocks**: Ready-to-merge patches formatted in standard GitHub suggestion blocks.

---

## Interactive Chat Commands

Have questions about a piece of code or want an alternative implementation? Mention PatchPilot in any PR review comment thread:

| Command | What it does | Example |
| :--- | :--- | :--- |
| `@patchpilot explain` | Breaks down logic, context, potential pitfalls, and edge cases | `@patchpilot explain how this token refresh logic handles expiration` |
| `@patchpilot fix` | Analyzes requested change and replies with a committable code suggestion | `@patchpilot fix handle the None case gracefully` |
| `@patchpilot review security` | Runs a targeted security audit on the PR diff | `@patchpilot review security` |
| `@patchpilot test` | Generates unit tests covering the modified functions | `@patchpilot generate tests for the fallback loop` |

> [!TIP]
> You can also use `@patchpilot-bot`, `/patchpilot`, or `/lens` as interchangeable aliases.

---

## Supported AI Providers

Plug in any of the following providers using your personal API key:

| Provider | Highlights | Recommended Models |
| :--- | :--- | :--- |
| **Google Gemini** | Free tier, low latency, large context window | `gemini-2.5-flash`, `gemini-2.5-pro` |
| **OpenAI** | General-purpose reasoning and code synthesis | `gpt-4o`, `gpt-4o-mini`, `o3-mini` |
| **Groq Cloud** | High-throughput inference (~500+ tokens/sec) | `llama-3.3-70b-versatile`, `qwen-2.5-coder-32b` |
| **OpenRouter** | Access Claude 3.7 Sonnet, DeepSeek R1, and 100+ models | `deepseek/deepseek-r1:free`, `meta-llama/llama-3.3-70b-instruct:free` |
| **xAI Grok** | Code comprehension and reasoning | `grok-2-1212`, `grok-beta` |
| **Ollama (Self-Hosted)** | Private, offline execution on local hardware | `qwen2.5-coder:14b`, `deepseek-r1:14b` |

---

### Official Free-Tier Models Catalog

Zero-cost automated PR reviews using free-tier quotas and dashboard presets:

| Provider | Model Identifier | Free Quota / Rate Limits | API Key Source |
| :--- | :--- | :--- | :--- |
| **Google AI Studio** | `gemini-2.5-flash` | 15 RPM, 1,000,000 TPM, 1,500 RPD | [Google AI Studio](https://aistudio.google.com/app/apikey) |
| **Google AI Studio** | `gemini-2.5-pro` | Deep reasoning, 2M context window | [Google AI Studio](https://aistudio.google.com/app/apikey) |
| **Groq Cloud** | `llama-3.3-70b-versatile` | 30 RPM, 6,000 TPM, ~300+ tok/s | [Groq Console](https://console.groq.com/keys) |
| **Groq Cloud** | `qwen-2.5-coder-32b` | Code-focused model | [Groq Console](https://console.groq.com/keys) |
| **OpenRouter** | `deepseek/deepseek-r1:free` | Free community reasoning tier | [OpenRouter](https://openrouter.ai/keys) |
| **OpenRouter** | `meta-llama/llama-3.3-70b-instruct:free` | Open-weight instruction model | [OpenRouter](https://openrouter.ai/keys) |
| **Ollama** | `qwen2.5-coder:14b` | Unlimited local self-hosted | [Ollama Download](https://ollama.com) |

---

### Sequential Multi-Key Failover Pipeline

Automatic fallback across configured providers:

1. **Persistent Key Visibility**: View saved keys via masked previews (`gsk_9x••••••••a81b` or `ol••••••••` for local endpoints). Plaintext secrets are never stored unencrypted.
2. **Automatic Sequential Failover**: When the primary provider hits HTTP `401`, `402` (free quota exhausted), `403`, `404`, `429` (rate limit), `500/502/503/529`, or a network timeout, PatchPilot tries secondary and tertiary fallbacks in order.
3. **Sanitized PR Alerts**: When a fallback is used, the PR summary card notes the failover event (e.g. `⚡ Failover Alert: Primary LLM returned Rate limit exceeded (429). Review successfully completed via fallback: Groq (llama-3.3-70b-versatile)`) without exposing raw request URLs or credentials.
4. **1-Click Promote-to-Primary**: Swap any fallback to primary in the dashboard; the previous primary moves to the fallback list.

---

## Privacy & Security

Security and data handling:

- **AES-256-GCM Encryption**: Credentials are encrypted at rest using individual 12-byte initialization vectors (nonces) and a 256-bit master key.
- **Zero Plaintext Exposure**: Plaintext API keys are never stored in databases, rendered back to browsers, or written to server logs.
- **Strict Per-User Isolation**: Vault configurations are bound to your authenticated GitHub account. No other user or repository can access your credentials.
- **Ephemeral Diff Processing**: Source code is never used to train models. Diffs are processed in memory during review generation.

---

## Help, Brand Assets & Documentation

- 🌐 **Live Web Application**: [https://patchpilot.noventra.org.in](https://patchpilot.noventra.org.in)
- 📖 **Interactive User Guide**: [https://patchpilot.noventra.org.in/docs](https://patchpilot.noventra.org.in/docs)
- 🎨 **Brand Assets**: [`patchpilot-brand/`](patchpilot-brand/)
- 🤝 **Contributing Guide**: [`CONTRIBUTING.md`](CONTRIBUTING.md)
- 📋 **Changelog**: [`CHANGELOG.md`](CHANGELOG.md)
- 🐛 **Issue Tracker**: [GitHub Issues](https://github.com/89Aman/PatchPilot/issues)

---

## License

Licensed under the **[MIT License](LICENSE)**.
