# Verification and repeatable onboarding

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
