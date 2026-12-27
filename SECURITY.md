# Data and security

## Opt-in Thai Investor kit

The `thai-investor` beta can place financial orders. The original `thai-portfolio-review` ZIP does not include it. See [configuration and recovery](skills/thai-investor/references/brokers.md).

- The kit defaults to local simulation. `check` examines only local readiness. `portfolio --confirm-read` contacts a provider, even with `--check-only`. Use the minimum scope needed and keep trading disabled until needed. Never grant withdrawal or transfer rights.
- `~/.thai-investor/journey.db` is an unencrypted SQLite file shared by this OS user across clients and projects. It contains the provider choice, goals, checkpoints, order details, pseudonymous account references and outcomes. POSIX requests mode 0700 for the directory and 0600 for the file. Use private Windows ACLs, protect backups and remove the folder separately when no longer needed. Do not sync the database or store it in a project.
- Keep keys outside prompts, files in Git, logs and command arguments. Environment variables are visible to the process and can be accessible to other tools. Webull's CLI uses local credentials and account IDs in process arguments. Settrade's SDK runs in a disposable home, checks its version and may contact a time server. MT5 may start the last local terminal. Verify that it is logged into the intended account.
- `preview` stores an expiring ticket. `submit` validates route, account binding and amount again. Remote submission requires an environment opt-in and a per-ticket limit. These are not daily exposure controls. A loopback page displays that ticket for up to two minutes. Only a matching form POST with the typed symbol, nonce and expected origin can approve it. The browser may retain the URL. The program never sends the approval URL to stdout. Decline unexpected prompts.
- Never authorize unattended trading. An agent with arbitrary shell, code-edit or browser privileges can bypass application-level controls. Use a trusted, restricted client or submit from a separate private terminal. Keep independent limits at the broker. Approval does not verify available cash, margin, pricing, suitability, or execution.
- The wrapper does not retry an uncertain order. Vendor software controls its own authentication and transport, including possible Webull reauthentication after an invalid token. Check broker history after any interruption. The journal blocks remote submissions while a result is uncertain. Record the verified outcome before proceeding. An acknowledged order can still be open, rejected later or partially filled.

## Review-only releases

This policy covers the 0.2 release line of [Thai Investor Skills](README.en.md). The [Thai guide](README.md), [Webull instructions](WEBULL.md) and [test record](TESTING.md) describe setup and verification. Real-account access remains unverified. A completed sign-in alone does not demonstrate that a portfolio was retrieved.

## Choose what to disclose

| Command | Data accessed | Output |
|---|---|---|
| `doctor`, `demo`, `webull demo` | Local installation or synthetic data | Installation status or example figures |
| `inspect`, `snapshot`, `compare` | Local files you specify | Headers, portfolio values or a comparison |
| `webull status` | Local Webull executable and profile metadata | Configuration status only |
| `webull accounts` | Real account list via Webull CLI | Stable aliases and eligibility flags |
| `webull cloud`, `webull live` | Real account list, balance and positions | Aggregates by currency by default |

Only the last two rows contact Webull. Each requires `--confirm-read`. An assistant should obtain your permission for one read and the intended disclosure first. A program that can run arbitrary commands can supply this flag without consulting you.

- **Keep figures off screen.** For a Webull snapshot, `--check-only` still retrieves and processes the data. It returns status, warnings and check metadata without monetary or position details. For a local CLI configuration check without broker access, use `webull status`.
- **Keep figures out of chat.** Run the calculator yourself outside any AI session. Replace `--json` with `--local-report` and a fresh `.md` path in a private, non-synced folder outside the repository. Omit `--check-only`. The file contains sensitive values. The writer refuses to overwrite an existing file and requests owner-only permissions on POSIX. Only the save status prints on success. Networked Webull reads still contact the provider.
- **Limit detail.** Webull summaries include amounts, counts and percentages. `--details` also reveals symbols, quantities and prices. CLI account aliases can be linked across reads. For CSV reports, `--summary-only` omits aliases and row evidence but still exposes financial data. Even headers can contain private information.

## Webull authorization

**Cloud MCP beta.** The wrapper opens a browser on the same computer and requests exactly `account:read` using OAuth with PKCE. No App Key or App Secret is needed. Choose a single Thailand cash account and **Non-Trading** on Webull's page. Cancel if trading access is required. Webull uses a global service and may omit the region in its response. Confirm the account yourself. The wrapper accepts the callback on local loopback for up to five minutes and keeps tokens in memory for that run. A browser session or provider-side authorization may remain afterward. Review and revoke grants through Webull when appropriate. See [Webull Cloud permissions](https://developer.webull.co.th/apis/docs/ai-friendly-resources/mcp/).

Cloud accepts a returned scope only if it includes account:read and no rights beyond known read scopes. If the token response omits the scope, only the requested scope is assumed under [RFC 6749 §5.1](https://www.rfc-editor.org/rfc/rfc6749#section-5.1). An empty or unknown scope is rejected. The three-tool allowlist applies independently.

**Local CLI.** The adapter verifies the executable against pinned [official v1.1.0](https://github.com/webull-inc/webull-openapi-cli/releases/tag/v1.1.0) hashes and checks for a Thailand production profile (`th`, `prod`). It rejects `WEBULL_*` environment overrides. The CLI requires an account ID in its subprocess arguments. Process inspection by other local software may reveal it. Use a trusted workstation. Configure the [vendor CLI](https://developer.webull.co.th/apis/docs/ai-friendly-resources/cli/) outside chat on a trusted computer. The CLI manages its own credentials and may retain them in the operating system keychain. Its trading capabilities and the underlying key's permissions extend beyond what the wrapper can verify. Never grant an agent unrestricted access to this CLI or your credential store.

Both adapters restrict account operations to listing accounts, reading a balance and reading positions. They support only one cash account per snapshot. The wrapper exposes no order, watchlist update, transfer or withdrawal command. It cannot constrain another tool, an agent's shell, or a separately installed MCP connection.

## Protect your files and access

- Keep real statements, reports, account numbers, identity documents, credentials, callback URLs, screenshots and logs out of Git, CI, chats and issues. Never send a model a password, API key, token, OTP or authorization code. Ignore rules and input validation cannot identify all sensitive data.
- Start with synthetic data in a fresh project. Check file and tool permissions. The host may read raw files, send output to a model provider or keep conversation history. For sensitive files, use the [private local workflow](skills/thai-portfolio-review/references/privacy.md). Review backup, sync and shell-history settings independently.
- Inspect releases and compare the ZIP with the matching SHA256SUMS before upgrading. A matching checksum from the same source alone cannot authenticate the publisher. Removing the skill leaves broker grants, vendor credentials, chat history and saved reports under their respective controls.

## Report a problem

Revoke exposed credentials or grants directly with the provider. Use [GitHub private vulnerability reporting](https://github.com/nutdnuy/thai-investor-skills/security/advisories/new) when enabled. If unavailable, request a private contact with a generic issue title and no sensitive details. Share the version, platform, redacted error code and a synthetic reproduction privately. Never post account data, secrets or exploit steps publicly.
