# Data and security

This repository contains a local calculator and instructions for agent clients. The calculator needs no API keys and makes no network requests. The host client may have network access, read your project files, use other tools, or keep conversation history. Skill instructions and output filters do not sandbox a client.

- Use synthetic data in the project. Keep real statements, logs, reports and credentials out of Git, chats, issue reports, public links and CI. Ignore rules cannot cover every filename.
- For private data, run the [local report command](skills/thai-portfolio-review/references/privacy.md) outside any AI agent in a private, non-synced location. Process sanitized copies. The CLI validates known headers, local paths and value formats. It cannot detect all personal data, incomplete source records or unauthorized third-party access.
- For agent use, start from a fresh, trusted project. Review files and tool calls, limit permissions, and grant only the required scope. Never give an assistant a broker key, OTP, trading permission or password for this project.
- Install from a verified release, inspect changes before upgrading, and compare the archive checksum. A checksum from the same release identifies the bytes but does not authenticate an uncompromised publisher by itself.
- To report a security problem use [GitHub private vulnerability reporting](https://github.com/nutdnuy/thai-investor-skills/security/advisories/new) when enabled. If unavailable, request a private contact using a generic issue title with no details. Do not post account data, secrets or exploit steps publicly. Revoke exposed credentials directly at the provider.

Only the current 0.1 release line is in scope. There is no live trading service or custodied data.
