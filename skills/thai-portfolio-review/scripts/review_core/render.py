"""Safe, minimal output. A local report never echoes amounts to the terminal."""

import json
import os
import sys
from pathlib import Path

from .csv_input import InputError


HINTS = {
    "MISSING_FX": "เติมอัตราบาทต่อดอลลาร์ ณ เวลาของรายการ",
    "INCONSISTENT_FX": "ตรวจอัตรา USD ในภาพพอร์ตเดียวกันให้ตรงกัน",
    "MISSING_ACCOUNT": "ตรวจบัญชีที่ขาดก่อนเทียบยอดรวม",
    "ZERO_TOTAL": "ยอดรวมเป็นศูนย์ จึงหาสัดส่วนไม่ได้",
    "FLOW_COVERAGE_UNKNOWN": "ตรวจรายการฝากถอนภายนอกให้ครบก่อนสรุปผลสุทธิ",
    "HOLDINGS_CHANGED": "รายการถือครองเปลี่ยน ต้องตรวจประวัติระหว่างงวด",
    "UNRECONCILED_CASH": "การเปลี่ยนแปลงของเงินสดไม่ตรงกับรายการฝากถอน",
    "ACTIVITY_UNKNOWN": "ยืนยันการถือคงที่และกิจกรรมระหว่างงวดก่อนแยกผลราคาและค่าเงิน",
}


def encode(result):
    return json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)


def number(value):
    if value is None:
        return "–"
    whole, fraction = value.split(".")
    sign = "−" if whole.startswith("-") else ""
    return f"{sign}{abs(int(whole)):,}.{fraction}"


def _webull_report(result):
    if result.get("check_only"):
        return encode(result)
    mode = "ข้อมูลสมมติ" if result["mode"] == "webull_demo" else "ข้อมูลจาก Webull"
    lines = [f"# Webull Thailand · {mode}", ""]
    if result["received_at"]:
        lines.append(f"ดึงข้อมูลเมื่อ {result['received_at']} เวลาไทย ราคาที่ได้รับอาจมีความล่าช้า")
    if result["status"] == "partial":
        lines += ["ยังสรุปยอดไม่ได้ ตรวจสอบข้อมูลและขอบเขตบัญชี", *result["warnings"]]
        if result.get("broker_values"):
            lines.append(
                "มูลค่าหลักทรัพย์ตามราคาที่ได้รับต่างจากยอดของโบรกเกอร์ แสดงเฉพาะยอดที่โบรกเกอร์รายงานแยกสกุล"
            )
            for currency, book in result["broker_values"].items():
                lines.append(
                    f"- {currency} เงินสด {number(book['cash'])} หลักทรัพย์ {number(book['securities'])} ส่วนต่างราคาคำนวณลบยอดโบรกเกอร์ {number(book['price_difference'])}"
                )
        return "\n".join(lines)
    for currency, book in result["native"].items():
        lines += [
            "",
            f"## {currency} · รวม {number(book['total'])}",
            f"- เงินสด {number(book['cash'])} {currency}",
            f"- หลักทรัพย์ {number(book['securities'])} {currency} จำนวน {book['positions']} รายการ",
        ]
        if book["cash_pct"] is not None:
            lines.append(
                f"- สัดส่วนในสกุลนี้ เงินสด {book['cash_pct']}% หลักทรัพย์ {book['securities_pct']}%"
            )
        if book["largest_position_pct"] is not None:
            lines.append(f"- หลักทรัพย์ที่มีน้ำหนักสูงสุด {book['largest_position_pct']}%")
    for row in result.get("instruments", []):
        lines.append(
            f"- {row['symbol']} · {row['quantity']} × {row['last_price']} = {number(row['value'])} {row['currency']}"
        )
    if result["total"] is not None:
        lines += ["", f"รวมเป็นเงินบาท {number(result['total'])} บาท"]
        if result["usd_thb"]:
            lines.append(f"ใช้อัตราที่ผู้ใช้ระบุ {result['usd_thb']} บาทต่อ USD")
    else:
        lines.append("ยังไม่รวมเป็นบาท เพราะยังไม่ได้ระบุอัตราบาทต่อดอลลาร์")
    lines += ["", "ภาพพอร์ต ณ จุดเวลาเดียว ใช้เพื่อการศึกษา ไม่ใช่คำแนะนำการลงทุน"]
    return "\n".join(lines)


