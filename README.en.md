# Thai Investor Skills

## Thai Investor kit · 0.1.0-beta.1

**[Download both skills (.zip)](https://github.com/nutdnuy/thai-investor-skills/releases/download/kit-v0.1.0-beta.1/thai-investor-kit-v0.1.0-beta.1.zip)** · [SHA256SUMS](https://github.com/nutdnuy/thai-investor-skills/releases/download/kit-v0.1.0-beta.1/SHA256SUMS) · [Release notes](https://github.com/nutdnuy/thai-investor-skills/releases/tag/kit-v0.1.0-beta.1) · [ภาษาไทย](README.md)

The optional `thai-investor` skill guides first-time setup, a savings goal, monthly checkpoints, portfolio reads, paper orders and a local journal. It supports individually confirmed limit orders through Webull Thailand, Settrade equity and TFEX, Bitkub, InnovestX Digital Assets and MetaTrader 5. See the [provider and unit guide](skills/thai-investor/references/brokers.md) and [privacy boundaries](SECURITY.md). Broker calls have synthetic contract tests only. End-to-end live trading remains unverified.

[Installation guide](https://nutdnuy.github.io/thai-investor-skills/#install) · [Copy paper trading prompts for all five providers](https://nutdnuy.github.io/thai-investor-skills/#examples)

### Install the ZIP

1. Use Python 3.11+ and a new project. Download the ZIP and checksum above into the same directory. Run `shasum -a 256 -c SHA256SUMS` on macOS or `sha256sum -c SHA256SUMS` on Linux. On Windows compare `Get-FileHash .\thai-investor-kit-v0.1.0-beta.1.zip -Algorithm SHA256` with `SHA256SUMS`. Stop on any mismatch.
2. Extract the two folders side by side under `.agents/skills/` for Codex or `.claude/skills/` for Claude Code. Check that `thai-investor/SKILL.md` is directly under the chosen skills directory.
3. Open a fresh project session and send `$thai-investor start` in Codex or `/thai-investor start` in Claude Code. Choose `none` to plan without a broker, or replace `start` with `demo` to simulate an order before setup.

If installing from a checkout, run `python3.11 tools/install_kit.py --client codex --project my-investing-project`. Substitute `claude` for Claude Code.

Paper is the default. Remote submission requires a provider-specific environment opt-in, a per-order ceiling and a local browser decision for each ticket. Never paste a key or PIN into chat. The plan and journal in `~/.thai-investor/` are shared across projects for one OS user. The prior review-only ZIP and commands below remain independent.

## Thai Portfolio Review

[ภาษาไทย](README.md) · [Interactive guide](https://nutdnuy.github.io/thai-investor-skills/) · [Webull setup](WEBULL.md) · [Release v0.2.1-rc.1](https://github.com/nutdnuy/thai-investor-skills/releases/tag/v0.2.1-rc.1)

Use `thai-portfolio-review` in Codex or Claude Code to answer two questions.

- **How much is in cash, and how concentrated is the portfolio?** Try a synthetic Webull account, then optionally read one Webull Thailand cash account without a CSV.
- **How much of the change came from deposits?** Compare two snapshots of Thai and US holdings offline. In the example the balance rises by 4,650 THB after a 5,000 THB deposit. That leaves **−350 THB** after flows.

Both demos work offline with Python 3.11+ and its standard library. Your AI client may need its own account and network connection. The [browser demo](docs/index.html) uses synthetic data. It cannot connect to your broker or confirm an installation.

## Install in a fresh project

1. Download [thai-portfolio-review-v0.2.1-rc.1.zip](https://github.com/nutdnuy/thai-investor-skills/releases/download/v0.2.1-rc.1/thai-portfolio-review-v0.2.1-rc.1.zip) and [SHA256SUMS](https://github.com/nutdnuy/thai-investor-skills/releases/download/v0.2.1-rc.1/SHA256SUMS) into the same folder. Run `shasum -a 256 -c SHA256SUMS` on macOS or `sha256sum -c SHA256SUMS` on Linux. Stop if verification fails.
2. Extract the ZIP into the directory for your client. The archive includes the `thai-portfolio-review/` folder. Check for `thai-portfolio-review/SKILL.md` directly under the chosen directory.
3. Start a new session in the project and send one of these prompts. Ask for the answer in English if needed.

| Client | Project directory | Webull example | Cash-flow example |
|---|---|---|---|
| Codex | `.agents/skills/` | `$thai-portfolio-review webull demo` | `$thai-portfolio-review demo` |
| Claude Code | `.claude/skills/` | `/thai-portfolio-review webull demo` | `/thai-portfolio-review demo` |

Check that the assistant runs the packaged Python script. In the Webull demo, **500 USD in cash + 2,500 USD in securities = 3,000 USD**. Ask “What if one dollar buys 35 baht?” The result should be **105,000 THB**. No rate is fetched automatically.

For a terminal check, run these commands from inside the extracted `thai-portfolio-review/` directory. Use `python3.11` if your Mac's `python3` is older.

```sh
python3 scripts/review.py doctor --json
python3 scripts/review.py webull demo --json
python3 scripts/review.py webull demo --usd-thb 35 --json
python3 scripts/review.py demo --json
```

`doctor` checks the local installation. Expect `ready` and version `0.2.1-rc.1`. Keep reports outside the installed folder. To upgrade, verify the new ZIP and extract it into a clean directory. To uninstall, remove the installed skill folder. Manage any broker authorizations separately.

## Review one Webull Thailand cash account

**Live account reads remain unverified.** Synthetic tests and a browser sign-in cannot establish that an account read succeeded. See [setup and consent](WEBULL.md), [verification](TESTING.md) and [security](SECURITY.md) before using real holdings.

| Route | What you need | What happens |
|---|---|---|
| `webull cloud` · beta | A browser on the same computer, no API keys | Sign in on Webull's page. Select **one Thailand cash account** and **Non-Trading** only. The wrapper requests `account:read` via OAuth with PKCE. It keeps tokens in memory for this run. |
| `webull live` | [Official Webull CLI v1.1.0](https://github.com/webull-inc/webull-openapi-cli/releases/tag/v1.1.0) with a local `th` / `prod` profile | Set up the profile yourself outside chat. The vendor CLI can trade. The wrapper allows only account listing, balance and positions. |

Each account request needs explicit permission for one read and for the information shared with the assistant. **Never paste account IDs, passwords, keys, tokens, one-time codes or callback URLs into chat.** Cancel if asked for trading permissions. See the [command reference](skills/thai-portfolio-review/references/webull.md).

For the CLI route, first check [Webull Thailand's OpenAPI requirements](https://developer.webull.co.th/apis/docs/authentication/individual-application/). The wrapper expects the verified executable at `~/.local/bin/webull` (`webull.exe` on Windows). Run `python3 scripts/review.py webull status --json` before changing an existing profile. If you need to sign in, follow the [setup guide](WEBULL.md#cli) yourself. A new login can replace your profile.

After setup, use `python3 scripts/review.py webull live --confirm-read --check-only --json` for a single connection check. If asked to choose an account, `python3 scripts/review.py webull accounts --confirm-read --json` fetches masked choices. Select a supported `C-` alias yourself and append `--account ALIAS` to the live command. If you cannot identify the account, stop.

- **Local readiness.** `webull status --json` checks the CLI binary and profile metadata without contacting Webull.
- **Connection check.** `--check-only` still reads balances and positions. It returns status and diagnostics without amounts or holdings. For example, after reviewing the setup guide, run `python3 scripts/review.py webull cloud --confirm-read --check-only --json` in your own terminal.
- **Summary.** On a separately authorized read, omit `--check-only` to see amounts and weights within each currency. Add `--details` only if you want to disclose tickers, quantities and prices.
- **Private report.** Outside the agent, replace `--json` with `--local-report NEW.md` using a new, private path outside the repository. Only the save status prints on success. Omit `--check-only`. Webull still receives the account requests.

The snapshot covers long USD stocks and ETFs plus USD or THB cash. Supply a positive `--usd-thb RATE` for an indicative total when USD needs conversion. Otherwise the baht total stays empty. The timestamp records when the data arrived. Prices can be delayed. A single snapshot cannot establish investment returns. If the result is `partial` or `blocked`, review the warning before taking any further action.

## Review local CSV files

Try the [sample files](skills/thai-portfolio-review/assets/demo) from the same installed directory.

```sh
python3 scripts/review.py snapshot --positions assets/demo/positions.csv --as-of 2026-12-15 --summary-only
python3 scripts/review.py compare --positions assets/demo/positions.csv --flows assets/demo/flows.csv --flows-complete
```

The second command confirms the complete external ledger but leaves trading activity unknown. The calculator withholds the price and FX split. The bundled `demo` includes a constant-holdings assumption and attributes +1,750 THB to prices and −2,100 THB to FX, in that order.

For your own data, use synchronized snapshots with timestamp offsets, unleveraged shares and cash in THB or USD, and rates in THB per unit of currency. Record external THB deposits and withdrawals separately. For sensitive data, use the [private local workflow](skills/thai-portfolio-review/references/privacy.md) outside an AI session. A client may send raw files or tool output to a model provider.

[CSV format](skills/thai-portfolio-review/references/input.md) · [Report rules](skills/thai-portfolio-review/references/report.md) · [Troubleshooting](skills/thai-portfolio-review/references/recovery.md) · [Changelog](CHANGELOG.md)

For educational portfolio review only. The skill offers no order placement, investment recommendations or tax calculations.
