# Keep the file and the figures on your computer

หากต้องการให้ตัวเลขอยู่ในเครื่อง ให้เปิด Terminal นอก Agent ด้วยตัวเองและรันจากโฟลเดอร์ที่ติดตั้ง Skill ไม่แนบไฟล์หรือส่งไฟล์รายงานเข้าแชต ถ้าแนบไฟล์เข้าระบบแชตมาแล้ว ผู้ให้บริการอาจได้รับข้อมูลนั้นแล้ว

Use a private, non-synced folder outside your repository. Supply absolute paths to a sanitized CSV and a new Markdown file. Replace these illustrative paths.

```sh
python3 scripts/review.py snapshot --positions "/private-folder/holdings.csv" --local-report "/private-folder/summary.md"
```

For two snapshots use `compare` in place of `snapshot` and follow the [report rules](report.md). Local report mode prints a status only. Choose a fresh .md path each time. The CLI uses exclusive creation and requests owner-only permissions on POSIX. Operating system account, backup, shell history and sync settings remain your responsibility.

**Chat mode** sends tool output into the conversation. Use only the fields and files authorized. For one total and date only, select `snapshot --total-only`. For narrower consent use the private path. The `--summary-only` option hides account aliases and line references, but still returns amounts, groups, units, percentages, dates and warnings. Even a header check passes column metadata through the client.

Do not post statements, keys, OTPs, personal paths or unredacted traces in issues. Remove personal fields from copies. A file parser cannot identify every secret. Revoke accidentally exposed credentials through the provider's official account tools. No broker credentials are needed for files or demos.

## Webull

Account reads are optional. Choose an isolated terminal outside chat if the client must never receive real amounts. See [Webull access](webull.md). The local CLI stores credentials separately and is capable of trading outside this wrapper. Cloud opens the official OAuth page and keeps its token only for the current invocation. Use one Thai cash account with Non-Trading only. Never paste a callback or credentials into chat.

Use a new report filename in an existing local folder that is outside the project and not synced. In the installed skill directory run one of these commands only with explicit permission. The first opens browser authorization, the second requires a preconfigured CLI profile.

```sh
python3.11 scripts/review.py webull cloud --confirm-read --local-report "$HOME/webull-cloud-private.md"
python3.11 scripts/review.py webull live --confirm-read --local-report "$HOME/webull-local-private.md"
```
