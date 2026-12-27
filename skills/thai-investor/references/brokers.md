# เริ่มใช้ Thai Investor กับบัญชีของคุณ

สกิลนี้เป็นรุ่นทดสอบ ตัวอย่างทุกคำสั่งด้านล่างใช้ข้อมูลสมมติ คำสั่งเริ่มต้น `paper` ไม่ติดต่อผู้ให้บริการ ส่วน `sandbox` และ `live` ติดต่อ API เมื่อคุณยืนยัน การเชื่อมต่อบัญชีและการส่งจริงยังไม่ได้ทดสอบแบบครบวงจร

## เริ่มในแชตหรือ Terminal

พิมพ์ `$thai-investor เริ่มต้น` ใน Codex หรือ `/thai-investor เริ่มต้น` ใน Claude Code เลือกวางแผนอย่างเดียวด้วย `none` หรือเลือกผู้ให้บริการหลัก เปลี่ยนได้ภายหลังด้วย `onboard` หากต้องการเก็บตัวเลขไว้ในเครื่อง ให้ใช้ Terminal นอกแชต รันจากโฟลเดอร์ `thai-investor` ใช้ Python 3.11 ขึ้นไป บน Windows ใช้ `py -3.11` แทน `python3.11`

`start` และ `demo` ใช้ได้ก่อนตั้งค่า `onboard` จดจำโบรกเกอร์ที่เลือก โปรไฟล์นี้ใช้ร่วมกันทุกโปรเจกต์และทั้งสองแอปภายใต้ผู้ใช้ระบบปฏิบัติการเดียวกัน

```sh
python3.11 scripts/invest.py start
python3.11 scripts/invest.py demo
python3.11 scripts/invest.py onboard --broker none
python3.11 scripts/invest.py plan --goal home --target-thb 500000 --months 36 --monthly-thb 10000 --risk low
python3.11 scripts/invest.py checkpoint --current-thb 100000 --tag deposit
python3.11 scripts/invest.py review
```

ตัวอย่างนี้มีเงินแล้ว 20% ของเป้าหมาย ถ้าเริ่มออมเดือนหน้าและออมอีก 36 เดือน จะมี 460,000 บาท ขาด 40,000 บาท ต้องออมอย่างน้อยเดือนละ 11,111.12 บาทเพื่อให้ครบตามเวลา สมมติว่ามูลค่าเงินคงที่ ไม่มีการถอน ค่าธรรมเนียม หรือภาษี

เก็บได้ครั้งละหนึ่งแผน `plan` แทนแผนเดิมและนับเดือนจากวันที่บันทึก เปลี่ยนประเภทเป้าหมายแล้วต้องบันทึกยอดใหม่ `review` ใช้ยอดล่าสุดและแสดงย้อนหลังสูงสุด 12 ครั้ง ระดับความเสี่ยงที่ระบุเป็นข้อมูลให้ทบทวน ไม่มีผลต่อวงเงินส่งคำสั่ง

## เลือกวิธีเชื่อมต่อ

ตั้งค่าตัวแปรสภาพแวดล้อมเฉพาะโปรเซสที่ไว้ใจผ่านตัวจัดการความลับภายนอกแชต แยกคีย์อ่านกับคีย์เทรดเมื่อทำได้ ปิดสิทธิ์ถอนและโอน ห้ามส่งคีย์ PIN เลขบัญชี หรือรหัสยืนยันเข้าแชต ไม่ใช้ไฟล์ `.env` ในโปรเจกต์ สกิลไม่มีคำสั่งสร้างคีย์ให้ ผู้ที่ควบคุมเชลล์ได้อาจเข้าถึงตัวแปรเหล่านี้ได้

