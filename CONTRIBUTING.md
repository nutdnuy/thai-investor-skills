# Contributing

Keep every example synthetic. Never include portfolio exports, API tokens, machine paths, private chat logs or personal contacts. Propose one user-visible behavior per change, describe what fails today and include a small failing test before changing the implementation.

Use Python 3.11 or newer. Run from the checkout root.

```sh
python3 -m unittest discover -v
python3 tools/package_skill.py
python3 skills/thai-portfolio-review/scripts/review.py demo --json
```

Review [the evaluation cases](evals/evals.json) and [test procedure](TESTING.md). Use fresh agent sessions with synthetic inputs. If you update the calculation or sample data, verify the docs, fixtures, manual examples and offline page against independent expected totals. Keep all runtime files inside the skill directory and add intended paths to the package allowlist. The calculator must stay offline and work without external Python packages.

For a release, validate with [skills-ref](https://github.com/agentskills/agentskills/tree/main/skills-ref), verify both project install paths using the packaged ZIP, and run the calculator in a clean directory. Check for private files in Git and the archive, wait for CI, publish a matching tag, ZIP and checksum, then download and test the published bytes.

Contributions are licensed under the repository MIT license. The embedded fonts on the demo page retain their own licenses.