def report(result):
    if result.get("mode") in ("webull_live", "webull_cloud", "webull_demo"):
        return _webull_report(result)
    if "base_currency" not in result:
        return encode(result)
    label = {"synthetic": "ตัวอย่างสมมติ", "scenario": "จำลองจากตัวอย่าง", "file": "ตามไฟล์ที่เลือก"}[
        result["mode"]
    ]
    lines = [f"# ตรวจพอร์ตเป็นเงินบาท · {label}", ""]
    if "period" in result:
        lines += [" → ".join(result["period"]), ""]
        for key, text in (
            ("opening", "มูลค่าต้นงวด"),
            ("closing", "มูลค่าปลายงวด"),
            ("change", "ยอดเปลี่ยน"),
            ("external_net", "เงินเข้าภายนอกสุทธิ"),
            ("after_flows", "ผลหลังหักเงินเข้าออก"),
        ):
            lines.append(f"- {text} {number(result[key])} บาท")
        if result["method"]:
            parts = result["components"]
            lines += [
                "",
                "คิดผลราคาก่อนค่าเงิน โดยถือจำนวนหน่วยคงที่",
                f"- ผลราคา {number(parts['price'])} บาท",
                f"- ผลค่าเงิน {number(parts['fx'])} บาท",
            ]
        if "scenario_delta" in result:
            lines += [
                f"- สมมติอัตราปลายงวด {result['end_usd_thb']} บาทต่อ USD",
                f"- ส่วนต่างจากตัวอย่างเดิม {number(result['scenario_delta'])} บาท",
            ]
        books = [result["start"], result["end"]]
    else:
        books = [result]
    for book in books:
        lines += ["", f"## {book['as_of']}", "", f"รวม {number(book['total'])} บาท", ""]
        for ccy, value in book.get("native_subtotals", {}).items():
            lines.append(f"- ยอดในสกุลเดิม {number(value)} {ccy}")
        for account, value in (book.get("by_account") or {}).items():
            lines.append(f"- บัญชี {account} รวม {number(value)} บาท")
        for group, value in (book.get("by_market") or {}).items():
            pct = (book["weights_pct"] or {}).get(group)
            lines.append(f"- {group} {number(value)} บาท" + (f" ({pct}%)" if pct else ""))
        for item in book.get("instruments") or []:
            pct = item["weight_pct"]
            lines.append(
                f"- {item['market']} / {item['asset_id']} {number(item['value'])} บาท"
                + (f" ({pct}%)" if pct else "")
            )
    if result["warnings"]:
        lines += ["", "## ข้อมูลที่ต้องตรวจเพิ่ม", ""]
        for w in result["warnings"]:
            row = f" แถว {w['row']}" if "row" in w else ""
            lines.append(f"- {w['code']}{row} · {HINTS[w['code']]}")
    if result.get("evidence"):
        lines += ["", "## ที่มา", ""]
    for name, items in result.get("evidence", {}).items():
        if items:
            lines.append(f"- {name} · " + ", ".join(items))
    return "\n".join(
        lines
        + [
            "",
            "แสดงจำนวนเงินบาทตามขอบเขตที่ระบุ ขีดหมายถึงข้อมูลไม่พอ",
            "เพื่อการศึกษาและวิจัย ไม่ใช่คำแนะนำการลงทุน",
        ]
    )


def local_report(path, result):
    target = Path(path)
    if (
        target.suffix.lower() != ".md"
        or str(path).startswith(("//", "\\\\"))
        or "://" in str(path)
        or target.is_symlink()
    ):
        raise InputError("UNSAFE_REPORT")
    target = target.absolute()
    if sys.platform == "darwin" and target.parts[1:2] in (("tmp",), ("var",)):
        target = Path("/private", *target.parts[1:])
    try:
        if target.parent.resolve(strict=True) != Path(os.path.abspath(target.parent)):
            raise InputError("UNSAFE_REPORT")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(target, flags, 0o600), "w", encoding="utf-8") as out:
            out.write(report(result) + "\n")
    except FileExistsError:
        raise InputError("REPORT_EXISTS") from None
    except (OSError, ValueError):
        raise InputError("REPORT_WRITE_FAILED") from None
