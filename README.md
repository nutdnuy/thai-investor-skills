# Thai Investor Skills

**พอร์ตเพิ่ม 4,650 บาท แต่เราเพิ่งเติมเงิน 5,000 บาท สรุปแล้วพอร์ตเป็นยังไง?**

ใช้ `thai-portfolio-review` กับ Codex หรือ Claude Code เพื่อตรวจยอดหุ้นไทย หุ้นสหรัฐฯ และเงินสดจากไฟล์ CSV คิดเป็นเงินบาท แยกเงินฝากถอนออก และดูผลของค่าเงินเมื่อมีข้อมูลเพียงพอ ตัวคำนวณใช้ Python ในเครื่อง ไม่ต้องมี API Key ของโบรกเกอร์

**[ลองตัวอย่างในเบราว์เซอร์](https://nutdnuy.github.io/thai-investor-skills/)** · **[ดาวน์โหลด Skill v0.1.0](https://github.com/nutdnuy/thai-investor-skills/releases/download/v0.1.0/thai-portfolio-review-v0.1.0.zip)** · [English](README.en.md)

## ลองก่อนติดตั้ง

หน้า demo ใช้ข้อมูลสมมติสองบัญชี เปลี่ยนอัตราดอลลาร์ได้ และมีตัวอย่างกรณีข้อมูลขาด เปิด [docs/index.html](docs/index.html) ที่ดาวน์โหลดลงเครื่องได้ด้วย ไม่มีช่องรับข้อมูลพอร์ตส่วนตัว

| ข้อมูลสมมติ 30 พ.ย.–15 ธ.ค. 2026 | บาท |
|---|---:|
| มูลค่าต้นงวด | 100,000 |
| มูลค่าปลายงวด | 104,650 |
| มูลค่าที่เพิ่มขึ้น | +4,650 |
| เงินฝากจากภายนอก | +5,000 |
| **ผลหลังหักเงินฝาก** | **−350** |

หุ้นตัวอย่างมีราคาสูงขึ้น 5% คิดเป็น +1,750 บาทเมื่อใช้อัตราต้นงวด แต่ดอลลาร์ลดจาก 35 เป็น 33 บาท กระทบมูลค่า −2,100 บาท คิดผลราคาก่อนค่าเงิน โดยถือหุ้นตลอดและไม่มีต้นทุนหรือกิจกรรมอื่นนอกจากเงินฝาก ตัวเลขเป็นจำนวนบาทของงวดนี้

## ติดตั้งเฉพาะโปรเจกต์

เตรียม Python 3.11 ขึ้นไปกับ Codex หรือ Claude Code ที่รันสคริปต์ในเครื่องได้ ตัวคำนวณใช้ standard library ทั้งหมด

1. ดาวน์โหลด [ZIP ของ Skill](https://github.com/nutdnuy/thai-investor-skills/releases/download/v0.1.0/thai-portfolio-review-v0.1.0.zip) และ [SHA256SUMS](https://github.com/nutdnuy/thai-investor-skills/releases/download/v0.1.0/SHA256SUMS) จาก Release เดียวกัน ตรวจ checksum ก่อนใช้งาน เลือกไฟล์ที่มีชื่อ `thai-portfolio-review`
2. เปิดโฟลเดอร์ทำงานใหม่ แตก ZIP ลงในโฟลเดอร์ปลายทางของแอปที่เลือก ไฟล์ ZIP มีโฟลเดอร์ `thai-portfolio-review` อยู่แล้ว อย่าซ้อนชื่อซ้ำ
3. เปิดแอปที่โฟลเดอร์ทำงานนั้น เริ่มแชตใหม่ แล้วพิมพ์คำสั่งในตารางลงในแชต

| แอป | แตก ZIP ลงใน | สั่งในแชต |
|---|---|---|
| [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/` | `$thai-portfolio-review demo` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/` | `/thai-portfolio-review demo` |

<details>
<summary>ติดตั้งด้วย Terminal บน macOS หรือ Linux</summary>

วาง ZIP กับ SHA256SUMS ในโฟลเดอร์ทำงานใหม่ เปิด Terminal ที่นั่น แล้วเลือกทำเฉพาะชุดของแอปที่ใช้ ตรวจว่าผล checksum ขึ้น OK ก่อนแตกไฟล์ บน Linux ใช้ `sha256sum -c SHA256SUMS` ได้

```sh
shasum -a 256 -c SHA256SUMS
```

**Codex**

```sh
mkdir -p .agents/skills
unzip -n thai-portfolio-review-v0.1.0.zip -d .agents/skills
python3 .agents/skills/thai-portfolio-review/scripts/review.py doctor --json
```

**Claude Code**

```sh
mkdir -p .claude/skills
unzip -n thai-portfolio-review-v0.1.0.zip -d .claude/skills
python3 .claude/skills/thai-portfolio-review/scripts/review.py doctor --json
```

ถ้า `python3` บน Mac เป็นรุ่นเก่า ให้ลอง `python3.11` หรือ `/opt/homebrew/bin/python3` ตรวจผล `ready` พร้อมเวอร์ชัน Python ก่อนเปิด demo

</details>

<details>
<summary>วิธีติดตั้งบน Windows ด้วย PowerShell</summary>

ตรวจว่าค่า SHA256 ตรงกับบรรทัดใน SHA256SUMS ก่อนแตกไฟล์

```powershell
Get-FileHash .\thai-portfolio-review-v0.1.0.zip -Algorithm SHA256
Get-Content .\SHA256SUMS
```

เลือก `.agents\skills` สำหรับ Codex หรือ `.claude\skills` สำหรับ Claude Code ตัวอย่างนี้ใช้ Codex

```powershell
Expand-Archive -LiteralPath .\thai-portfolio-review-v0.1.0.zip -DestinationPath .agents\skills
py -3.11 .agents\skills\thai-portfolio-review\scripts\review.py doctor --json
```

ยังไม่ได้ทดสอบการติดตั้งบน Windows จริง

</details>

**รู้ว่าติดตั้งสำเร็จ** เมื่อเห็นแอปเรียก `scripts/review.py demo --json` สำเร็จ แล้วแสดงข้อมูลสมมติและผล −350 บาท ลองถามต่อว่า “ถ้าค่าเงินปลายงวดเป็น 35 บาทต่อดอลลาร์ล่ะ” ควรได้ยอดปลายงวด 106,750 บาทและผลหลังหักเงินฝาก +1,750 บาท

ถ้าแอปหาชื่อ Skill ไม่เจอ ให้ตรวจว่า `thai-portfolio-review/SKILL.md` อยู่ใต้โฟลเดอร์ปลายทางโดยตรงพร้อม `scripts`, `references` และ `assets` ตรวจโฟลเดอร์ที่เปิด สิทธิ์รันคำสั่ง และเปิด session ใหม่ ถ้าแอปไม่อนุญาตให้รันสคริปต์ ให้ลอง CLI กับไฟล์สมมติก่อน

## ใช้กับข้อมูลของตัวเอง

**เลือกขอบเขตข้อมูลก่อน** เครื่องมือของ Agent อาจส่งไฟล์หรือผลลัพธ์ไปยังผู้ให้บริการโมเดล ข้อความใน Skill ไม่ใช่ระบบกั้นสิทธิ์ หากต้องการให้ตัวเลขอยู่ในเครื่องเท่านั้น ให้รัน [CLI ส่วนตัว](skills/thai-portfolio-review/references/privacy.md) นอกแชตในโฟลเดอร์ที่ไม่ซิงก์ อย่าใส่ข้อมูลจริงใน repo นี้หรือแนบกับ GitHub Issues

1. ทำสำเนา [แม่แบบวันเดียวภาษาไทย](skills/thai-portfolio-review/assets/demo/one-day-th.csv) หรือ [ยอดสองเวลา](skills/thai-portfolio-review/assets/demo/positions.csv) และ [รายการเงินฝากถอน](skills/thai-portfolio-review/assets/demo/flows.csv) ลบข้อมูลส่วนบุคคล ใช้ชื่อแทนบัญชี อ่าน [กติกาหัวตาราง](skills/thai-portfolio-review/references/input.md)
2. ถ้ายอมให้ Agent ประมวลผลข้อมูลที่เลือกได้ ให้เรียกชื่อ Skill แล้วระบุไฟล์และสิทธิ์ ตัวอย่างต่อไปนี้สำหรับชุดสมมติที่คัดลอกไว้ในโฟลเดอร์ทำงาน
3. ถ้าตัวเลขขาด ให้ตรวจรหัสเตือน แก้สำเนา แล้วรันใหม่ การยืนยันว่าประวัติครบต้องอิงหลักฐานจริง

> ช่วยดูสัดส่วนพอร์ตจาก one-day-th.csv อนุญาตให้แสดงยอดรวมและสัดส่วนรายตลาดในแชต
>
> เทียบ positions.csv กับ flows.csv ทั้งหมดเป็นข้อมูลสมมติ แสดงยอดในแชตได้ รายการฝากถอนครบ แต่ยังไม่รู้ว่ามีการซื้อขายระหว่างงวดไหม

กรณีหลังควรได้ยอดหลังหักเงิน −350 บาทและคำถามเกี่ยวกับประวัติการถือ ยอดหุ้นต้นกับปลายเท่ากันยังบอกไม่ได้ว่าระหว่างทางมีการขายแล้วซื้อกลับหรือเปล่า [ดูวิธีคำนวณ](skills/thai-portfolio-review/references/report.md) และ [การแก้ข้อผิดพลาด](skills/thai-portfolio-review/references/recovery.md)

### ใช้ CLI โดยตรง

รันจากโฟลเดอร์ Skill ที่แตก ZIP แล้ว หรือ `skills/thai-portfolio-review` ใน source checkout ใช้ `python3.11` แทน `python3` ได้

```sh
python3 scripts/review.py demo
python3 scripts/review.py demo --end-usd-thb 35 --json
python3 scripts/review.py inspect --positions assets/demo/one-day-th.csv --headers-only --json
python3 scripts/review.py snapshot --positions assets/demo/one-day-th.csv --summary-only --json
python3 scripts/review.py compare --positions assets/demo/positions.csv --flows assets/demo/flows.csv --flows-complete --json
python3 scripts/review.py compare --positions assets/demo/positions.csv --flows assets/demo/flows.csv --manifest assets/demo/manifest.json --local-report demo-report.md
```

`--total-only` ใช้ดูเฉพาะยอดรวมวันเดียว `--summary-only` ซ่อนชื่อแทนบัญชี รหัสสินทรัพย์และแถวที่มา `--local-report` บันทึก Markdown ในไฟล์ใหม่เท่านั้น ตัวอย่าง manifest ใช้เฉพาะข้อมูลจำลอง ห้ามนำไปยืนยันเงื่อนไขของพอร์ตอื่น

## ขอบเขต v0.1.0

รองรับหุ้นที่ถือจริงและเงินสด THB/USD ตามแม่แบบ สรุปหนึ่งเวลาหรือเทียบสองเวลา ธุรกรรมภายนอกเป็นเงินบาท ข้อมูลไม่ตรงแบบอาจต้องจัดหัวตารางเอง ตัวโปรแกรมไม่ดึงราคาตลาด ไม่ต่อบัญชีโบรกเกอร์ และไม่มีการส่งคำสั่งซื้อขาย ยังไม่รองรับหนี้ มาร์จิน สัญญาล่วงหน้า การคำนวณภาษี หรืออัตราผลตอบแทนแบบ TWR/XIRR

อัปเดตโดยแตก Release ใหม่ในโฟลเดอร์สะอาด ตรวจ checksum และทดลอง demo ก่อนเปลี่ยนรุ่น ถอนโดยนำเฉพาะโฟลเดอร์ Skill ของแอปนั้นออก แล้วเปิด session ใหม่ เก็บข้อมูลและรายงานส่วนตัวแยกจากโฟลเดอร์ติดตั้ง

[ผลการทดสอบและข้อจำกัด](TESTING.md) · [ร่วมพัฒนา](CONTRIBUTING.md) · [ความปลอดภัย](SECURITY.md) · [MIT](LICENSE)

เพื่อการศึกษาและวิจัยเท่านั้น ไม่ใช่คำแนะนำการลงทุน ผลย้อนหลังไม่รับประกันผลตอบแทนในอนาคต ผู้ลงทุนควรศึกษาความเสี่ยงก่อนตัดสินใจ
