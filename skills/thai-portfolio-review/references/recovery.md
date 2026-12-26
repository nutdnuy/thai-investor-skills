# Recovery

Never echo private data or raw file paths. Use a known error code and row or column when authorized. Fix a copy and rerun only the requested task.

| Code | Next action |
|---|---|
| INVALID_ARGUMENTS, CONFLICTING_ASSERTIONS | Use command-specific help. Keep the manifest and assertion switches separate. |
| FILE_UNAVAILABLE, UNSAFE_PATH, INPUT_TOO_LARGE | Choose a regular local UTF-8 CSV or JSON manifest with a simple name. Avoid symlinks, URLs and files over 4 MiB or CSV files over 20,000 records. |
| INVALID_ENCODING, INVALID_CSV, EMPTY_FILE | Export UTF-8 CSV with a header and one physical line per record. |
| UNEXPECTED_COLUMN, DUPLICATE_COLUMN, MISSING_COLUMN | Inspect only the header, remove private and extraneous columns, then check the [template](input.md). |
| INVALID_TIME, SELECT_ONE_SNAPSHOT, NEED_TWO_SNAPSHOTS | Confirm a Gregorian date with offset. Choose one synchronized timestamp or exactly two for comparison. |
| INVALID_NUMBER, INVALID_RATE, INVALID_IDENTIFIER, INVALID_CASH, INVALID_THB_FX | Check unit prices, currency, the FX direction and the aliases. No leverage, formulas, secrets or account numbers. |
| DUPLICATE_FLOW, DUPLICATE_POSITION | Verify the row and identity in the source. Never silently discard a duplicate. |
| INCOMPLETE_SCOPE, INVALID_MANIFEST, MISSING_ACCOUNT | Check dates, complete holdings, aliases and liability status before combining accounts. |
| UNSUPPORTED_FLOW, UNSUPPORTED_MARKET, UNSUPPORTED_CURRENCY | Use supported long positions and external THB deposits or withdrawals only. Do not recast unsupported transactions. |
| FLOW_OUTSIDE_SCOPE, MISSING_FLOWS_FILE, FLOW_COVERAGE_UNKNOWN | Confirm the covered accounts and external ledger for the period. Exclude the start instant. |
| MISSING_FX, INCONSISTENT_FX | Keep separate currency subtotals. Ask for the matching THB per USD quote at the missing timestamp. |
| ACTIVITY_UNKNOWN, HOLDINGS_CHANGED, UNRECONCILED_CASH | Check trades, transfers, distributions, fees and currency movements. Hold back causal attribution. |
| REPORT_EXISTS, UNSAFE_REPORT, REPORT_WRITE_FAILED | Choose a fresh private Markdown path in an existing writable folder. |
| INCOMPLETE_INSTALL | Re-extract the complete verified ZIP in a clean project, then run doctor. |

If Python is missing provide the offline example or installation instructions. A static example does not verify a live CLI run.

For Webull commands see [read-only access](webull.md). A blocked account read is not a zero balance. Only the owner can approve Webull login. If the error starts with WEBULL_CLOUD, report the code without requesting browser content or credentials. A refused write scope must never be retried as trading access.
