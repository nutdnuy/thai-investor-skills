# Webull Thailand v0.2

Run only `scripts/review.py webull …` relative to the installed skill. Use Python 3.11+. No CSV. Never call the Webull CLI, external MCP tools or remote endpoints directly from the assistant. Do not look for keys, profiles or browser sessions. Never ask for an authorization code, redirect URL, API key, password, token or screenshot. Client credentials must stay with Webull. No orders, watchlist edits, transfers, login automation or model-made estimates.

## Choose the smallest task

| User intent | Arguments after `webull` |
|---|---|
| Synthetic example | `demo --json` |
| Example at 35 THB per dollar | `demo --usd-thb 35 --json` |
| Local Webull CLI profile readiness only | `status --json` |
| Sign in with Webull Cloud MCP once, no App Key, beta | `cloud --confirm-read --json` |
| List masked account choices from existing CLI login | `accounts --confirm-read --json` |
| Use an existing Webull CLI login for one snapshot | `live --confirm-read --json` |

For any account access require explicit consent for this read and the intended result. A demo never authorizes live access. If the user asks only to verify connection, append `--check-only` to live or cloud. That returns status only. Never retry a failed production request as a demo. If a user declines or asks for private-only results, provide the terminal command to run themselves outside the AI session. Do not execute it.

**Cloud.** One interactive OAuth browser window on the user's Mac or PC. Webull's official service at `https://api.webull.com/mcp` uses a global URL. The user must choose a single Thailand cash account, **Non-Trading** only. Request only `account:read` and require a matching callback within five minutes. The adapter rejects write scopes and unknown grants. Cancel if trading is required. Never ask for a copied URL. A fresh login is needed for a new cloud invocation. A successful browser sign-in alone does not prove data access. No token is saved by this script. Shared cloud responses may omit a region, so rely on the user's TH account selection and never claim the returned profile independently proves Thailand.

**CLI.** Require Webull's official CLI v1.1.0 binary in `~/.local/bin/webull` or `webull.exe`. For onboarding direct the owner to the [setup guide](https://github.com/nutdnuy/thai-investor-skills/blob/main/WEBULL.md). The owner runs `webull auth login --method credentials --region th --env prod` separately in a trusted terminal, never in agent tools. A new login replaces any prior profile and may require approval in the Webull app. The adapter permits only the three account reads. Webull CLI itself is trade-capable. The adapter cannot attest permissions of the underlying API key. The CLI may request 2FA renewal. Never change provider permissions to overcome an error.

For `WEBULL_SELECT_ACCOUNT`, request permission to list aliases. Have the user choose one supported `C-…` alias, then pass `--account ALIAS` with live. No real IDs. Never choose for the user. With more than one account in cloud, restart only with permission and have the user grant just one. Only CASH is supported.

## Explain the data

- Default to the summary. Show USD and THB separately with cash, securities, weights **per currency**, position count and largest individual position weight. Quote the retrieval timestamp in Thai time. Do not call it a price timestamp. No historic returns from one read.
- Add `--details` only if the user authorizes sending tickers and quantities to the model. Use `--usd-thb RATE` only for the user's explicit rate. No FX lookup, guesses or silent use of today's rates. `total` is THB, and null when USD needs conversion. A native-only summary can be complete.
- On `WEBULL_MARKET_MISMATCH` explain the broker's reported values by currency and the discrepancy. No merged valuation or individual weights. Other partial results require checking asset support, missing prices, balance fields, currency or pending settlement. Do not calculate around validation.
- A local report uses `--local-report NEW.md` in place of `--json`. Keep the report outside the repository. Do not open or upload it.

## If blocked

Missing or unverified CLI → check the pinned official executable. Login required → sign in outside chat. Wrong region/environment → stop before reading. Environment override → use a clean shell without WEBULL_* overrides. Read failure → check connection, OpenAPI permissions or 2FA in Webull. Timeout → retry only when the user asks. Cloud scope, redirect, shape or protocol mismatch → stay blocked and offer the verified CLI route. No fallback to chat credentials. Browser and local callback must be on the same computer.
