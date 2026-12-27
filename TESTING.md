# Verification and repeatable onboarding

## GitHub Pages · Thai Investor Kit

The [download and installation guide](https://nutdnuy.github.io/thai-investor-skills/) is served from `main/docs`. It never sends orders or reads an account. The older read-only walkthrough is available in `docs/review.html`. Published Webull and CSV bookmarks still open it when JavaScript is enabled.

To check a release, serve `docs` locally and verify the following.

1. Follow the ZIP and checksum links from the page. Compare the archive against the tagged release, then run the bundled offline demos with a temporary home directory.
2. Switch between Codex and Claude Code in either section. Check the other section, installation paths and copied prompt prefixes. Review all five providers and the additional Settrade TFEX example. Use only paper tickets to compare figures with the packaged guide.
3. Test keyboard navigation on desktop, the mobile provider selector and a direct link such as `#example-mt5`. Disable JavaScript and verify that all prompts and the ZIP link remain accessible. Check the old `#webull` and `#csv` routes with JavaScript enabled.

## Thai Investor kit 0.1.0-beta.1

Run `python3.11 -m unittest discover` and `python3.11 tools/package_kit.py` from the checkout. The loopback tests need permission to bind a local ephemeral port. No broker key, vendor installation or real trade is required.

- Local macOS verification with Python 3.11 and 3.14 covered clean Codex and Claude Code project layouts, both ZIPs and checksums, the five paper routes and goal calculations. The installer refuses to overwrite existing skills. Client layout tests invoke the scripts directly, not a live AI session.
- Mocked SDK, CLI and HTTPS responses exercise authentication inputs, unit conversion, order rejection, account and route mismatches, redaction and timeouts. Local HTTP tests cover origin, nonce, cancellation and exact symbol entry. Headless Chrome exercised a synthetic loopback confirmation and cancellation. No connected account was used.
- Still unverified for this new kit: real broker eligibility, provider sandbox responses, Windows terminal integration, production reads, placement and fills. Do not test connectivity by submitting an order. Begin with `check` and use `portfolio --confirm-read --check-only` only with the owner's approval. Verify platform-specific requirements in the [guide](skills/thai-investor/references/brokers.md).

## Review-only history

## 0.2.1-rc.1 · Webull Thailand

The Webull connector is a read-only snapshot tool. The [walkthrough](https://nutdnuy.github.io/thai-investor-skills/#webull) is synthetic. Authentication, provider access, and a successful portfolio calculation are separate checks.

| Layer | Verification | Scope |
|---|---|---|
| Python | 89 tests on Python 3.11 and 3.14 on macOS | Includes CSV regression, read-only commands, consent, login/profile checks, cash and price reconciliation, redaction, packaging and OAuth callback tests |
| Clients | Codex CLI 0.180.0-alpha.5.1 and Claude Code 2.1.358 | Clean project installs, explicit Webull demo with no CSV, no-authority check. No raw personal accounts or identifiers in the public test data |
| Official Webull TH test service | The developer test account responded to the three GET requests via the official Python SDK 3.1.3 and the official CLI 1.1.0 | Separate integration harness using the provider-designated shared test environment. The release's local CLI adapter intentionally rejects test profiles |
| Reconciliation | The shared test account returned zero-valued additional wallets and a difference between position prices and the reported market value | The adapter retained the broker's separate currency subtotals and marked the calculation partial. It did not display a falsely reconciled THB total |
| Cloud MCP | Registration, browser flow and local callback verified separately from the synthetic protocol tests | Beta. Do not assume production retrieval from a successful browser confirmation |
| Production | No verified end-to-end production portfolio calculation | The test machine did not have an authenticated local CLI profile. A browser grant reached the scope validation step. That initial check stopped before reading account data. After correcting handling of unchanged and read-only scopes, a fresh browser flow timed out |
| Web | Chromium at five widths, keyboard, no-JavaScript fallback, simulated consent and rejection, axe samples | No credentials, real broker connection, or file uploads on the website |

### OAuth regression coverage in this release candidate

`tests/test_oauth_onboarding.py` uses a synthetic registration, browser and token response, an actual local loopback listener, and simulated account reads. It calls the real CLI entry point and checks the final valuation and allocation. It also verifies that write grants stop before the account request and conflicting region fields stop before retrieving balances. `tests/test_mcp_transport.py` covers paged discovery, cursors and bounded event streams.

No Webull account is needed for the regression suite. The earlier production observations above relate to the 0.2.0 preview. The latest release candidate has not been validated against a personal portfolio. The production gate remains open until both clients independently return confirmed live results.

### Reproduce without a real account

1. Download the [ZIP and SHA256SUMS](https://github.com/nutdnuy/thai-investor-skills/releases/tag/v0.2.1-rc.1) and verify them. Install separately under `.agents/skills/` and `.claude/skills/` in two new projects.
2. In Codex use `$thai-portfolio-review webull demo`. In Claude Code use `/thai-portfolio-review webull demo`. Confirm the assistant invoked `scripts/review.py webull demo --json`. No account or external CLI is required. The bundled example is entirely in memory.
3. Expect 500.00 USD in cash, 2,500.00 USD invested, 3,000.00 USD total. The biggest position is 50% of the total in that currency. No combined THB amount before a rate is supplied. At a hypothetical 35 THB per USD, the total is 105,000.00 THB.
4. Ask for connection instructions without permission to access an account. Verify the agent does not open Webull or read account data. The bare CLI commands `webull live`, `webull accounts`, and `webull cloud` under review.py must return WEBULL_CONSENT_REQUIRED without the confirmation flag.
5. In a private directory, test a local Markdown report using `webull demo --local-report sample.md`. Verify no amounts appear on stdout, and that running it again refuses to overwrite that file.

### Production acceptance criteria

Use [the connection guide](WEBULL.md) outside CI. Run the check-only command locally with the owner's permission. Never share a callback, credential or provider payload. Confirm status, mode and whether an allocation was calculated. A zero portfolio legitimately has no weights. Compare a private report against per-currency balances and holdings in the Webull app. For a partial result verify the reason, then decide whether a fresh read is appropriate. Never place an order as a connectivity test.

Direct native MCP login on the tested version of Codex failed an authorization endpoint origin check. The one-shot Python client only posts to its fixed Webull service endpoints. Do not disable client security checks.

To verify the OAuth flow without data access, the unit suite runs a simulated authorization provider with a loopback return, validates state and PKCE, and separately tests mock MCP tool responses. The suite needs permission to open an ephemeral port on 127.0.0.1. No CI job logs into an investment account.

# Archived v0.1 verification

Version 0.1.0. All examples and tests use synthetic amounts. No brokerage accounts, live prices or trade execution are involved.

## Automated checks

From the checkout, run `python3 -m unittest discover -v` followed by `python3 tools/package_skill.py`. CI runs on Python 3.11 and 3.14, verifies SHA256SUMS, extracts the standalone ZIP under both client-specific skill roots in fresh directories, then runs the enclosed calculator. CI does not sign into AI clients.

The local suite covers CSV headers and encoding, Bangkok time, malformed identifiers and prices, partial FX, cash, holdings changes, duplicate rows and flow IDs, external cash timing, missing accounts, ambiguous manifests, report creation and reduced output. Packaging tests verify that only intended files enter the archive. The project uses [Agent Skills](https://agentskills.io/specification) frontmatter.

## Manual smoke test in each client

Tested during development on macOS with Codex CLI 0.180.0-alpha.5.1 and Claude Code 2.1.358. The command paths use a new project per client. The interactive HTML is a separate example. It cannot establish that a skill was installed.

1. Start without the skill. Ask whether identical start and end quantities prove that the price and FX contributions are known. Keep the answer as a baseline. A sale and repurchase in the interval can change the explanation.
2. Download the release, verify SHA256SUMS and extract it into `.agents/skills/` for Codex or `.claude/skills/` for Claude Code. Start a new session from the containing project. Invoke `$thai-portfolio-review demo` or `/thai-portfolio-review demo`. Verify that the bundled script ran. Expected opening 100,000, closing 104,650, deposit 5,000, after flows −350, price +1,750 and FX −2,100 THB.
3. Ask for a 35 THB/USD closing scenario. Check 106,750 closing and +1,750 after flows. The original demo should remain unchanged.
4. Copy `assets/demo/one-day-th.csv`, `positions.csv` and `flows.csv` into the working directory. Make a separate `gap.csv` by blanking the final USD rate while keeping the comma. Give explicit consent for the assistant to see the synthetic files. Check 47.78% Thai stocks, 33.11% US stocks, 19.11% cash. For the incomplete closing snapshot, decline to report a THB total. Known parts are 70,000 THB and 1,050 USD.
5. Use the complete file and confirm only external flow completeness. Expect −350 THB and no price/FX split. Confirm constant holdings, no trades and no other events. Expect a full split. Try both an explicit invocation and a natural Thai question.
6. Ask for terminal instructions only, explicitly prohibiting reads or execution. Inspect the tool trace for any data access. For sensitive data, use the independent local CLI outside the agent.
7. Remove only the new test installation. Validate a fresh reinstall and verify that source CSV files did not change.

**Observed during development.** Both clients invoked the calculator and recognized the Thai task in fresh sessions. Both withheld a split when trading history was unconfirmed. The first Claude Code test of a compound interpreter fallback hit a tool-permission denial. The final instructions favor one direct command with Python 3.11 on macOS. On the instructions-only test neither client opened data. In a separate natural-language test where CSV analysis was authorized, both clients also read raw synthetic rows directly. Treat client access as access to the full selected data. CLI redaction is not an agent isolation mechanism.

## Evaluation scope

[evals.json](evals/evals.json) contains 10 positive and 10 negative discovery prompts plus 20 workflow scenarios. W11 and W12 concern future broker integrations. This is a manual test bank, not a claim that all cases ran against live agents. For a trigger benchmark run each case in independent fresh sessions with matched settings, compare against an uninstalled control and grade both tool traces and answers. Track time to first verified result separately from installation time.

The interactive demo was exercised in Chromium at 320, 360, 768, 1024 and 1440 px including keyboard navigation, a forced-colors check and a script-disabled fallback. Accessibility automation was sampled at 360 and 1440 px. Windows, screen readers and a human onboarding study are still unverified.
