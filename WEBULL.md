# ดูพอร์ต Webull Thailand ด้วย Thai Portfolio Review v0.2.1-rc.1

ดูเงินสด มูลค่าหุ้นและ ETF สหรัฐฯ และสัดส่วนการถือครองจาก **บัญชีเงินสดไทยหนึ่งบัญชีต่อครั้ง** โดยไม่ต้องส่งไฟล์ CSV ตัวเชื่อมของ Skill อ่านเฉพาะรายชื่อบัญชี ยอดเงิน และรายการถือครอง ไม่มีคำสั่งซื้อขาย โอนเงิน หรือแก้ไขรายการติดตาม

| อยากทำอะไร | เริ่มที่ไหน | สิ่งที่ต้องเตรียม |
|---|---|---|
| ลองด้วยข้อมูลสมมติ | [Demo](#demo) | Skill และ Python 3.11 ขึ้นไป |
| ทดลองยืนยันตัวตนผ่านเว็บโดยไม่ใช้ App Key | [Cloud MCP รุ่นเบตา](#cloud) | เบราว์เซอร์บนเครื่องเดียวกับที่รัน Skill |
| อ่านบัญชีผ่าน Webull OpenAPI | [Webull CLI v1.1.0](#cli) | สิทธิ์ OpenAPI ไทย, App Key และ App Secret ของเจ้าของบัญชี |

**ก่อนอนุญาตให้ Agent อ่านบัญชีจริง** ผลที่ขึ้นในแชตอาจส่งไปถึงผู้ให้บริการ AI ให้ระบุว่าอนุญาตให้อ่านครั้งนี้และแสดงข้อมูลระดับใด หากต้องการเก็บตัวเลขไว้กับตัว ให้ใช้ [รายงานส่วนตัว](#private) ใน Terminal นอกแชต อย่าส่งรหัสผ่าน คีย์ รหัสยืนยัน ลิงก์หลังล็อกอิน เลขบัญชี หรือภาพหน้าจอบัญชีให้ Agent

<a id="demo"></a>

## ลองพอร์ตตัวอย่าง

[ติดตั้ง Skill](README.md) แล้วพิมพ์ `$thai-portfolio-review webull demo` ใน Codex หรือ `/thai-portfolio-review webull demo` ใน Claude Code

ตัวอย่างคำสั่ง Terminal ในหน้านี้ให้รันจากโฟลเดอร์ `thai-portfolio-review` ที่มี `SKILL.md` ใช้ `python3` ได้ถ้าเป็นรุ่น 3.11 ขึ้นไป บน Windows ใช้ `py -3.11` แทน `python3.11`

```sh
python3.11 scripts/review.py webull demo
python3.11 scripts/review.py webull demo --usd-thb 35 --json
```

ชุดสมมติมีเงินสด 500 ดอลลาร์และหลักทรัพย์ 2,500 ดอลลาร์ รวม 3,000 ดอลลาร์ ถ้าสมมติ 35 บาทต่อดอลลาร์ ยอดรวมจะเป็น 105,000 บาท การทดลองนี้ทำงานออฟไลน์ การอ่านพอร์ตจริงต้องขออนุญาตแยกทุกครั้ง

<a id="cloud"></a>

## ทดลองผ่าน Cloud MCP โดยไม่ใช้ App Key

รุ่นเบตาขอสิทธิ์ `account:read` ผ่าน [Webull Cloud MCP](https://developer.webull.co.th/apis/docs/ai-friendly-resources/mcp/) ผลขึ้นอยู่กับสิทธิ์และรูปแบบการตอบกลับของบริการ เลือกวิธีนี้เมื่อสะดวกยืนยันตัวตนในเบราว์เซอร์ทุกครั้ง

1. ในแชตพิมพ์ชื่อ Skill แล้วตามด้วย “Webull Cloud อนุญาตให้อ่านครั้งเดียวเพื่อเช็กการเชื่อมต่อ แสดงเฉพาะสถานะ” หรือรันคำสั่งด้านล่างด้วยตนเอง
2. บนหน้า Webull เลือกบัญชีไทยประเภท **CASH เพียงบัญชีเดียว** และเลือก **Non-Trading** ให้เสร็จภายใน 5 นาที หากหน้าเว็บบังคับเปิด Trading ให้ยกเลิก
3. กลับมาดูผลของ Skill หลังยืนยันในเว็บ การล็อกอินสำเร็จยังไม่ยืนยันว่าอ่านพอร์ตได้ ตัวเชื่อมปฏิเสธสิทธิ์เขียนและสิทธิ์นอกขอบเขต หากผู้ให้บริการไม่ส่งภูมิภาคกลับมา ให้ตรวจประเทศของบัญชีที่เลือกเอง

```sh
python3.11 scripts/review.py webull cloud --confirm-read --check-only --json
```

`--check-only` อ่านยอดและรายการถือครองจริงเพื่อประเมินว่าคำนวณได้หรือไม่ แต่ซ่อนตัวเลขและรายการจากผลลัพธ์ หากต้องการสรุปยอด ให้รันอีกครั้งโดยเอา `--check-only` ออกและยืนยันการอ่านใหม่ สคริปต์เก็บโทเคนในหน่วยความจำเฉพาะรอบนั้น เมื่อต้องการถอนสิทธิ์ ให้ตรวจการอนุญาตแอปที่ Webull ด้วย

<a id="cli"></a>

## ใช้ Webull CLI v1.1.0

หากตั้งค่า CLI ไว้แล้ว ให้เริ่มที่ [ตรวจสถานะ](#status) ก่อนล็อกอินใหม่ หากเริ่มครั้งแรก ให้อ่าน [วิธีขอ OpenAPI สำหรับบุคคลธรรมดา](https://developer.webull.co.th/apis/docs/authentication/individual-application/) ของ Webull Thailand และใช้สิทธิ์ต่ำสุดที่จำเป็น

### ดาวน์โหลดและตรวจไฟล์

เปิด [Webull CLI v1.1.0 จาก webull-inc](https://github.com/webull-inc/webull-openapi-cli/releases/tag/v1.1.0) ดาวน์โหลดไฟล์ให้ตรงกับระบบพร้อม [checksums.txt ของรุ่นเดียวกัน](https://github.com/webull-inc/webull-openapi-cli/releases/download/v1.1.0/checksums.txt) ลงในโฟลเดอร์ว่าง เปิด Terminal หรือ PowerShell ที่โฟลเดอร์นั้น

| ระบบ | ชื่อไฟล์ |
|---|---|
| Mac ชิป Apple silicon | `webull-openapi-cli_1.1.0_darwin_arm64.tar.gz` |
| Mac ชิป Intel | `webull-openapi-cli_1.1.0_darwin_amd64.tar.gz` |
| Linux x86_64 | `webull-openapi-cli_1.1.0_linux_amd64.tar.gz` |
| Linux ARM64 | `webull-openapi-cli_1.1.0_linux_arm64.tar.gz` |
| Windows x64 | `webull-openapi-cli_1.1.0_windows_amd64.zip` |
| Windows ARM64 | `webull-openapi-cli_1.1.0_windows_arm64.zip` |

**ตรวจ SHA-256 ก่อนแตกไฟล์** เทียบค่าแฮชทุกตัวอักษรกับบรรทัดชื่อไฟล์เดียวกันใน `checksums.txt` หากไม่ตรงให้หยุด คำสั่งด้านล่างใช้ตัวอย่าง Apple silicon และ Windows x64 ให้เปลี่ยนชื่อไฟล์ตามตาราง

<details>
<summary>macOS และ Linux</summary>

บน Mac เลือกเมนู Apple → About This Mac เพื่อดูชิป ส่วน Linux ใช้ `uname -m` และเปลี่ยนคำสั่งตรวจแฮชบรรทัดที่สองเป็น `sha256sum "$archive"`

```sh
archive=webull-openapi-cli_1.1.0_darwin_arm64.tar.gz
shasum -a 256 "$archive"
grep -F "$archive" checksums.txt
```

เมื่อค่าตรงกันแล้ว ให้ติดตั้งในบัญชีผู้ใช้ของคุณ หากมีไฟล์ปลายทางอยู่แล้ว ให้ตรวจรุ่นเดิมก่อน คำสั่งนี้จะข้ามการคัดลอกทับไฟล์เดิม

```sh
tar -xzf "$archive" webull
chmod 700 webull
mkdir -p "$HOME/.local/bin"
cp -n webull "$HOME/.local/bin/webull"
```

</details>

<details>
<summary>Windows PowerShell</summary>

```powershell
$archive = "webull-openapi-cli_1.1.0_windows_amd64.zip"
Get-FileHash -LiteralPath $archive -Algorithm SHA256
Select-String -Path .\checksums.txt -Pattern $archive -SimpleMatch
```

เมื่อค่าตรงกันแล้ว ให้ติดตั้งในโฟลเดอร์ผู้ใช้

```powershell
Expand-Archive -LiteralPath $archive -DestinationPath .\unpacked
$bin = Join-Path $HOME ".local\bin"
New-Item -ItemType Directory -Path $bin -Force | Out-Null
if (Test-Path "$bin\webull.exe") { throw "Existing webull.exe found" }
Copy-Item -LiteralPath .\unpacked\webull.exe -Destination $bin
```

</details>

Skill ตรวจแฮชของ **ตัวโปรแกรมหลังแตกไฟล์** อีกครั้งก่อนใช้ รองรับเฉพาะไฟล์ทางการรุ่นนี้ในตำแหน่งที่กำหนด ใช้ไฟล์จริงที่ `~/.local/bin/webull` หรือ `%USERPROFILE%\.local\bin\webull.exe` โดยไม่ผ่าน symlink

### ล็อกอินด้วยตนเอง

**การล็อกอิน CLI สำเร็จครั้งใหม่จะแทนที่โปรไฟล์เดิม** ตาม [คู่มือ Webull OpenAPI CLI](https://github.com/webull-inc/webull-openapi-cli#authentication) ถ้าโปรไฟล์เดิมยังต้องใช้งาน ให้หยุดก่อนเปลี่ยน

เจ้าของบัญชีรันคำสั่งนี้ใน Terminal ส่วนตัวนอก Agent แล้วกรอก App Key และ App Secret เมื่อ Webull ถามเท่านั้น อนุมัติ 2FA ในแอปหาก Webull ร้องขอ

```sh
"$HOME/.local/bin/webull" auth login --method credentials --region th --env prod
```

บน Windows PowerShell ใช้คำสั่งนี้

```powershell
& "$HOME\.local\bin\webull.exe" auth login --method credentials --region th --env prod
```

[Webull CLI](https://developer.webull.co.th/apis/docs/ai-friendly-resources/cli/) มีคำสั่งซื้อขายด้วย ตัวเชื่อมของ Skill จำกัดคำสั่งที่เรียกได้ แต่ไม่สามารถรับรองสิทธิ์ทั้งหมดของ API Key หรือจำกัดเครื่องมืออื่นใน Agent ได้

<a id="status"></a>

### ตรวจสถานะแล้วอ่านครั้งเดียว

กลับไปที่โฟลเดอร์ Skill แล้วรัน

```sh
python3.11 scripts/review.py webull status --json
```

`configured` หมายถึงตัวโปรแกรมและโปรไฟล์ในเครื่องผ่านการตรวจเบื้องต้น ค่า `account_access_tested` ยังเป็น `false` เมื่อพร้อมอ่านบัญชีจริง ให้เลือกคำสั่งตามงาน

```sh
python3.11 scripts/review.py webull live --confirm-read --check-only --json
```

หากต้องการดูยอดในแชต ให้พิมพ์ชื่อ Skill ตามด้วย “Webull live อนุญาตให้อ่านบัญชีครั้งเดียวและแสดงเฉพาะยอดกับสัดส่วนแยกสกุลในแชต” หรือดูสรุปใน Terminal เอง

```sh
python3.11 scripts/review.py webull live --confirm-read
```

เมื่อมีหลายบัญชี ใช้ `webull accounts` เพื่อขอรายชื่อแบบปกปิด เลือกเฉพาะรายการที่ `supported` เป็น `true` และแทน `ALIAS` ด้วยชื่อที่ขึ้นต้นด้วย `C-` ที่คุณเลือก ห้ามใส่เลขบัญชีจริง หากแยกบัญชีจากชื่อแทนไม่ได้ให้หยุดก่อน

```sh
python3.11 scripts/review.py webull accounts --confirm-read --json
python3.11 scripts/review.py webull live --confirm-read --account ALIAS
```

<a id="private"></a>

## อ่านผลและเลือกสิ่งที่จะเปิดเผย

- ผลเริ่มต้นแสดงเงินสด หลักทรัพย์ จำนวนรายการ และสัดส่วน **ภายในแต่ละสกุล** โดยไม่บวกกำลังซื้อซ้ำ เวลา `received_at` คือเวลารับข้อมูลในไทย ราคาที่ได้รับอาจล่าช้า ภาพพอร์ตครั้งเดียวใช้คำนวณกำไรย้อนหลังไม่ได้
- หากมียอด USD และยังไม่กำหนดค่าเงิน สรุปรายสกุลอาจมีสถานะ `complete` พร้อม `total: null` ใส่ `--usd-thb 35` เฉพาะเมื่อต้องการสมมติ 35 บาทต่อดอลลาร์ หรือแทนด้วยอัตราที่คุณยืนยันเอง ระบบไม่ค้นอัตราแลกเปลี่ยนให้
- เพิ่ม `--details` เฉพาะเมื่อต้องการให้ผลมีชื่อย่อหลักทรัพย์ จำนวนหน่วย ราคา และมูลค่ารายตัว หากรันผ่าน Agent ผู้ให้บริการ AI อาจได้รับรายละเอียดเหล่านี้ด้วย

**เก็บรายงานไว้ในเครื่อง** รันเองนอก Agent ใช้ไฟล์ Markdown ชื่อใหม่ในโฟลเดอร์ส่วนตัวนอก repo ที่ไม่ซิงก์ ตัวอย่างนี้ใช้โฟลเดอร์บ้าน ให้เปลี่ยนพาธหากโฟลเดอร์บ้านมีการซิงก์ ใช้ `--local-report` แทน `--json` และไม่ใช้ร่วมกับ `--check-only`

```sh
python3.11 scripts/review.py webull live --confirm-read --local-report "$HOME/webull-review.md"
```

เปลี่ยน `live` เป็น `cloud` หากเลือก Cloud คำสั่งยังต้องติดต่อ Webull และจะแสดงเพียงสถานะการบันทึกเมื่อเขียนสำเร็จ อย่าแนบไฟล์รายงานกลับเข้าแชต

## เมื่อระบบหยุดหรือข้อมูลไม่ครบ

ถ้าเชื่อม Cloud แล้วขึ้น `blocked` ให้ดูเฉพาะ `error.code` กับ `error.stage` ในผล JSON ห้ามส่งลิงก์ยืนยัน รหัส หรือข้อมูลบัญชีเข้ามาในแชต

- `registration` และ `token` แยกการตรวจสิทธิ์ตอนลงทะเบียนกับตอนรับสิทธิ์ หากเจอ `WEBULL_CLOUD_WRITE_SCOPE` ให้หยุด
- `authorization` ตรวจการกลับมาที่เครื่องเดิมภายใน 5 นาที จากนั้น `initialize` และ `discovery` ตรวจโพรโทคอลและรายการเครื่องมือที่อนุญาต
- `account_list`, `balance` และ `positions` แยกจุดที่อ่านข้อมูลไม่สำเร็จ การอนุญาตสำเร็จยังไม่ยืนยันว่าได้ยอดพอร์ตครบ

เมื่อต้องการทดลองโดยไม่ล็อกอิน ให้เลือก `webull demo` ตัวอย่างนี้ไม่มีการเปิดหน้า Webull และไม่มีข้อมูลจากบัญชีจริง

| สิ่งที่พบ | ทำอย่างไรต่อ |
|---|---|
| `WEBULL_CLOUD_…` | ตรวจว่าเบราว์เซอร์และสคริปต์อยู่เครื่องเดียวกัน เลือกบัญชีเดียวและ Non-Trading หากยังติดเรื่องสิทธิ์หรือรูปแบบข้อมูล ให้หยุดและพิจารณาเส้นทาง CLI |
| `WEBULL_CLI_MISSING` หรือ `WEBULL_CLI_UNVERIFIED` | ตรวจรุ่น SHA-256 ตำแหน่ง และสิทธิ์เรียกไฟล์ ห้ามข้ามการตรวจ |
| `WEBULL_ENV_OVERRIDE` หรือ `WEBULL_WRONG_REGION_OR_ENV` | ใช้ Terminal ที่ไม่มีการตั้งค่า `WEBULL_*` ทับ ตรวจว่าโปรไฟล์เป็น `th` และ `prod` |
| `WEBULL_LOGIN_REQUIRED` หรือ `WEBULL_READ_FAILED` | ตรวจการอนุมัติ OpenAPI เครือข่าย และการยืนยันตัวตนที่ Webull |
| `WEBULL_MARKET_MISMATCH` | มูลค่าที่คำนวณจากราคากับยอดหลักทรัพย์ที่ Webull รายงานต่างกัน ตรวจราคาและรายการรอชำระก่อนใช้ยอดรวม |
| `partial` หรือ `WEBULL_CASH_ONLY` | ตรวจประเภทบัญชี หลักทรัพย์ ราคา และสกุลเงินที่รองรับ งดสรุปยอดที่ขาดข้อมูล |

ถ้ายังติดขัด ให้แจ้งเฉพาะระบบปฏิบัติการ เวอร์ชัน Skill วิธีเชื่อมต่อ และรหัสปัญหาที่ [GitHub Issues](https://github.com/nutdnuy/thai-investor-skills/issues) เก็บผลลัพธ์ดิบและข้อมูลบัญชีไว้เป็นส่วนตัว อ่าน [แนวทางความปลอดภัย](SECURITY.md) ก่อนแจ้งปัญหาที่เกี่ยวกับข้อมูลลับ

เพื่อการศึกษาและวิจัยเท่านั้น ไม่ใช่คำแนะนำการลงทุน
