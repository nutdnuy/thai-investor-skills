"""One synchronized snapshot per timestamp, using exact base-10 arithmetic."""

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from .csv_input import InputError


ZERO = Decimal(0)


def money(value):
    if value is None:
        return None
    cents = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return format(cents or Decimal("0.00"), "f")


def warning(code, **fields):
    return {"code": code, **fields}


def group_positions(rows):
    groups = defaultdict(dict)
    seen = set()
    for row in rows:
        key = tuple(row[field] for field in ("account_alias", "market", "asset_id", "currency"))
        book = groups[row["as_of"]]
        identity = (row["as_of"], key[0], key[1], key[2].casefold())
        if identity in seen:
            raise InputError("DUPLICATE_POSITION", row["row"])
        seen.add(identity)
        book[key] = row
    return dict(sorted(groups.items()))


def value_book(book, expected_accounts=None):
    """Keep partial native totals visible. Suppress total and percentages on gaps."""
    native, markets, accounts = (defaultdict(Decimal) for _ in range(3))
    instruments = defaultdict(Decimal)
    known = set()
    warnings = []
    rates = set()
    time = next(iter(book.values()))["as_of"]
    for (account, market, _, currency), row in book.items():
        known.add(account)
        quantity = row["quantity"]
        value = quantity * row["price"]
        native[currency] += value
        fx = row["fx_to_thb"]
        if fx is None:
            warnings.append(
                warning(
                    "MISSING_FX",
                    account=account,
                    row=row["row"],
                    field="fx_to_thb",
                    as_of=time.isoformat(),
                )
            )
            continue
        if currency == "USD":
            rates.add(fx)
        markets[market] += value * fx
        instruments[market, row["asset_id"].upper()] += value * fx
        accounts[account] += value * fx
    if len(rates) > 1:
        warnings.append(warning("INCONSISTENT_FX", as_of=time.isoformat()))
    for alias in sorted((expected_accounts or set()) - known):
        warnings.append(warning("MISSING_ACCOUNT", account=alias, as_of=time.isoformat()))
    total = None if warnings else sum(markets.values(), ZERO)
    weights = None
    if total:
        weights = {k: money(v * 100 / total) for k, v in sorted(markets.items())}
    elif total == 0:
        warnings.append(warning("ZERO_TOTAL"))

    def amounts(mapping):
        return {k: money(v) for k, v in sorted(mapping.items())}

    details = (
        [
            {
                "market": market,
                "asset_id": asset,
                "value": money(value),
                "weight_pct": money(value * 100 / total) if total else None,
            }
            for (market, asset), value in sorted(
                instruments.items(), key=lambda item: (-item[1], item[0])
            )
        ]
        if total is not None
        else None
    )
    result = {
        "as_of": time.isoformat(),
        "total": money(total),
        "native_subtotals": amounts(native),
        "weights_pct": weights,
        "by_account": amounts(accounts) if total is not None else None,
        "by_market": amounts(markets) if total is not None else None,
        "rows": len(book),
        "warnings": warnings,
        "instruments": details,
    }
    return result, total


def source_evidence(rows):
    """Use logical role references instead of exposing the source paths."""
    return {
        "positions": [f"positions.csv#{r['row']}" for r in rows],
        "rates": [
            f"positions.csv#{r['row']} {r['source_time']} "
            f"{r['currency']} {r['fx_to_thb'] if r['fx_to_thb'] is not None else 'unknown'}"
            for r in rows
        ],
    }


def snapshot(rows, day=None):
    groups = group_positions(rows)
    selected = [book for t, book in groups.items() if day is None or t.date().isoformat() == day]
    if len(selected) != 1:
        raise InputError("SELECT_ONE_SNAPSHOT")
    book = selected[0]
    result, _ = value_book(book, {r["account_alias"] for r in rows})
    return {
        **result,
        "status": "partial" if result["warnings"] else "complete",
        "evidence": source_evidence(book.values()),
    }
