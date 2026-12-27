"""Thai Investor. No arguments opens the first-run flow without contacting a broker."""

import argparse
from decimal import localcontext
import json
import os
from pathlib import Path
import sqlite3
import sys

if sys.version_info < (3, 11):
    sys.exit("Python 3.11+ required. Try python3.11 or py -3.11.")

sys.dont_write_bytecode = True
# The kit ships the unchanged, pinned Webull reader as an adjacent skill.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "thai-portfolio-review" / "scripts"))

from invest_core import VERSION, brokers, journey, orders  # noqa: E402
from invest_core.broker_common import BrokerError  # noqa: E402


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise BrokerError("INVALID_ARGUMENTS")


def parse(argv):
    parser = Parser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="command")
    for name in (
        "start",
        "demo",
        "onboard",
        "plan",
        "checkpoint",
        "review",
        "check",
        "portfolio",
        "preview",
        "submit",
        "journal",
        "reconcile",
    ):
        p = sub.add_parser(name, allow_abbrev=False)
        p.add_argument("--json", action="store_true", help="JSON is the default")
        if name in ("onboard", "check", "portfolio", "preview"):
            choices = [*brokers.REQUIRED, "none"] if name == "onboard" else brokers.REQUIRED
            p.add_argument("--broker", choices=choices, required=name == "onboard")
        if name == "plan":
            p.add_argument(
                "--goal",
                choices=("home", "education", "retirement", "reserve", "growth", "other"),
                required=True,
            )
            p.add_argument("--target-thb", required=True)
            p.add_argument("--months", type=int, required=True)
            p.add_argument("--monthly-thb", required=True)
            p.add_argument("--risk", choices=("low", "medium", "high", "unsure"), required=True)
        if name == "checkpoint":
            p.add_argument("--current-thb", required=True)
            p.add_argument(
                "--tag", choices=("review", "deposit", "withdrawal", "rebalance"), default="review"
            )
        if name == "portfolio":
            p.add_argument("--confirm-read", action="store_true")
            group = p.add_mutually_exclusive_group()
            group.add_argument("--details", action="store_true")
            group.add_argument("--check-only", action="store_true")
        if name == "preview":
            p.add_argument("--route", choices=("paper", "sandbox", "live"), default="paper")
            p.add_argument("--symbol", required=True)
            p.add_argument("--side", choices=("BUY", "SELL"), required=True)
            qty = p.add_mutually_exclusive_group(required=True)
            qty.add_argument("--quantity")
            qty.add_argument("--budget-thb")
            p.add_argument("--limit", required=True)
            p.add_argument("--market", choices=("equity", "tfex"))
            p.add_argument("--position", choices=("OPEN", "CLOSE"))
        if name in ("submit", "reconcile"):
            p.add_argument("ticket")
        if name == "reconcile":
            p.add_argument(
                "--outcome",
                choices=("filled", "cancelled", "rejected", "open", "not_sent"),
                required=True,
            )
            p.add_argument("--verified-at-broker", action="store_true")
    return parser.parse_args(argv)


def run(args):
    action = args.command or "start"
    if action == "demo":
        sample = orders.quote("webull", "paper", "US-DEMO", "BUY", "2", None, "150", None, None, {})
        return {
            "status": "simulated",
            "synthetic": True,
            "sent": False,
            "network": False,
            "order": sample,
            "fees_included": False,
        }
    db = journey.connect(create=action == "onboard")
    try:
        default = journey.get(db, "broker")
        if action == "start":
            return {
                "status": "ready" if default else "onboarding",
                "version": VERSION,
                "broker": default,
                "brokers": list(brokers.REQUIRED),
                "default_route": "paper",
                "network": False,
                "next": "plan / check / preview" if default else "demo / onboard",
                "message": "เลือกเป้าหมายและโบรกเกอร์ หรือลองตัวอย่างโดยไม่ใช้บัญชี"
                if not default
                else "ตรวจแผน ดูพอร์ต หรือจำลองคำสั่งได้",
            }
        if action == "onboard":
            journey.save(db, "broker", args.broker)
            return {
                "status": "ready",
                "broker": args.broker,
                "default_route": "paper",
                "account_access_tested": False,
                "next": "plan / check / preview",
            }
        if default != "none" and default not in brokers.REQUIRED:
            raise BrokerError("ONBOARD_FIRST")
        broker = getattr(args, "broker", None) or default
        if action == "plan":
            return journey.plan(db, args)
        if action == "checkpoint":
            return journey.checkpoint(db, args)
        if action == "review":
            return journey.review(db)
        if action == "journal":
            return orders.journal(db)
        if action == "reconcile":
            return orders.reconcile(db, args)
        if action in ("check", "portfolio", "preview") and broker not in brokers.REQUIRED:
            raise BrokerError("CHOOSE_BROKER")
        if action == "check":
            return brokers.check(broker, os.environ)
        if action == "portfolio":
            return brokers.portfolio(broker, os.environ, args)
        if action == "preview":
            return orders.preview(db, args, broker, os.environ)
        if action == "submit":
            return orders.submit(db, args.ticket, os.environ)
        raise BrokerError("INVALID_ARGUMENTS")
    finally:
        if db is not None:
            db.close()


def main(argv):
    try:
        with localcontext() as ctx:
            ctx.prec = 96
            result = run(parse(argv))
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
        return 0
    except BrokerError as exc:
        code = exc.code
    except (sqlite3.Error, OSError):
        code = "LOCAL_STORAGE_ERROR"
    except (Exception, KeyboardInterrupt):
        code = "OPERATION_FAILED"
    # Never echo exception text, command lines, SDK output or credentials.
    print(
        json.dumps(
            {
                "status": "unknown" if code == "ORDER_OUTCOME_UNKNOWN" else "blocked",
                "error": code,
                "guide": "references/brokers.md",
            }
        )
    )
    return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
