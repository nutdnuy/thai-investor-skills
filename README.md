# Thai Investor Skills

**[ดาวน์โหลด Thai Investor Kit 0.1.0 Beta 1 (.zip)](https://github.com/nutdnuy/thai-investor-skills/releases/download/kit-v0.1.0-beta.1/thai-investor-kit-v0.1.0-beta.1.zip)** · [SHA256SUMS](https://github.com/nutdnuy/thai-investor-skills/releases/download/kit-v0.1.0-beta.1/SHA256SUMS) · [รายละเอียด Release](https://github.com/nutdnuy/thai-investor-skills/releases/tag/kit-v0.1.0-beta.1) · [English](README.en.md)

ใช้ AI ช่วยวางแผนเงินออม ดูพอร์ต และลองซื้อขายใน Codex หรือ Claude Code ได้ตั้งแต่ครั้งแรก เริ่มด้วยโหมดจำลองโดยไม่ต้องมีบัญชีหรือ API Key

[คู่มือติดตั้งบนเว็บ](https://nutdnuy.github.io/thai-investor-skills/#install) · [คัดลอกตัวอย่างคำสั่งทั้ง 5 เจ้า](https://nutdnuy.github.io/thai-investor-skills/#examples)

**เลือกสกิลตามงานที่อยากให้ AI ช่วย**

| สกิล | ใช้ทำอะไร | เริ่มต้น |
|---|---|---|
| `thai-investor` · รุ่นทดสอบ | ตั้งเป้าหมาย บันทึกเงินออม ดูบัญชี จำลองและส่งคำสั่ง Limit หลังยืนยัน | [ติดตั้งชุดใหม่](#investor-kit) |
| `thai-portfolio-review` · อ่านอย่างเดียว | ดูพอร์ต Webull หรือวิเคราะห์ไฟล์ CSV แยกเงินเติมออกจากการเปลี่ยนแปลงของพอร์ต | [ติดตั้งเฉพาะตัวอ่าน](#review-only) |

<a id="investor-kit"></a>

## เริ่มใช้ AI ช่วยลงทุน

### API ที่รองรับ

`thai-investor` เชื่อมต่อได้ 5 ช่องทางสำหรับอ่านบัญชีและส่งคำสั่ง Limit

| ผู้ให้บริการหรือแพลตฟอร์ม | สินทรัพย์และขอบเขตคำสั่ง Limit | วิธีเชื่อมต่อ |
|---|---|---|
| [Webull Thailand](https://developer.webull.co.th/apis/docs/trade-api/stock/) | หุ้นและ ETF สหรัฐฯ เต็มหุ้น เฉพาะบัญชีเงินสด | Webull CLI v1.1.0 โปรไฟล์ไทย `th/prod` |
| [Settrade](https://developer.settrade.com/open-api/document/reference/sdkv2/introduction/python/quick-start) | หุ้นไทย (`equity`) และ TFEX (`tfex`) | Settrade Open API ผ่าน `settrade-v2` มี Sandbox |
| [Bitkub](https://github.com/bitkub/bitkub-official-api-docs/blob/master/rest-v3.md) | `BTC_THB` ซื้อด้วยงบบาท ขายตามจำนวนเหรียญ | REST v4 อ่านยอด และ v3 ส่งคำสั่ง ใช้ API Key และ Secret |
| [InnovestX Digital Assets](https://api-docs.innovestxonline.com/) | เฉพาะ `BTC_THB` ซื้อและขายตามจำนวนเหรียญ | Digital Assets API ใช้ API Key และ Secret |
| [MetaTrader 5](https://www.mql5.com/en/docs/python_metatrader5/mt5ordersend_py) | สัญลักษณ์ที่บัญชีโบรกเกอร์รองรับ ระบุจำนวนเป็น lot | Python เชื่อมกับ MT5 ที่ล็อกอินบน Windows 64 บิต รองรับบัญชี Demo |

เริ่มด้วยโหมด `paper` เพื่อจำลองในเครื่องโดยไม่ต้องใช้ API Key หากต้องการเชื่อมบัญชี ดู [วิธีตั้งค่าและข้อจำกัดของแต่ละ API](skills/thai-investor/references/brokers.md)

ก่อนส่งคำสั่งจริง ต้องเปิดสิทธิ์เฉพาะผู้ให้บริการ กำหนดเพดาน และยืนยันทีละรายการในเบราว์เซอร์

**สถานะ 0.1.0-beta.1** ทดสอบด้วยข้อมูลสมมติ ยังไม่ได้ยืนยันการส่งจริงกับบัญชีโบรกเกอร์ [ขอบเขตการทดสอบ](TESTING.md) · [ข้อมูลที่เก็บในเครื่อง](SECURITY.md)

### ติดตั้งจาก ZIP

1. เตรียม Python 3.11 ขึ้นไป และเปิดโฟลเดอร์โปรเจกต์ใหม่ ดาวน์โหลด [ไฟล์ thai-investor-kit-v0.1.0-beta.1.zip](https://github.com/nutdnuy/thai-investor-skills/releases/download/kit-v0.1.0-beta.1/thai-investor-kit-v0.1.0-beta.1.zip) และ [SHA256SUMS](https://github.com/nutdnuy/thai-investor-skills/releases/download/kit-v0.1.0-beta.1/SHA256SUMS) ไว้ในโฟลเดอร์นั้น
2. ตรวจ SHA-256 ตามวิธีด้านล่าง แล้วแตก ZIP ให้โฟลเดอร์ `thai-investor` และ `thai-portfolio-review` อยู่ข้างกันในตำแหน่งของแอปที่เลือก
3. เปิดโปรเจกต์ในแอป เริ่มแชตใหม่ แล้วพิมพ์คำสั่งในตาราง เลือกโบรกเกอร์หลัก หรือ `none` เพื่อเริ่มวางแผนโดยยังไม่เชื่อมบัญชี

| แอป | แตก ZIP ลงใน | เริ่มตั้งค่า | ลองก่อนตั้งค่า |
|---|---|---|---|
| Codex | `.agents/skills/` | `$thai-investor เริ่มต้น` | `$thai-investor demo` |
| Claude Code | `.claude/skills/` | `/thai-investor เริ่มต้น` | `/thai-investor demo` |

ลอง `demo` แล้วควรเห็นคำสั่งจำลองซื้อ US-DEMO 2 หุ้น ที่ราคา 150 USD ต่อหุ้น รวม 300 USD ก่อนค่าธรรมเนียม ไม่มีการส่งคำสั่งไปที่โบรกเกอร์

<details>
<summary>ตรวจไฟล์และติดตั้งบน macOS หรือ Linux</summary>

ตัวอย่างนี้ใช้ Codex หากใช้ Claude Code เปลี่ยน `.agents` เป็น `.claude` ทั้งสองบรรทัด บน Linux ใช้ `sha256sum -c SHA256SUMS` ได้ ดำเนินการต่อเมื่อผลตรวจเป็น `OK` เท่านั้น

```sh
shasum -a 256 -c SHA256SUMS
```

```sh
mkdir -p .agents/skills
unzip -n thai-investor-kit-v0.1.0-beta.1.zip -d .agents/skills
```

</details>

<details>
<summary>ตรวจไฟล์และติดตั้งบน Windows ด้วย PowerShell</summary>

สำหรับ Claude Code เปลี่ยน `.agents` เป็น `.claude` ก่อนรัน

```powershell
$zip = 'thai-investor-kit-v0.1.0-beta.1.zip'
$expected = ((Get-Content .\SHA256SUMS -Raw) -split '\s+')[0]
if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $expected) { throw 'SHA-256 mismatch' }
Expand-Archive -LiteralPath $zip -DestinationPath .agents\skills
```

</details>

<details>
<summary>ติดตั้งจากซอร์สโค้ดและเลือกโบรกเกอร์ตอนติดตั้ง</summary>

หากโคลน repo แล้ว ให้เลือกเพียงหนึ่งคำสั่งด้านล่างจากโฟลเดอร์ repo เปลี่ยน `my-investing-project` เป็นโฟลเดอร์ปลายทาง บน Windows ใช้ `py -3.11` แทน `python3.11`

```sh
python3.11 tools/install_kit.py --client codex --project my-investing-project
python3.11 tools/install_kit.py --client claude --project my-investing-project
```

ตัวติดตั้งจะถามโบรกเกอร์หลัก เลือก `none` เพื่อวางแผนอย่างเดียว หรือกด Enter เพื่อเลือกในแชต ตัวติดตั้งจะหยุดหากพบสกิลชื่อเดิมในปลายทาง

</details>

### ลองคุยกับ Agent

| งาน | ตัวอย่างคำขอ |
|---|---|
| วางแผน | “อยากเก็บเงินดาวน์บ้าน 500,000 บาทใน 3 ปี มีแล้ว 100,000 บาท เติมเดือนละ 10,000 บาท จะขาดเท่าไร” |
| ตรวจการเชื่อมต่อ | “เช็กว่า Settrade ขาดการตั้งค่าอะไรบ้าง ยังไม่ต้องอ่านบัญชี” |
| ฝึกส่งคำสั่ง | “จำลองซื้อ BTC_THB ที่ Bitkub ด้วยงบ 500 บาท ราคา Limit 2,000,000 บาท ห้ามส่งจริง” |
| ทบทวน | “ดูบันทึกเดือนล่าสุด แยกรายการจำลองกับรายการที่ยืนยันผลแล้ว” |

ตัวอย่างราคาและจำนวนใช้สาธิตเท่านั้น `demo` ใช้ได้โดยไม่มีบัญชี ข้อมูลแผนและประวัติที่บันทึกอยู่ใน `~/.thai-investor/` ร่วมกันทุกโปรเจกต์ของผู้ใช้ในเครื่อง ข้อมูลที่ Agent อ่านอาจถูกส่งให้ผู้ให้บริการโมเดล อย่าส่งคีย์หรือ PIN ในแชต

<a id="review-only"></a>

## ติดตั้งเฉพาะสกิลอ่านพอร์ต

**ดูพอร์ต Webull Thailand ใน Codex และ Claude Code โดยไม่ต้องส่งออก CSV**

`thai-portfolio-review` แยกเงินสดกับหุ้นและ ETF สหรัฐฯ คำนวณสัดส่วนรายสกุลเงิน และบอกว่าหลักทรัพย์ตัวใหญ่ที่สุดมีน้ำหนักเท่าไร ใช้กับบัญชีเงินสดครั้งละหนึ่งบัญชี ตัวเชื่อมนี้ไม่มีคำสั่งซื้อขายหรือแก้ไขบัญชี

**[ลองตัวอย่าง 3,000 USD](https://nutdnuy.github.io/thai-investor-skills/#webull)** · [ดาวน์โหลด v0.2.1-rc.1](https://github.com/nutdnuy/thai-investor-skills/releases/download/v0.2.1-rc.1/thai-portfolio-review-v0.2.1-rc.1.zip) · [วิธีเชื่อม Webull](WEBULL.md) · [English](README.en.md)

## อยากเริ่มตรงไหน

| สิ่งที่อยากทำ | เลือกทางนี้ | ต้องเตรียม |
|---|---|---|
| ทดลองก่อนติดตั้ง | [ตัวอย่างบนเว็บ](https://nutdnuy.github.io/thai-investor-skills/) | เบราว์เซอร์ ข้อมูลสมมติทั้งหมด |
| ดูว่า Agent คำนวณถูกไหม | `webull demo` | Skill กับ Python 3.11 ขึ้นไป |
| ยืนยันบัญชีกับ Webull โดยไม่กรอก App Key | `webull cloud` รุ่นทดลอง | เบราว์เซอร์ในเครื่องที่รัน Agent และสิทธิ์ Non-Trading |
| ใช้บัญชี Webull OpenAPI ที่ตั้งค่าแล้ว | `webull live` | Webull CLI ทางการ v1.1.0 กับโปรไฟล์ไทย |
| เทียบต้นงวดและปลายงวด หักเงินเติม | [วิเคราะห์ไฟล์เดิม](#csv) | ยอดถือครองสองวันและประวัติเงินเข้าออก |

**ก่อนเชื่อมบัญชีจริง** ผลลัพธ์ที่ Agent อ่านอาจส่งไปยังผู้ให้บริการโมเดล หากต้องการให้ข้อมูลอยู่ในเครื่อง ให้ใช้ [โหมดรายงานส่วนตัว](#private) ใน Terminal นอกแชต หน้าเว็บตัวอย่างไม่รับคีย์ ไฟล์พอร์ต หรือข้อมูลล็อกอิน

**สถานะ v0.2.1-rc.1** ทดสอบตัวอย่างใน Codex และ Claude Code แล้ว การเรียกรายการบัญชี ยอดเงิน และรายการถือครองผ่าน API ของ Webull ผ่านบนระบบทดสอบไทย รุ่นทดสอบนี้แก้การตรวจสิทธิ์ OAuth และรองรับรายการเครื่องมือหลายหน้า ยังไม่ได้ยืนยันการอ่านพอร์ตส่วนตัวครบทั้งสองแอป ดู [ผลการทดสอบ](TESTING.md) ก่อนใช้งาน

## 1. ติดตั้งในโฟลเดอร์ทำงานใหม่

ดาวน์โหลด [ไฟล์ Skill ZIP](https://github.com/nutdnuy/thai-investor-skills/releases/download/v0.2.1-rc.1/thai-portfolio-review-v0.2.1-rc.1.zip) และ [SHA256SUMS](https://github.com/nutdnuy/thai-investor-skills/releases/download/v0.2.1-rc.1/SHA256SUMS) จาก [Release เดียวกัน](https://github.com/nutdnuy/thai-investor-skills/releases/tag/v0.2.1-rc.1) ตรวจ checksum แล้วแตกทั้งโฟลเดอร์ลงในตำแหน่งของแอป เปิดโปรเจกต์นั้นและเริ่มแชตใหม่

| แอป | โฟลเดอร์ปลายทาง | พิมพ์ในแชต |
|---|---|---|
| [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/` | `$thai-portfolio-review webull demo` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/` | `/thai-portfolio-review webull demo` |

<details>
<summary>ติดตั้งด้วย Terminal บน macOS หรือ Linux</summary>

วางสองไฟล์ในโฟลเดอร์ทำงานใหม่ ตรวจว่าได้ผล OK ก่อนแตกไฟล์ บน Linux ใช้ `sha256sum -c SHA256SUMS` ได้

```sh
shasum -a 256 -c SHA256SUMS
```

สำหรับ Codex

```sh
mkdir -p .agents/skills
unzip -n thai-portfolio-review-v0.2.1-rc.1.zip -d .agents/skills
python3 .agents/skills/thai-portfolio-review/scripts/review.py doctor --json
```

สำหรับ Claude Code

```sh
mkdir -p .claude/skills
unzip -n thai-portfolio-review-v0.2.1-rc.1.zip -d .claude/skills
python3 .claude/skills/thai-portfolio-review/scripts/review.py doctor --json
```

ถ้า `python3` เป็นรุ่นเก่า ลอง `python3.11` หรือ `/opt/homebrew/bin/python3` บน Mac รอให้เห็น `ready` และเวอร์ชัน `0.2.1-rc.1` ก่อนเปิดแชต คำสั่ง doctor ตรวจเฉพาะแพ็กเกจ

</details>

<details>
<summary>วิธีติดตั้งด้วย PowerShell บน Windows</summary>

```powershell
Get-FileHash .\thai-portfolio-review-v0.2.1-rc.1.zip -Algorithm SHA256
Get-Content .\SHA256SUMS
```

ถ้าตรงกันให้แตกไฟล์ ตัวอย่างนี้ใช้ Codex เปลี่ยน `.agents` เป็น `.claude` สำหรับ Claude Code

```powershell
Expand-Archive -LiteralPath .\thai-portfolio-review-v0.2.1-rc.1.zip -DestinationPath .agents\skills
py -3.11 .agents\skills\thai-portfolio-review\scripts\review.py doctor --json
```

ยังไม่ได้ทดสอบการติดตั้งบนเครื่อง Windows จริง

</details>

หา Skill ไม่เจอ ให้ตรวจว่า `thai-portfolio-review/SKILL.md` อยู่ใต้ปลายทางโดยตรง พร้อม `scripts`, `references` และ `assets` ระวังโฟลเดอร์ซ้อนชื่อซ้ำ หากใช้ v0.1 ให้แตก v0.2 ลงโฟลเดอร์ใหม่ก่อนย้ายของเดิมออก

## 2. ตรวจผลแรกจากตัวอย่าง

พิมพ์คำสั่ง demo ด้านบน แล้วถามต่อ “ถ้าคิดที่ 35 บาทต่อดอลลาร์ พอร์ตนี้เท่ากับกี่บาท” ตรวจว่ามีการเรียก `scripts/review.py webull demo` สำเร็จ ตัวอย่างนี้ทำงานออฟไลน์ได้ ไม่มีการอ่านบัญชี

| พอร์ตสมมติ | มูลค่า USD | สัดส่วน |
|---|---:|---:|
| หุ้น US-DEMO | 1,500.00 | 50.00% |
| กองทุน SAMPLE-ETF | 1,000.00 | 33.33% |
| เงินสด | 500.00 | 16.67% |
| **รวม** | **3,000.00** | **100.00%** |

ที่อัตราสมมติ 35 บาทต่อดอลลาร์ รวมเป็น **105,000 บาท** กำลังซื้อที่โบรกเกอร์แสดงไม่ได้ถูกนำมาบวกซ้ำเป็นเงินสด

## 3. เชื่อมบัญชีจริงด้วยวิธีใดวิธีหนึ่ง

### Webull Cloud MCP · รุ่นทดลอง

เปิดแชตบนเครื่องที่เปิดเบราว์เซอร์ได้ ใช้ `$thai-portfolio-review` สำหรับ Codex หรือ `/thai-portfolio-review` สำหรับ Claude Code แล้วต่อท้ายด้วยคำขอนี้

> webull cloud อนุญาตให้อ่านบัญชีเงินสดไทยหนึ่งครั้งและแสดงเฉพาะยอดรวมกับสัดส่วนรายสกุลเงินในแชต

เลือกบัญชีเดียวที่หน้า Webull และเลือก **Non-Trading** เท่านั้น ยืนยันแล้วรอให้เบราว์เซอร์กลับมาที่เครื่องเดิมภายใน 5 นาที ไม่ส่งคีย์ รหัสยืนยัน หรือ URL กลับเข้าแชต ตัวเชื่อมขอ `account:read` และใช้โทเคนในหน่วยความจำระหว่างการรันครั้งเดียว

หน้าเว็บยืนยันสำเร็จเป็นเพียงขั้นตอนเข้าสู่ระบบ ให้ตรวจผลจริงในแชตอีกครั้ง หาก `blocked` ให้หยุดและดู [ข้อจำกัดที่ทดสอบพบ](TESTING.md) การรองรับ Cloud MCP ยังขึ้นกับสิทธิ์และรูปแบบผลตอบกลับของ Webull

### Webull CLI · สำหรับผู้มีสิทธิ์ OpenAPI

ติดตั้งและล็อกอินกับ [Webull CLI v1.1.0](https://github.com/webull-inc/webull-openapi-cli/releases/tag/v1.1.0) ตาม [คู่มือสำหรับประเทศไทย](WEBULL.md) ทำขั้นล็อกอินนอก Agent การล็อกอินใหม่ใน CLI รุ่นนี้อาจเขียนทับโปรไฟล์เดิม

- พิมพ์ `webull status` ต่อท้ายชื่อ Skill เพื่อตรวจรุ่น CLI กับภูมิภาคของโปรไฟล์ ยังไม่ได้อ่านบัญชี
- พิมพ์ `webull live อนุญาตให้อ่านบัญชีเงินสดหนึ่งครั้งและสรุปยอดในแชต` เพื่ออ่านพอร์ต ถ้ามีหลายบัญชีให้เลือกผ่านชื่อแทน
- เพิ่ม “คิดเป็นบาทที่ 35 บาทต่อดอลลาร์” เมื่อต้องการใช้เรตที่กำหนดเอง เพิ่ม “อนุญาตแสดงชื่อและจำนวนหุ้นด้วย” เฉพาะเมื่อต้องการเปิดรายละเอียด

**ขอบเขต Read-only อยู่ที่ตัวเชื่อม** คำสั่งบัญชีที่อนุญาตมีเพียงรายการบัญชี ยอดรายสกุล และรายการถือครอง โปรแกรม Webull CLI เองมีความสามารถอื่นรวมถึงเทรด และสิทธิ์ Non-Trading ของ Cloud อาจยังจัดการ watchlist ได้ ตัวเชื่อมไม่เรียกความสามารถเหล่านั้น อย่าให้ Agent ใช้ CLI หรือ MCP อื่นที่มีสิทธิ์กว้างโดยไม่ตรวจคำสั่ง

## 4. อ่านผลให้ตรงกับข้อมูล

- แสดงยอดเงินสดและมูลค่าหลักทรัพย์แยกตามสกุลเงิน สัดส่วนใช้ยอดรวมภายในสกุลนั้นเป็นฐาน ถ้ามี USD และยังไม่กำหนดอัตราแลกเปลี่ยน จะไม่มีเลขรวมเป็นบาท
- เวลาในรายงานคือเวลาดึงข้อมูล ราคาที่โบรกเกอร์ส่งมาอาจล่าช้า เมื่อยอดจากจำนวนหุ้นคูณราคากับยอดโบรกเกอร์ไม่ตรงกัน โปรแกรมแสดงส่วนต่างและงดสรุปรวม
- รองรับบัญชีเงินสด หุ้นสหรัฐฯ และ ETF แบบถือซื้อ กับเงินสด USD/THB ข้อมูลจุดเวลาเดียวไม่พอวัดผลตอบแทนย้อนหลัง ยังไม่รองรับมาร์จิน สัญญาอนุพันธ์ สถานะขายชอร์ต หรือการคิดภาษี

<a id="private"></a>
## เก็บตัวเลขไว้ในเครื่อง

รันใน Terminal ส่วนตัวจากโฟลเดอร์ของ Skill และกำหนดชื่อรายงานใหม่ในโฟลเดอร์ส่วนตัวนอก Git กรณีต้องการยืนยันเฉพาะสถานะโดยไม่แสดงยอด ให้ใช้ `--check-only`

```sh
python3 scripts/review.py webull cloud --confirm-read --local-report "$HOME/webull-summary.md"
python3 scripts/review.py webull live --confirm-read --check-only --json
```

คำสั่งสองบรรทัดนี้เป็นทางเลือกแยกกัน เลือกเฉพาะบรรทัดที่ตรงกับวิธีเชื่อมของคุณ ห้ามแนบรายงานจริงใน GitHub Issues โปรดอ่าน [ความเป็นส่วนตัว](skills/thai-portfolio-review/references/privacy.md)

<a id="csv"></a>
## เทียบพอร์ตจากไฟล์โดยไม่ต้องต่อ Webull

ใช้ `demo` เดิมสำหรับตัวอย่างเงินฝาก 5,000 บาท พอร์ตเพิ่ม 4,650 บาท หลังหักเงินฝากจึงลดลง 350 บาท เป็นคนละตัวอย่างกับ `webull demo`

```sh
python3 scripts/review.py demo --json
python3 scripts/review.py snapshot --positions assets/demo/one-day-th.csv --summary-only
python3 scripts/review.py compare --positions assets/demo/positions.csv --flows assets/demo/flows.csv --flows-complete
```

[แม่แบบไทยและอังกฤษ](skills/thai-portfolio-review/assets/demo/) · [เตรียมข้อมูล](skills/thai-portfolio-review/references/input.md) · [สูตรและข้อจำกัด](skills/thai-portfolio-review/references/report.md) · [แก้ปัญหา](skills/thai-portfolio-review/references/recovery.md)

ถอนการติดตั้งโดยนำเฉพาะโฟลเดอร์ Skill ออกและเปิดแชตใหม่ สิทธิ์ที่เคยให้กับผู้ให้บริการต้องเพิกถอนแยกใน Webull

[การทดสอบ](TESTING.md) · [ร่วมพัฒนา](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT](LICENSE)

เพื่อการศึกษาและวิจัยเท่านั้น ไม่ใช่คำแนะนำการลงทุน ผลย้อนหลังไม่รับประกันผลตอบแทนในอนาคต ผู้ลงทุนควรศึกษาความเสี่ยงก่อนตัดสินใจ
