"""Local plan, checkpoints and one-shot ticket storage, independent of broker logins."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_UP
import json
import os
from pathlib import Path
import re
import sqlite3

from .broker_common import BrokerError

BANGKOK = timezone(timedelta(hours=7))


def now():
    return datetime.now(BANGKOK).replace(microsecond=0)


def connect(create=False):
    folder = Path.home() / ".thai-investor"
    path = folder / "journey.db"
    if folder.is_symlink() or path.is_symlink():
        raise BrokerError("UNSAFE_STORAGE")
    if not create and not path.exists():
        return None
    folder.mkdir(mode=0o700, exist_ok=True)
    if os.name == "posix":
        for item in (folder, path):
            if item.exists():
                meta = item.stat()
                if meta.st_uid != os.getuid() or meta.st_mode & 0o077:
                    raise BrokerError("UNSAFE_STORAGE")
    if not path.exists():
        path.touch(mode=0o600, exist_ok=False)
    db = sqlite3.connect(path)
    db.execute("PRAGMA trusted_schema=OFF")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS profile(key TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS checkpoints(at TEXT, balance TEXT, tag TEXT);
        CREATE TABLE IF NOT EXISTS tickets(
            id TEXT PRIMARY KEY, created INTEGER, payload TEXT, status TEXT, updated INTEGER
        );
    """)
    return db


def get(db, key):
    row = db.execute("SELECT data FROM profile WHERE key=?", (key,)).fetchone() if db else None
    return json.loads(row[0]) if row else None


def save(db, key, data):
    with db:
        db.execute("INSERT OR REPLACE INTO profile VALUES (?,?)", (key, json.dumps(data)))


def baht(value):
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,14})(?:\.[0-9]{1,2})?", value):
        raise BrokerError("INVALID_BAHT")
    return f"{Decimal(value):.2f}"


def plan(db, args):
    target = baht(args.target_thb)
    if not Decimal(target) or not 1 <= args.months <= 1200:
        raise BrokerError("INVALID_GOAL")
    start = now()
    year, month = divmod(start.month - 1 + args.months, 12)
    data = dict(
        goal=args.goal,
        target_thb=target,
        monthly_thb=baht(args.monthly_thb),
        risk=args.risk,
        deadline=f"{start.year + year}-{month + 1:02}",
    )
    previous = get(db, "plan")
    if previous and previous["goal"] != args.goal:
        # Older savings may be earmarked for a different goal. Keep the rows
        # but do not silently carry that capital over to the new plan.
        data["after_row"] = db.execute(
            "SELECT COALESCE(MAX(rowid), 0) FROM checkpoints"
        ).fetchone()[0]
    elif previous:
        data["after_row"] = previous.get("after_row", 0)
    save(db, "plan", data)
    data.pop("after_row", None)
    return {"status": "planned", "plan": data, "next": "checkpoint"}


def checkpoint(db, args):
    with db:
        db.execute(
            "INSERT INTO checkpoints VALUES (?,?,?)",
            (now().isoformat(), baht(args.current_thb), args.tag),
        )
    return {"status": "recorded", "next": "review"}


def review(db):
    data = get(db, "plan")
    after = data.pop("after_row", 0) if data else 0
    recent = [
        dict(at=at, current_thb=value, tag=tag)
        for at, value, tag in db.execute(
            "SELECT * FROM checkpoints WHERE rowid > ? ORDER BY rowid DESC LIMIT 12", (after,)
        )
    ]
    result = {"status": "ready", "plan": data, "checkpoints": recent}
    if not data or not recent:
        return {**result, "next": "plan" if not data else "checkpoint"}
    year, month = map(int, data["deadline"].split("-"))
    today = now()
    months = max(0, (year - today.year) * 12 + month - today.month)
    target = Decimal(data["target_thb"])
    current = Decimal(recent[0]["current_thb"])
    gap = max(Decimal(0), target - current)
    projected = current + Decimal(data["monthly_thb"]) * months
    return {
        **result,
        "latest": recent[0],
        "months_left": months,
        "progress_pct": f"{100 * current / target:.2f}",
        "required_monthly_thb": str((gap / months).quantize(Decimal("0.01"), rounding=ROUND_UP))
        if months
        else None,
        "gap_after_contributions_thb": f"{max(0, target - projected):.2f}",
        "projection_thb": f"{projected:.2f}",
        "assumptions": "Latest self-reported balance plus monthly contributions from next month. "
        "No returns, withdrawals, inflation, fees or tax. Balance changes are not P&L.",
    }
