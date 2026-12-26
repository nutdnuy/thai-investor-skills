# How to explain results

Prices and cash balances are supplied by the user. Accept only complete, unleveraged long holdings for the selected accounts. Exclude liabilities, margin positions and derivatives. Use synchronized timestamps for each snapshot. Use matching prices and FX as of that snapshot. The calculator cannot establish data freshness or completeness independently.

- `snapshot` shows cash and market totals by declared market code, weights and amounts by original currency. The file defines the scope. A zero denominator has no weights. Choose exactly one timestamp, optionally filtered by Bangkok date.
- `compare` expects two timestamps for the same set of account aliases. Value change is closing minus opening. External net is deposits less withdrawals in THB in (opening time, closing time]. Moving cash between accounts inside the same scope is internal. Exclude both legs only once matched. Preserve unknown status when in doubt.
- `after_flows` is the value change minus external net. This is a baht amount, not an annualized or cash-flow-weighted rate. Unknown external flows make this unavailable. Never backsolve deposits from a cash balance.
- For confirmed constant positions use price first. Price effect = units × (ending price − opening price) × opening THB rate. FX effect = units × ending price × (ending THB rate − opening THB rate). A round trip can hide behind equal quantities on both dates. Unconfirmed activity, mismatched units, or a cash residual blocks the split. Unexplained is the unallocated part of the result.
- Sum with Decimal before display. Amounts and percentages round half up to two decimals. Rounding can create one-satang differences. Evidence keys use logical names `positions.csv` and `flows.csv` for the supplied files, with physical lines starting at one including the header.

## Choose one way to confirm coverage

1. Interactive users can confirm a complete external flow file (`--flows FILE --flows-complete`) or zero external flows (`--no-external-flows`). Add `--constant-holdings` only if the user has confirmed continuous holding, no trades even if units match, no distributions, corporate actions, transfers, charges, taxes or other events. Otherwise leave it off.
2. An explicit `--manifest FILE` replaces those switches. Use the [synthetic schema example](../assets/demo/manifest.json) as a format reference. Never apply its assumptions to real data. Provide matching period, base THB, timezone Asia/Bangkok and accounts. Holdings must be complete and liabilities absent. Use `unknown` where unconfirmed. External cashflows marked `complete` require a separately selected `--flows FILE`. Mark `none` only if explicitly verified. The manifest does not grant access to paths. Its source fields are descriptive.

A user with unknown trading history and complete flows can still receive the after-flow amount. Give no causal FX breakdown until validated. For a test using the synthetic file set only, from the skill root run

```sh
python3 scripts/review.py compare --positions assets/demo/positions.csv --flows assets/demo/flows.csv --manifest assets/demo/manifest.json --json
```

When using the files from assets/demo, identify them as synthetic even if supplied via a file command. The generic file route labels the input mechanism as file.
