"""Separate account value changes, external deposits, and holding-period effects."""

import json
from datetime import datetime

from .csv_input import InputError, safe_read
from .valuation import ZERO, group_positions, money, source_evidence, value_book, warning


ACTIVITY = (
    "trades",
    "dividends",
    "corporate_actions",
    "taxes",
    "fees",
    "other_activity",
    "inter_account_transfers",
)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError("INVALID_MANIFEST")
        result[key] = value
    return result


def coverage_for(path, period, accounts):
    """Treat the manifest as assertions only. No paths in the document are opened."""
    try:
        doc = json.loads(safe_read(path), object_pairs_hook=_unique)
        declared = [datetime.fromisoformat(t) for t in doc["period"]]
        members = doc["accounts"]
        coverage = doc["coverage"]
        if (
            doc["schema_version"] != "1.0"
            or doc["base_currency"] != "THB"
            or doc["timezone"] != "Asia/Bangkok"
            or declared != period
            or not isinstance(members, list)
            or set(members) != accounts
            or len(members) != len(accounts)
            or not isinstance(coverage, dict)
        ):
            raise InputError("INVALID_MANIFEST")
        if coverage.get("holdings") != "complete" or coverage.get("liabilities") != "none":
            raise InputError("INCOMPLETE_SCOPE")
        return coverage
    except (ValueError, KeyError, TypeError, RecursionError):
        raise InputError("INVALID_MANIFEST") from None


def external_net(flows, period, accounts):
    seen = set()
    net = ZERO
    for row in flows:
        key = (row["account_alias"], row["flow_id"])
        if key in seen:
            raise InputError("DUPLICATE_FLOW", row["row"], "flow_id")
        if not period[0] < row["at"] <= period[1] or key[0] not in accounts:
            raise InputError("FLOW_OUTSIDE_SCOPE", row["row"])
        seen.add(key)
        net += row["amount"] if row["kind"] == "deposit" else -row["amount"]
    return net


def _attribute(start, end, after, fixed, warnings):
    empty = {"price": None, "fx": None, "unexplained": money(after)}
    if after is None:
        return empty
    changed = []
    for key in sorted(start.keys() | end.keys()):
        if key[1] == "CASH" and key[3] == "THB":
            continue
        a, b = start.get(key), end.get(key)
        if not a or not b or a["quantity"] != b["quantity"]:
            changed.append([r["row"] for r in (a, b) if r])
    if changed:
        warnings.append(warning("HOLDINGS_CHANGED", rows=changed[:20]))
        return empty
    if not fixed:
        warnings.append(warning("ACTIVITY_UNKNOWN"))
        return empty
    price, fx = ZERO, ZERO
    for key, a in start.items():
        if key[1] == "CASH" and key[3] == "THB":
            continue
        b = end[key]
        price += a["quantity"] * (b["price"] - a["price"]) * a["fx_to_thb"]
        fx += a["quantity"] * b["price"] * (b["fx_to_thb"] - a["fx_to_thb"])
    residual = after - price - fx
    if residual:
        warnings.append(warning("UNRECONCILED_CASH", difference=money(residual)))
        return empty
    return {"price": money(price), "fx": money(fx), "unexplained": money(residual)}


def compare(
    rows,
    flows=None,
    manifest=None,
    *,
    flows_complete=False,
    no_external_flows=False,
    constant_holdings=False,
):
    groups = group_positions(rows)
    if len(groups) != 2:
        raise InputError("NEED_TWO_SNAPSHOTS")
    period = list(groups)
    start, end = groups.values()
    accounts = {r["account_alias"] for r in rows}
    if manifest:
        if flows_complete or no_external_flows or constant_holdings:
            raise InputError("CONFLICTING_ASSERTIONS")
        coverage = coverage_for(manifest, period, accounts)
        flows_complete = coverage.get("external_cashflows") == "complete"
        no_external_flows = coverage.get("external_cashflows") == "none"
        constant_holdings = all(coverage.get(k) == "none" for k in ACTIVITY)
    if no_external_flows and (flows or flows_complete):
        raise InputError("CONFLICTING_ASSERTIONS")
    a, opening = value_book(start, accounts)
    b, closing = value_book(end, accounts)
    warnings = a["warnings"] + b["warnings"]
    change = closing - opening if opening is not None and closing is not None else None
    net = external_net(flows or [], period, accounts)
    if not (no_external_flows or (flows is not None and flows_complete)):
        net = None
        warnings.append(warning("FLOW_COVERAGE_UNKNOWN"))
    after = change - net if change is not None and net is not None else None
    components = _attribute(start, end, after, constant_holdings, warnings)
    evidence = source_evidence(rows)
    return {
        "status": "partial" if warnings else "complete",
        "period": [t.isoformat() for t in period],
        "coverage": {
            "accounts": len(accounts),
            "accepted_rows": len(rows) + len(flows or []),
            "rejected_rows": 0,
            "flows_confirmed": net is not None,
            "constant_holdings_confirmed": constant_holdings,
        },
        "start": a,
        "end": b,
        "opening": money(opening),
        "closing": money(closing),
        "change": money(change),
        "external_net": money(net),
        "after_flows": money(after),
        "components": components,
        "method": "price_then_fx_constant_units" if components["price"] is not None else None,
        "evidence": {
            **evidence,
            "fx": [ref for ref, r in zip(evidence["positions"], rows) if r["currency"] == "USD"],
            "external_net": [f"flows.csv#{f['row']}" for f in flows or []],
        },
        "warnings": warnings,
    }
