# Thai Investor Skills

[ภาษาไทย](README.md) · [Try the synthetic example](https://nutdnuy.github.io/thai-investor-skills/) · [Release v0.1.0](https://github.com/nutdnuy/thai-investor-skills/releases/tag/v0.1.0)

Explain changes in a Thai and US portfolio in THB. The sample balance rises by 4,650 baht after a 5,000 baht deposit. The change after flows is −350 baht. If the holdings were constant, the price effect is +1,750 and the exchange rate effect −2,100 using a price-first decomposition.

## Install in a new project

Download [the skill ZIP](https://github.com/nutdnuy/thai-investor-skills/releases/download/v0.1.0/thai-portfolio-review-v0.1.0.zip) and [SHA256SUMS](https://github.com/nutdnuy/thai-investor-skills/releases/download/v0.1.0/SHA256SUMS). Verify with `shasum -a 256 -c SHA256SUMS` or `sha256sum -c SHA256SUMS`. Extract the entire ZIP directly inside the appropriate directory. Start a new session from that project with a client capable of running Python 3.11+.

| Host | Project directory | Send in chat |
|---|---|---|
| Codex | `.agents/skills/` | `$thai-portfolio-review demo` |
| Claude Code | `.claude/skills/` | `/thai-portfolio-review demo` |

Each directory should contain `thai-portfolio-review/SKILL.md`. Verify that the assistant actually runs the packaged calculator. Ask to repeat the scenario at 35 THB per USD and check the 106,750 THB closing value. The calculator uses the Python standard library and requires no broker keys. The AI client can still require its own account and network.

For an offline test, enter the extracted skill directory and run these commands. On macOS try `python3.11` if the system interpreter is older.

```sh
python3 scripts/review.py doctor --json
python3 scripts/review.py demo --json
python3 scripts/review.py snapshot --positions assets/demo/positions.csv --as-of 2026-12-15 --summary-only
python3 scripts/review.py compare --positions assets/demo/positions.csv --flows assets/demo/flows.csv --flows-complete
```

The last command deliberately leaves trading activity unknown. The split must be withheld. See [report rules](skills/thai-portfolio-review/references/report.md), [sample files](skills/thai-portfolio-review/assets/demo), [recovery](skills/thai-portfolio-review/references/recovery.md) and [verification](TESTING.md).

Use unleveraged long holdings and cash, synchronized timestamps with offsets, and THB per unit of the row currency. Keep transactions separate. Only external THB deposits and withdrawals are supported. No live orders, credentials, price downloads or tax calculations. Remove the installed skill directory to uninstall. Keep reports outside it.

For sensitive holdings, run the [private local workflow](skills/thai-portfolio-review/references/privacy.md) outside any AI session. An assistant may send file content or outputs to a model provider. Never commit personal statements or credentials. Educational use only. This is not investment advice.
