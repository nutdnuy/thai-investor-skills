"""THB portfolio review with optional Webull TH reads. All paths except the demo are explicitly supplied."""

import argparse
from decimal import Decimal, localcontext
from pathlib import Path
import sys

if sys.version_info < (3, 11):
    sys.exit("Python 3.11+ required. Try python3.11 or py -3.11.")

sys.dont_write_bytecode = True

# The version check precedes importing modules with Python 3.11 syntax.
from review_core import VERSION, webull_th
from review_core.csv_input import InputError, NUMBER, inspect_headers, read_flows, read_positions
from review_core.reconcile import compare
from review_core.render import encode, local_report, report
from review_core.valuation import money, snapshot


DEMO = Path(__file__).resolve().parents[1] / "assets" / "demo"


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        raise InputError("INVALID_ARGUMENTS")


def parse(argv):
    parser = Arguments(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)
    webull_th.register(sub)
    for action in ("demo", "doctor", "inspect", "snapshot", "compare"):
        p = sub.add_parser(action, allow_abbrev=False)
        out = p.add_mutually_exclusive_group()
        out.add_argument("--json", action="store_true", help="Emit machine-readable output")
        if action in ("demo", "snapshot", "compare"):
            out.add_argument(
                "--local-report", metavar="NEW.md", help="Write privately, no values in stdout"
            )
            scope_out = p.add_mutually_exclusive_group()
            scope_out.add_argument(
                "--summary-only", action="store_true", help="Omit identifiers and row evidence"
            )
            if action == "snapshot":
                scope_out.add_argument(
                    "--total-only", action="store_true", help="Only the total and timestamp"
                )
        if action in ("inspect", "snapshot", "compare"):
            p.add_argument("--positions", required=True)
        if action == "inspect":
            p.add_argument("--headers-only", action="store_true", required=True)
        if action == "demo":
            p.add_argument("--end-usd-thb", help="Replace the synthetic closing rate only")
        if action == "snapshot":
            p.add_argument("--as-of", help="Select one YYYY-MM-DD in Bangkok time")
        if action == "compare":
            p.add_argument("--flows", help="Deposits and withdrawals in THB")
            p.add_argument("--manifest", help="Optional coverage assertions for both snapshots")
            scope = p.add_mutually_exclusive_group()
            scope.add_argument(
                "--flows-complete", action="store_true", help="Affirm complete external flows"
            )
            scope.add_argument(
                "--no-external-flows", action="store_true", help="Affirm no deposits or withdrawals"
            )
            p.add_argument(
                "--constant-holdings",
                action="store_true",
                help="Affirm unchanged exposure and no non-flow activity during the entire period",
            )
    return parser.parse_args(argv)


def demo(rate):
    rows = read_positions(DEMO / "positions.csv")
    flows = read_flows(DEMO / "flows.csv")
    manifest = DEMO / "manifest.json"
    original = compare(rows, flows, manifest)
    if rate is None:
        return original
    if not NUMBER.fullmatch(rate) or "," in rate or Decimal(rate) <= 0:
        raise InputError("INVALID_RATE")
    ending = max(row["as_of"] for row in rows)
    for row in rows:
        if row["as_of"] == ending and row["currency"] == "USD":
            row["fx_to_thb"] = Decimal(rate)
    changed = compare(rows, flows, manifest)
    return {
        **changed,
        "end_usd_thb": rate,
        "original_closing": original["closing"],
        "scenario_delta": money(Decimal(changed["closing"]) - Decimal(original["closing"])),
    }


def run(args):
    if args.command == "webull":
        return webull_th.run(args)
    if args.command == "doctor":
        needed = ["manifest.json", "positions.csv", "flows.csv", "one-day-th.csv"]
        if not all((DEMO / n).is_file() for n in needed):
            raise InputError("INCOMPLETE_INSTALL")
        return {
            "status": "ready",
            "version": VERSION,
            "python": sys.version.split()[0],
            "schema_version": "1.0",
            "network": False,
            "broker_access": False,
        }
    if args.command == "inspect":
        return inspect_headers(args.positions)
    mode = "file"
    if args.command == "demo":
        mode = "scenario" if args.end_usd_thb is not None else "synthetic"
        result = demo(args.end_usd_thb)
    else:
        rows = read_positions(args.positions)
        if args.command == "snapshot":
            result = snapshot(rows, args.as_of)
        else:
            if args.flows_complete and not args.flows:
                raise InputError("MISSING_FLOWS_FILE")
            flows = read_flows(args.flows) if args.flows else None
            result = compare(
                rows,
                flows,
                args.manifest,
                flows_complete=args.flows_complete,
                no_external_flows=args.no_external_flows,
                constant_holdings=args.constant_holdings,
            )
    response = {"schema_version": "1.0", "mode": mode, "base_currency": "THB", **result}
    if args.summary_only or getattr(args, "total_only", False):
        response["evidence"] = {}
        for book in [response, response.get("start", {}), response.get("end", {})]:
            book.pop("by_account", None)
            book.pop("instruments", None)
            for w in book.get("warnings", []):
                for key in ("account", "row", "rows"):
                    w.pop(key, None)
    if getattr(args, "total_only", False):
        response = {
            key: response[key]
            for key in (
                "schema_version",
                "mode",
                "base_currency",
                "status",
                "as_of",
                "total",
                "warnings",
            )
        }
    return response


def main(argv):
    try:
        args = parse(argv)
        with localcontext() as ctx:
            ctx.prec = 96
            result = run(args)
        if getattr(args, "local_report", None):
            local_report(args.local_report, result)
            print("REPORT_SAVED", result["status"])
        else:
            print(encode(result) if args.json else report(result))
        return 0
    except InputError as err:
        error = {key: val for key, val in vars(err).items() if val is not None}
        payload = {"status": "blocked", "error": error}
        if "--json" in argv:
            print(encode(payload))
        else:
            print(err.code, "See references/recovery.md", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