| ผู้ให้บริการ | การเชื่อมต่อและบัญชี | คำสั่ง Limit ที่รองรับ |
|---|---|---|
| [Webull Thailand](https://developer.webull.co.th/apis/docs/trade-api/stock/) | ติดตั้ง [CLI ทางการ](https://developer.webull.co.th/apis/docs/ai-friendly-resources/cli/) v1.1.0 ตามคู่มือ WEBULL.md ของ repo ตั้งโปรไฟล์ไทย `th/prod` และใช้บัญชีเงินสด ต้องมีสกิลอ่านพอร์ตข้างกัน | หุ้นและ ETF สหรัฐฯ เต็มหุ้น สกุล USD ช่วง CORE อายุ DAY ใช้ `live` |
| [Settrade](https://developer.settrade.com/open-api/document/reference/sdkv2/introduction/python/quick-start) | ติดตั้ง `settrade-v2==2.3.0` ใน Python ที่รันสกิล ใช้ `SETTRADE_APP_ID`, `SETTRADE_APP_SECRET`, `SETTRADE_APP_CODE`, `SETTRADE_ACCOUNT_NO` และ `SETTRADE_PIN` เฉพาะการส่ง | `SETTRADE_MARKET=equity` หุ้นไทยเต็มหุ้น Local หรือ `tfex` เต็มสัญญา ระบุ OPEN/CLOSE อายุ Day |
| [Bitkub](https://github.com/bitkub/bitkub-official-api-docs/blob/master/rest-v3.md) | `BITKUB_API_KEY` และ `BITKUB_API_SECRET` ใช้ [REST v4](https://github.com/bitkub/bitkub-official-api-docs/blob/master/rest-v4.md) อ่านยอดรวมที่รวมยอดจอง | REST v3 คู่ `BTC_THB` ฝั่ง BUY ระบุงบบาทด้วย `--budget-thb` จำนวนเหรียญขึ้นกับราคาจับคู่ ฝั่ง SELL ระบุจำนวนเหรียญ ใช้ `live` |
| [InnovestX Digital Assets](https://api-docs.innovestxonline.com/) | [ตั้งค่า API](https://trade.innovestxonline.com/digitalassets/api-keys/) ด้วย `INNOVESTX_API_KEY` และ `INNOVESTX_API_SECRET` | ระบุคู่ `BTC_THB` ทั้ง BUY และ SELL ใช้จำนวนเหรียญ แปลงเป็น BTCTHB ให้ API อายุ GTC ใช้ `live` เฉพาะสินทรัพย์ดิจิทัล |
| [MetaTrader 5](https://www.mql5.com/en/docs/python_metatrader5/mt5ordersend_py) | ใช้ [MetaTrader5](https://pypi.org/project/MetaTrader5/) บน Windows 64 บิตที่มีเทอร์มินัลและบัญชีที่ล็อกอินไว้ ตั้ง `MT5_LOGIN` และ `MT5_SERVER` ให้ตรงทุกตัว | Pending BUY_LIMIT หรือ SELL_LIMIT อายุ GTC ใช้จำนวน lot และชื่อสัญลักษณ์ของโบรกเกอร์พร้อมส่วนต่อท้าย รองรับตามสิทธิ์บัญชี |

**Webull** ใช้ `python3.11 ../thai-portfolio-review/scripts/review.py webull accounts --confirm-read --json` ใน Terminal เมื่อต้องการอ่านรายชื่อบัญชี เลือก alias ที่รองรับเป็น `THAI_INVESTOR_WEBULL_ALIAS` สำหรับการส่งทุกครั้งและการอ่านเมื่อมีหลายบัญชี Cloud MCP ในสกิลเดิมยังเป็น Non-Trading ส่วน CLI ส่งเลขบัญชีผ่านอาร์กิวเมนต์ของโปรเซส จึงควรใช้บนเครื่องส่วนตัวเท่านั้น

**Settrade** เริ่มด้วยคีย์ทดสอบที่ตั้งทั้ง `SETTRADE_BROKER_ID` และ `SETTRADE_APP_CODE` เป็น `SANDBOX` ใช้ `--route sandbox` เมื่อจะทดลองส่ง บัญชีจริงใช้รหัสโบรกเกอร์ 3 หลักและ App Code ที่ออกให้ SDK อาจตรวจเวลาและเวอร์ชันผ่านเครือข่าย เลือก `--market tfex` ให้ตรงกับตัวแปร สัญญาฝั่ง BUY ใช้ Long และ SELL ใช้ Short จึงต้องเลือก `--position OPEN` หรือ `CLOSE` ให้ชัด

**MT5** ใช้ `MT5_MODE=demo` คู่กับ `--route sandbox` เป็นค่าเริ่มต้นของตัวเชื่อม หรือ `MT5_MODE=real` คู่กับ `--route live` SDK อาจเปิดเทอร์มินัลล่าสุด อย่าสลับบัญชีระหว่างทำงาน ตรวจกฎ netting หรือ hedging ของบัญชีเอง คำสั่งนี้ไม่เลือกปิดสถานะเฉพาะ ticket

## ตรวจการเชื่อมต่อ

```sh
python3.11 scripts/invest.py check --broker settrade
python3.11 scripts/invest.py portfolio --broker settrade --confirm-read --check-only
```

`check` ตรวจการตั้งค่าในเครื่องเท่านั้น `portfolio` อ่านบัญชีที่ตั้งค่าไว้จริง แม้ซ่อนผลด้วย `--check-only` เอาตัวเลือกนี้ออกเพื่อดูเงินสดและจำนวนรายการ หรือใช้ `--details` เมื่อต้องการแสดงสินทรัพย์และจำนวน หน่วยของแต่ละตลาดต่างกัน ห้ามรวมเป็นมูลค่าพอร์ตหรือยอดพร้อมถอนเอง Webull ใช้ผลประเมินจากตัวอ่านเดิม

## ทดลองส่งคำสั่ง

ตัวอย่าง `preview` ต่อไปนี้บันทึกใบคำสั่งจำลองในเครื่อง เลือกใช้ทีละรายการ ไม่มีการดึงราคาตลาด ตรวจยอดเงิน หรือจับคู่จริง

```sh
python3.11 scripts/invest.py preview --broker webull --symbol XYZ --side BUY --quantity 2 --limit 150
python3.11 scripts/invest.py preview --broker settrade --market equity --symbol ABC --side BUY --quantity 100 --limit 10
python3.11 scripts/invest.py preview --broker settrade --market tfex --symbol S50Z99 --side SELL --position CLOSE --quantity 1 --limit 800
python3.11 scripts/invest.py preview --broker bitkub --symbol BTC_THB --side BUY --budget-thb 500 --limit 2000000
python3.11 scripts/invest.py preview --broker innovestx --symbol BTC_THB --side SELL --quantity 0.001 --limit 2000000
python3.11 scripts/invest.py preview --broker mt5 --symbol EURUSD --side BUY --quantity 0.01 --limit 1.05
```

แทน `TICKET` ด้วย `order.id` ของใบที่ต้องการใน `python3.11 scripts/invest.py submit TICKET` โหมด `paper` จำลองที่ราคา Limit โดยไม่มีค่าธรรมเนียมและไม่ปรับพอร์ตจริง ดูรายการล่าสุดด้วย `python3.11 scripts/invest.py journal`

## เปิดการส่งผ่าน API เฉพาะเมื่อพร้อม

1. ตรวจสิทธิ์โบรกเกอร์ สถานะตลาด เงินที่ใช้ได้ สถานะเดิม คำสั่งที่ค้าง และเงื่อนไขหลักประกัน ผู้ใช้ตั้ง `THAI_INVESTOR_ENABLE` ภายนอก Agent ให้ตรงกับ `ชื่อโบรกเกอร์:โหมด` เช่น `settrade:sandbox` หรือ `mt5:sandbox` เลือกได้ครั้งละหนึ่งคู่ ใช้ `live` เฉพาะเมื่อตั้งใจส่งเงินจริง
2. ตั้งเพดานบวกต่อคำสั่งตามหน่วย `THAI_INVESTOR_MAX_USD` สำหรับ Webull หรือ `THAI_INVESTOR_MAX_THB` สำหรับหุ้นไทยและคริปโต วัดที่ราคา Limit หรือเงินตามงบซื้อ Bitkub ก่อนค่าธรรมเนียม กรณีขาย ราคาจับคู่จริงอาจสูงกว่าเพดานที่คำนวณได้ ส่วน TFEX ใช้ `THAI_INVESTOR_MAX_CONTRACTS` และ MT5 ใช้ `THAI_INVESTOR_MAX_LOTS` ทั้งสองวัดเฉพาะจำนวน ยังไม่วัดมูลค่าสัญญาหรือขาดทุนสูงสุด
3. สร้างใบใหม่ด้วย `preview` ระบุ `--route sandbox` หรือ `--route live` ตรวจทุกช่องรวมถึงรหัสอ้างอิงบัญชี ซึ่งผูกกับคีย์ที่ใช้หรือข้อมูลบัญชีแบบย่อ ใบใช้ได้ 5 นาทีและเปลี่ยนโหมดไม่ได้ เมื่อสั่ง `submit` หน้ายืนยันจะเปิดในเบราว์เซอร์เครื่องเดียวกัน ให้เจ้าของบัญชีพิมพ์สัญลักษณ์และกดยืนยันภายใน 2 นาทีและก่อนใบหมดอายุ ห้ามมอบการยืนยันให้ Agent
4. ปิดสิทธิ์ส่งในสภาพแวดล้อมและที่ผู้ให้บริการเมื่อใช้เสร็จ ตรวจรายการที่โบรกเกอร์เองเสมอ `accepted` ยังไม่ยืนยันการจับคู่ คำสั่ง GTC อาจยังค้างอยู่หลังปิดสกิล การแก้ไขหรือยกเลิกคำสั่งที่ส่งไปแล้วทำผ่านโบรกเกอร์

## เมื่อพบข้อผิดพลาด

- `TRADING_DISABLED`, `ORDER_LIMIT_REQUIRED` หรือ `ORDER_LIMIT_EXCEEDED` ให้ตรวจสิทธิ์และเพดานที่ตั้งไว้ ห้ามแบ่งคำสั่งหรือเพิ่มเพดานอัตโนมัติ
- `ACCOUNT_CHANGED`, `ROUTE_MISMATCH` หรือ `MARKET_MISMATCH` ให้หยุดตรวจบัญชีและตลาด `BROWSER_UNAVAILABLE` หรือ `APPROVAL_UNAVAILABLE` ให้ตรวจเบราว์เซอร์เริ่มต้นและสิทธิ์ใช้งาน loopback ในเครื่อง
- `TICKET_USED` หรือ `TICKET_EXPIRED` ให้เปิด `journal` เพื่อตรวจสถานะ ห้ามสร้างใบใหม่โดยพลการ
- หากการส่งขาดตอน พบ `sending`, `unknown`, `RECONCILE_FIRST` หรือ `ORDER_OUTCOME_UNKNOWN` ห้ามส่งซ้ำ ตรวจประวัติคำสั่งและรายการจับคู่กับผู้ให้บริการก่อน ใช้ `reconcile TICKET --verified-at-broker --outcome filled` เมื่อผู้ใช้ตรวจยืนยันแล้วเท่านั้น เลือก `open`, `cancelled`, `rejected` หรือ `not_sent` ตามผลจริง รายการ `sending` ที่ค้างต้องรออย่างน้อย 5 นาที ผลนี้เป็นบันทึกของผู้ใช้ ไม่แก้คำสั่งที่โบรกเกอร์

ฐานข้อมูล `~/.thai-investor/journey.db` เก็บข้อมูลส่วนตัวโดยไม่เข้ารหัส รวมยอดที่บันทึกและประวัติคำสั่ง ไม่มีช่องเก็บคีย์หรือ PIN ให้ใช้บัญชีระบบปฏิบัติการส่วนตัว จำกัดสิทธิ์โฟลเดอร์ และตรวจการสำรองข้อมูล การลบสกิลไม่ลบฐานข้อมูลหรือเพิกถอนสิทธิ์ที่โบรกเกอร์
