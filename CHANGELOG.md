# Changes

## [Thai Investor Kit 0.1.0-beta.1](https://github.com/nutdnuy/thai-investor-skills/releases/tag/kit-v0.1.0-beta.1) · 2026-12-27

- Added a separate `thai-investor` skill, guided project install, savings plan, checkpoints, broker reads, paper trades and order journal. Kept the existing review-only skill and ZIP unchanged.
- Added limited, opt-in order adapters for Webull Thailand, Settrade, Bitkub, InnovestX Digital Assets and MetaTrader 5. Remote tickets require an account binding, per-order ceiling and local browser approval. Uncertain submissions block additional orders pending reconciliation.
- Added reproducible two-skill packaging, offline provider contract tests and installation checks. Live execution remains unverified.

## 0.2.1-rc.1

- Consistent read-only scope validation at registration and grant time. Still requests only account:read and rejects write or unknown scopes.
- Check an optional callback issuer and require a single cash account with no conflicting region markers. Accept tools declaring no parameters only after that account check.
- Handle multi-line server-sent events and paged tool discovery. Detect incomplete responses and repeated cursors.
- Add a sanitized error stage, plus offline tests covering OAuth, MCP transport and portfolio calculations. Production verification in both clients is still pending.

## 0.2.0

- Added a separate offline `webull demo` for a synthetic 3,000 USD portfolio. An optional `--usd-thb 35` scenario gives 105,000 THB. The original cash-flow demo remains available as `demo`.
- Added two optional [Webull Thailand snapshot routes](WEBULL.md) for one cash account. Cloud MCP beta requests `account:read` via browser OAuth with PKCE and requires Non-Trading access. The wrapper keeps no persistent Cloud tokens. The local route requires the official Webull CLI v1.1.0 with a Thailand production profile.
- Restricted broker operations to account listing, balance and positions. Each account request needs `--confirm-read`. The vendor CLI itself can trade. Real-account reads remain unverified. See [testing scope](TESTING.md) and [security](SECURITY.md).
- Added local CLI readiness checks, account aliases, per-currency cash and allocation summaries, optional position details and checks against broker-reported values. A combined THB total requires a user-supplied rate when converting USD.
- Added `--check-only` to suppress financial details after reading a snapshot and `--local-report` for a new private Markdown file. These options are mutually exclusive.
- Updated the [interactive guide](https://nutdnuy.github.io/thai-investor-skills/), [Thai README](README.md), [English README](README.en.md), packaged skill and automated checks for both demos.

## 0.1.0

- One portable skill for Codex and Claude Code, with Thai and English prompts.
- An offline synthetic portfolio demo, interactive USD/THB scenarios and a two-path attribution counterexample.
- Thai and English CSV templates, header inspection, one-time allocation snapshots, two-time reconciliation and explicit cash-flow completeness checks.
- Private Markdown reports and JSON with logical input references, warnings and reduced-output options.
- A package builder with a fixed file list, a SHA256 manifest and automated Python/ZIP tests.

This release supports unleveraged shares and cash in THB or USD with external cash flows in THB. No live broker access.
