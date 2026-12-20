#!/usr/bin/env python3
"""Reconcile a month of store, gateway, refund, COD and bank exports.

The default reporting month is inferred from store_orders.csv. Use --month
and --snapshot-cutoff to process a later month without changing this code.
All financial calculations use Decimal and all timestamps are normalized to IST.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Iterable
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
UTC = ZoneInfo("UTC")
CENT = Decimal("0.01")
ZERO = Decimal("0.00")
CSV_FIELDS = ["issue_type", "order_id", "payment_id", "amount", "explanation"]


def money(value) -> Decimal:
    """Convert a source amount to a 2-decimal INR value."""
    if value is None or value == "":
        return ZERO
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def parse_ist(value: str | None) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        for fmt in ("%d-%m-%Y %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y"):
            try:
                parsed = datetime.strptime(text, fmt)
                break
            except ValueError:
                parsed = None
        if parsed is None:
            raise ValueError(f"Unsupported date/time value: {value!r}")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=IST)
    return parsed.astimezone(IST)


def parse_day(value: str | None) -> date | None:
    parsed = parse_ist(value)
    return parsed.date() if parsed else None


def in_month(value: datetime | None, start: datetime, end: datetime) -> bool:
    return value is not None and start <= value < end


def add_exception(rows: list[dict], issue_type: str, order_id: str, payment_id: str,
                  amount: Decimal, explanation: str) -> None:
    value = money(amount)
    if value <= ZERO:
        return
    rows.append({
        "issue_type": issue_type,
        "order_id": order_id or "",
        "payment_id": str(payment_id or ""),
        "amount": f"{value:.2f}",
        "explanation": " ".join(explanation.strip().split()),
    })


def infer_period(orders: list[dict[str, str]]) -> str:
    created = [parse_ist(row.get("created_at")) for row in orders]
    dates = [value for value in created if value]
    if not dates:
        raise ValueError("Cannot infer reporting month: store_orders.csv has no created_at values")
    return min(dates).strftime("%Y-%m")


def parse_period(period: str) -> tuple[datetime, datetime]:
    try:
        first_day = datetime.strptime(period, "%Y-%m").date().replace(day=1)
    except ValueError as exc:
        raise ValueError("--month must be YYYY-MM") from exc
    if first_day.month == 12:
        next_day = date(first_day.year + 1, 1, 1)
    else:
        next_day = date(first_day.year, first_day.month + 1, 1)
    return (datetime.combine(first_day, time.min, IST),
            datetime.combine(next_day, time.min, IST))


def infer_cutoff(data_dir: Path, bank_rows: list[dict[str, str]], cod_rows: list[dict[str, str]],
                 rp_settlements: list[dict[str, str]], cf_settlements: list[dict[str, str]]) -> datetime:
    candidates: list[date] = []
    for row in bank_rows:
        day = parse_day(row.get("date"))
        if day:
            candidates.append(day)
    for row in cod_rows:
        day = parse_day(row.get("remittance_date"))
        if day:
            candidates.append(day)
    for row in rp_settlements:
        day = parse_day(row.get("settled_on"))
        if day:
            candidates.append(day)
    for row in cf_settlements:
        day = parse_day(row.get("settlement_date"))
        if day:
            candidates.append(day)
    if not candidates:
        raise ValueError("Cannot infer snapshot cutoff from bank, settlement or COD data")
    return datetime.combine(max(candidates), time(23, 59, 59), IST)


def bank_reference_credits(rows: list[dict[str, str]], cutoff: datetime) -> dict[str, Decimal]:
    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for row in rows:
        day = parse_day(row.get("date"))
        if not day or day > cutoff.date() or not row.get("credit"):
            continue
        parts = (row.get("narration") or "").split("/")
        if len(parts) >= 2 and parts[0].upper() in ("NEFT", "IMPS"):
            totals[parts[1]] += money(row["credit"])
    return dict(totals)


def settle_batch_net(rows: Iterable[dict], gateway: str) -> dict[str, dict]:
    batches: dict[str, dict] = defaultdict(lambda: {"net": ZERO, "settlement_id": "", "date": None})
    for row in rows:
        if gateway == "razorpay":
            reference = str(row["utr"])
            # Razorpay exports all money fields in paise.
            net = (Decimal(row["amount"]) - Decimal(row["fee"]) - Decimal(row["tax"])) / Decimal(100)
            settlement_id = str(row["settlement_id"])
            settled_date = parse_day(row["settled_on"])
        else:
            reference = str(row["utr_no"])
            net = Decimal(row["amount"]) - Decimal(row["service_charge"]) - Decimal(row["service_tax"])
            settlement_id = str(row["settlement_id"])
            settled_date = parse_day(row["settlement_date"])
        batches[reference]["net"] += net
        batches[reference]["settlement_id"] = settlement_id
        batches[reference]["date"] = settled_date
    for batch in batches.values():
        batch["net"] = money(batch["net"])
    return dict(batches)


def allocate_bank_batch(expected: Decimal, received: Decimal, age_days: int,
                         transit_days: int = 2) -> tuple[Decimal, Decimal, Decimal]:
    """Return (recognized received, in_transit, exception) without double count.

    For a partial bank credit, the credited amount is received and the residual
    follows the age-based transit/exception rule. For an over-credit, actual
    received is capped at expected here; the excess is reported separately.
    """
    expected = money(expected)
    received = money(received)
    recognized = min(expected, received)
    residual = max(ZERO, expected - recognized)
    if residual == ZERO:
        return recognized, ZERO, ZERO
    if age_days <= transit_days:
        return recognized, residual, ZERO
    return recognized, ZERO, residual


def build(data_dir: Path, output_dir: Path, period: str | None = None,
          snapshot_cutoff: str | None = None, transit_days: int = 2) -> dict:
    """Create exceptions.csv and summary.json. Return the summary payload."""
    orders_all = read_csv(data_dir / "store_orders.csv")
    rp_all = read_csv(data_dir / "razorpay_payments.csv")
    cf_all = read_csv(data_dir / "cashfree_payments.csv")
    refunds_all = read_csv(data_dir / "refunds.csv")
    chargebacks_all = read_csv(data_dir / "chargebacks.csv")
    rp_set_all = read_csv(data_dir / "razorpay_settlements.csv")
    cf_set_all = read_csv(data_dir / "cashfree_settlements.csv")
    cod_all = read_csv(data_dir / "cod_remittances.csv")
    bank_all = read_csv(data_dir / "bank_statement.csv")
    with (data_dir / "webhook_events.jsonl").open(encoding="utf-8") as handle:
        webhook_reference = [json.loads(line) for line in handle if line.strip()]

    period = period or infer_period(orders_all)
    month_start, month_end = parse_period(period)
    if snapshot_cutoff:
        cutoff = parse_ist(snapshot_cutoff)
        if cutoff is None:
            raise ValueError("--snapshot-cutoff requires an ISO date/time")
    else:
        cutoff = infer_cutoff(data_dir, bank_all, cod_all, rp_set_all, cf_set_all)
    if cutoff < month_start:
        raise ValueError("Snapshot cutoff cannot be earlier than the reporting month")

    orders = [row for row in orders_all if in_month(parse_ist(row.get("created_at")), month_start, month_end)]
    if not orders:
        raise ValueError(f"No store orders found for reporting month {period}")
    order_map = {row["order_id"]: row for row in orders}
    issues: list[dict] = []

    # Normalize payment attempts. The supplied Razorpay export is paise + UTC;
    # Cashfree is rupees + IST.
    attempts: list[dict] = []
    for row in rp_all:
        created = datetime.fromtimestamp(int(row["created_at"]), tz=UTC).astimezone(IST)
        attempts.append({
            "gateway": "razorpay", "payment_id": str(row["id"]),
            "order_id": row["order_receipt"],
            "amount": money(Decimal(row["amount"]) / Decimal(100)),
            "fee": money(Decimal(row.get("fee") or "0") / Decimal(100)),
            "tax": money(Decimal(row.get("tax") or "0") / Decimal(100)),
            "status": "captured" if row["status"].lower() == "captured" else "failed",
            "created_at": created, "source": "gateway_export",
        })
    for row in cf_all:
        created = parse_ist(row["payment_time"])
        attempts.append({
            "gateway": "cashfree", "payment_id": str(row["cf_payment_id"]),
            "order_id": row["order_id"], "amount": money(row["payment_amount"]),
            "fee": money(row.get("service_charge") or "0"),
            "tax": money(row.get("service_tax") or "0"),
            "status": "captured" if row["payment_status"].upper() == "SUCCESS" else "failed",
            "created_at": created, "source": "gateway_export",
        })

    # The UTC month export can omit early-IST records. Use only webhook events
    # missing from the gateway export; for each missing payment choose its latest
    # timestamped status to avoid turning a late capture into a false failure.
    exported_keys = {(p["gateway"], p["payment_id"]) for p in attempts}
    events_by_payment: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for event in webhook_reference:
        if event.get("event") not in ("payment.captured", "payment.failed"):
            continue
        gateway = str(event.get("gateway") or "").lower()
        payment_id = str(event.get("payment_id") or "")
        if gateway and payment_id:
            event_time = parse_ist(event.get("at"))
            events_by_payment[(gateway, payment_id)].append({**event, "_time": event_time})
    for key, group in events_by_payment.items():
        if key in exported_keys:
            continue
        group.sort(key=lambda ev: ev["_time"] or datetime.min.replace(tzinfo=IST))
        event = group[-1]
        attempts.append({
            "gateway": key[0], "payment_id": key[1], "order_id": event.get("order_id", ""),
            "amount": money(event.get("amount")), "fee": ZERO, "tax": ZERO,
            "status": "captured" if event["event"] == "payment.captured" else "failed",
            "created_at": event.get("_time"), "source": "webhook_boundary_reference",
        })
    payments = [p for p in attempts if in_month(p["created_at"], month_start, month_end)]

    captures_by_order: dict[str, list[dict]] = defaultdict(list)
    payments_by_id = {(p["gateway"], p["payment_id"]): p for p in payments}
    for payment in payments:
        if payment["status"] == "captured":
            captures_by_order[payment["order_id"]].append(payment)
    for group in captures_by_order.values():
        group.sort(key=lambda p: p["created_at"])

    # Limit settlement and remittance rows to the requested close cutoff.
    rp_set = [r for r in rp_set_all if (parse_day(r.get("settled_on")) or date.min) <= cutoff.date()]
    cf_set = [r for r in cf_set_all if (parse_day(r.get("settlement_date")) or date.min) <= cutoff.date()]
    cod = [r for r in cod_all if (parse_day(r.get("remittance_date")) or date.min) <= cutoff.date()]
    bank = [r for r in bank_all if (parse_day(r.get("date")) or date.min) <= cutoff.date()]

    settled_payment_ids: set[tuple[str, str]] = set()
    for row in rp_set:
        if row["type"].lower() == "payment":
            settled_payment_ids.add(("razorpay", str(row["entity_id"])))
    for row in cf_set:
        if row["transfer_type"].upper() == "PAYMENT":
            settled_payment_ids.add(("cashfree", str(row["reference_id"])))

    # Refund and chargeback evidence.
    refunds = [r for r in refunds_all if (parse_ist(r.get("created_at")) or datetime.min.replace(tzinfo=IST)) <= cutoff]
    processed_refund_by_payment: dict[tuple[str, str], Decimal] = defaultdict(lambda: ZERO)
    failed_refunds = []
    for row in refunds:
        amount = money(row["amount"])
        key = (row["gateway"].lower(), str(row["payment_id"]))
        if row["status"].lower() == "processed":
            processed_refund_by_payment[key] += amount
        else:
            failed_refunds.append(row)
            add_exception(issues, "REFUND_FAILED", row["order_id"], row["payment_id"], amount,
                          f"Refund {row['refund_id']} for payment {row['payment_id']} is marked failed, so ₹{amount:.2f} has not been confirmed as returned to the customer.")

    # Prepaid order integrity: missing captures, under/over capture and duplicates.
    for order in orders:
        if order["payment_method"].lower() != "prepaid":
            continue
        order_id = order["order_id"]
        total = money(order["total"])
        captures = captures_by_order.get(order_id, [])
        if not captures:
            failed = [p for p in payments if p["order_id"] == order_id and p["status"] == "failed"]
            if failed or order["financial_status"] in ("paid", "partially_refunded", "refunded"):
                payment_id = failed[-1]["payment_id"] if failed else ""
                reason = ("Gateway attempts show no successful capture" if failed
                          else "No successful capture is present in gateway payment evidence")
                add_exception(issues, "ORDER_MARKED_PAID_WITHOUT_CAPTURE", order_id, payment_id, total,
                              f"The store order is ₹{total:.2f} but {reason}; do not treat the order as paid until a capture is evidenced.")
            continue

        # A primary capture is tested against the order amount even if other
        # captures also exist. Each later capture is checked independently.
        primary = captures[0]
        if abs(primary["amount"] - total) > CENT:
            delta = abs(primary["amount"] - total)
            direction = "below" if primary["amount"] < total else "above"
            add_exception(issues, "CAPTURE_AMOUNT_MISMATCH", order_id, primary["payment_id"], delta,
                          f"The primary successful capture is ₹{primary['amount']:.2f}, which is ₹{delta:.2f} {direction} the store order total of ₹{total:.2f}.")
        for extra in captures[1:]:
            refunded = processed_refund_by_payment[(extra["gateway"], extra["payment_id"])]
            exposure = max(ZERO, extra["amount"] - refunded)
            if exposure > ZERO:
                add_exception(issues, "DUPLICATE_PAYMENT", order_id, extra["payment_id"], exposure,
                              f"An additional successful capture of ₹{extra['amount']:.2f} exists for this order; ₹{refunded:.2f} is matched to a processed refund and ₹{exposure:.2f} remains exposed.")

    # Captures without an order and captures not yet included in any settlement.
    for payment in payments:
        if payment["status"] != "captured":
            continue
        if payment["order_id"] not in order_map:
            add_exception(issues, "CAPTURE_WITHOUT_STORE_ORDER", payment["order_id"], payment["payment_id"], payment["amount"],
                          f"A successful {payment['gateway']} capture of ₹{payment['amount']:.2f} references order {payment['order_id']}, which is absent from the reporting-month store-order file.")
        if (payment["gateway"], payment["payment_id"]) not in settled_payment_ids:
            add_exception(issues, "CAPTURE_NOT_IN_SETTLEMENT", payment["order_id"], payment["payment_id"], payment["amount"],
                          f"The successful capture of ₹{payment['amount']:.2f} is not present in the gateway settlement report through {cutoff.date().isoformat()}.")

    # Gateway settlement-to-bank reconciliation. Each UTR is one bank transfer.
    rp_batches = settle_batch_net(rp_set, "razorpay")
    cf_batches = settle_batch_net(cf_set, "cashfree")
    bank_credits = bank_reference_credits(bank, cutoff)
    gateway_expected = ZERO
    gateway_received = ZERO
    gateway_in_transit = ZERO
    gateway_exceptions = ZERO
    gateway_unallocated_credit = ZERO
    gateway_batch_count = 0
    for gateway, batches in (("razorpay", rp_batches), ("cashfree", cf_batches)):
        for utr, batch in batches.items():
            expected = money(batch["net"])
            credited = money(bank_credits.get(utr, ZERO))
            gateway_expected += expected
            gateway_batch_count += 1
            recognized, transit, exception = allocate_bank_batch(
                expected, credited,
                (cutoff.date() - batch["date"]).days if batch["date"] else transit_days + 1,
                transit_days,
            )
            gateway_received += recognized
            gateway_in_transit += transit
            gateway_exceptions += exception
            excess_credit = max(ZERO, credited - expected)
            gateway_unallocated_credit += excess_credit
            if exception > ZERO:
                if credited == ZERO:
                    add_exception(issues, "SETTLEMENT_NOT_IN_BANK", "", batch["settlement_id"], exception,
                                  f"{gateway.title()} settlement {batch['settlement_id']} (UTR {utr}) has net proceeds of ₹{expected:.2f}, but no matching bank credit appears through {cutoff.date().isoformat()}.")
                else:
                    add_exception(issues, "BANK_SETTLEMENT_SHORTFALL", "", batch["settlement_id"], exception,
                                  f"{gateway.title()} settlement UTR {utr} nets ₹{expected:.2f}, but the bank statement credits only ₹{credited:.2f}, leaving ₹{exception:.2f} unexplained.")
            if excess_credit > ZERO:
                add_exception(issues, "BANK_SETTLEMENT_OVER_CREDIT", "", batch["settlement_id"], excess_credit,
                              f"Bank credit for {gateway.title()} UTR {utr} exceeds the settlement net by ₹{excess_credit:.2f}; review the unmatched balance.")

    # Captured payments that have not appeared in a settlement are a separate
    # component of the gateway cash bridge. Fee/tax are known from gateway CSVs;
    # boundary webhook-only rows have no fee fields and are conservatively gross.
    for payment in payments:
        if payment["status"] != "captured" or (payment["gateway"], payment["payment_id"]) in settled_payment_ids:
            continue
        expected_net = max(ZERO, money(payment["amount"] - payment["fee"] - payment["tax"]))
        gateway_expected += expected_net
        age = (cutoff.date() - payment["created_at"].date()).days if payment["created_at"] else transit_days + 1
        if age <= transit_days:
            gateway_in_transit += expected_net
        else:
            gateway_exceptions += expected_net

    # COD cash bridge uses delivered order value as expected collections. For
    # recorded remittances, match aggregate remittance refs to bank IMPS credits.
    cod_orders = [o for o in orders if o["payment_method"].lower() == "cod"
                  and o.get("delivered_at") and parse_ist(o["delivered_at"]) <= cutoff]
    cod_expected = sum((money(o["total"]) for o in cod_orders), ZERO)
    cod_by_order: dict[str, list[dict]] = defaultdict(list)
    cod_batches: dict[str, dict] = defaultdict(lambda: {"remitted": ZERO, "date": None})
    for row in cod:
        cod_by_order[row["order_id"]].append(row)
        ref = row["remittance_ref"]
        cod_batches[ref]["remitted"] += money(row["remitted_amount"])
        day = parse_day(row["remittance_date"])
        if day and (cod_batches[ref]["date"] is None or day > cod_batches[ref]["date"]):
            cod_batches[ref]["date"] = day

    cod_received = ZERO
    cod_in_transit = ZERO
    cod_exceptions = ZERO
    cod_unallocated_credit = ZERO
    for ref, batch in cod_batches.items():
        expected = money(batch["remitted"])
        credited = money(bank_credits.get(ref, ZERO))
        recognized, transit, exception = allocate_bank_batch(
            expected, credited,
            (cutoff.date() - batch["date"]).days if batch["date"] else transit_days + 1,
            transit_days,
        )
        cod_received += recognized
        cod_in_transit += transit
        cod_exceptions += exception
        cod_excess_credit = max(ZERO, credited - expected)
        cod_unallocated_credit += cod_excess_credit
        if cod_excess_credit > ZERO:
            add_exception(issues, "COD_BANK_OVER_CREDIT", "", ref, cod_excess_credit,
                          f"Bank IMPS credit for courier remittance {ref} exceeds the remitted amount by ₹{cod_excess_credit:.2f}; review the unmatched balance.")
        if exception > ZERO:
            issue = "COD_REMITTANCE_NOT_IN_BANK" if credited == ZERO else "COD_BANK_SHORTFALL"
            add_exception(issues, issue, "", ref, exception,
                          f"Courier remittance batch {ref} totals ₹{expected:.2f}, but the matching bank credit is ₹{credited:.2f}; ₹{exception:.2f} remains unmatched.")

    remitted_orders = set(cod_by_order)
    for row in cod:
        collected = money(row["cod_collected"])
        remitted = money(row["remitted_amount"])
        short = max(ZERO, collected - remitted)
        if short > CENT:
            cod_exceptions += short
            add_exception(issues, "COD_REMITTANCE_SHORT", row["order_id"], row["awb"], short,
                          f"Courier {row['courier']} collected ₹{collected:.2f} but remitted ₹{remitted:.2f} for AWB {row['awb']}; ₹{short:.2f} is short.")

    for order in cod_orders:
        if order["order_id"] in remitted_orders:
            continue
        delivered = parse_ist(order["delivered_at"])
        age = (cutoff.date() - delivered.date()).days
        amount = money(order["total"])
        if delivered + timedelta(days=10) < cutoff:
            cod_exceptions += amount
            add_exception(issues, "COD_REMITTANCE_OVERDUE", order["order_id"], "", amount,
                          f"COD order was delivered {age} days before the {cutoff.date().isoformat()} snapshot and has no courier remittance record; the expected ₹{amount:.2f} is overdue.")
        else:
            cod_in_transit += amount

    # A COD remittance record should agree with the related store order amount.
    # Do not alter the cash bridge for data quality variances already represented
    # by the collected-versus-remitted shortage above.
    for order_id, rows in cod_by_order.items():
        order = order_map.get(order_id)
        if not order:
            add_exception(issues, "COD_REMITTANCE_WITHOUT_ORDER", order_id, rows[0]["awb"],
                          sum((money(r["cod_collected"]) for r in rows), ZERO),
                          f"Courier remittance references order {order_id}, which is absent from the reporting-month store-order file.")

    # Open/lost chargebacks are still financially relevant. Exclude future rows.
    chargebacks = [r for r in chargebacks_all if (parse_ist(r.get("opened_at")) or datetime.min.replace(tzinfo=IST)) <= cutoff]
    for row in chargebacks:
        status = row["status"].lower()
        if status in ("open", "lost"):
            amount = money(row["amount"])
            label = "OPEN" if status == "open" else "LOST"
            add_exception(issues, f"CHARGEBACK_{label}", "", row["payment_id"], amount,
                          f"Chargeback {row['dispute_id']} is {status} ({row['reason']}); ₹{amount:.2f} is at risk or has been debited from the gateway balance.")

    # Financial bridge. Operational exception totals are intentionally distinct
    # from cash exceptions because duplicates/refunds/chargebacks can overlap.
    gateway_expected = money(gateway_expected)
    gateway_received = money(gateway_received)
    gateway_in_transit = money(gateway_in_transit)
    gateway_exceptions = money(gateway_exceptions)
    cod_expected = money(cod_expected)
    cod_received = money(cod_received)
    cod_in_transit = money(cod_in_transit)
    cod_exceptions = money(cod_exceptions)
    bridge_expected = money(gateway_expected + cod_expected)
    bridge_received = money(gateway_received + cod_received)
    bridge_transit = money(gateway_in_transit + cod_in_transit)
    bridge_exceptions = money(gateway_exceptions + cod_exceptions)
    bridge_difference = money(bridge_expected - bridge_received - bridge_transit - bridge_exceptions)
    if bridge_difference != ZERO:
        raise AssertionError(
            "Cash bridge does not tie: expected != received + in_transit + exceptions "
            f"(difference ₹{bridge_difference:.2f}). Check source mappings before exporting."
        )

    issues.sort(key=lambda row: (row["issue_type"], row["order_id"], row["payment_id"]))
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "exceptions.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(issues)

    type_totals: dict[str, dict] = defaultdict(lambda: {"count": 0, "amount": ZERO})
    for row in issues:
        type_totals[row["issue_type"]]["count"] += 1
        type_totals[row["issue_type"]]["amount"] += money(row["amount"])

    summary = {
        "period": datetime.strptime(period, "%Y-%m").strftime("%B %Y"),
        "period_key": period,
        "snapshot_cutoff": cutoff.isoformat(),
        "orders": {
            "total": len(orders),
            "prepaid": sum(o["payment_method"].lower() == "prepaid" for o in orders),
            "cod": sum(o["payment_method"].lower() == "cod" for o in orders),
            "none": sum(o["payment_method"].lower() == "none" for o in orders),
        },
        "captures": {
            "unique_payment_ids": sum(p["status"] == "captured" for p in payments),
            "capture_events_in_reference_file": sum(e.get("event") == "payment.captured" for e in webhook_reference),
        },
        "refunds": {
            "total": len(refunds),
            "processed": sum(r["status"].lower() == "processed" for r in refunds),
            "failed": len(failed_refunds),
        },
        "cash_position": {
            "currency": "INR",
            "formula": "expected = received + in_transit + exceptions",
            "gateway": {
                "expected": f"{gateway_expected:.2f}",
                "received": f"{gateway_received:.2f}",
                "in_transit": f"{gateway_in_transit:.2f}",
                "exceptions": f"{gateway_exceptions:.2f}",
                "settlement_batches": gateway_batch_count,
                "unallocated_bank_credit": f"{money(gateway_unallocated_credit):.2f}",
            },
            "cod": {
                "expected": f"{cod_expected:.2f}",
                "received": f"{cod_received:.2f}",
                "in_transit": f"{cod_in_transit:.2f}",
                "exceptions": f"{cod_exceptions:.2f}",
                "remittance_batches": len(cod_batches),
                "unallocated_bank_credit": f"{money(cod_unallocated_credit):.2f}",
            },
            "total": {
                "expected": f"{bridge_expected:.2f}",
                "received": f"{bridge_received:.2f}",
                "in_transit": f"{bridge_transit:.2f}",
                "exceptions": f"{bridge_exceptions:.2f}",
                "difference": f"{bridge_difference:.2f}",
                "reconciled": bridge_difference == ZERO,
            },
        },
        "exceptions": {
            "count": len(issues),
            "amount_total": f"{sum((money(row['amount']) for row in issues), ZERO):.2f}",
            "by_type": {key: {"count": value["count"], "amount": f"{value['amount']:.2f}"}
                        for key, value in sorted(type_totals.items())},
            "cash_bridge_exception_amount": f"{bridge_exceptions:.2f}",
        },
        "notes": [
            "The Razorpay payments export is bounded by calendar-month UTC while the reporting month is evaluated in IST. Missing export records are reconstructed only from supplied month-specific webhook reference events.",
            f"COD remittance transit is based on the stated 10-day courier window and snapshot cutoff {cutoff.date().isoformat()}.",
            "Gateway payout net includes gateway fees, GST on fees, refunds and chargeback adjustments as represented in settlement rows.",
            "Cash bridge exception totals are distinct from the full issue queue: duplicate charges, failed refunds and chargebacks are operational risk categories and may overlap other checks.",
            "Exception amounts are rupee exposure estimates, not all realized losses.",
        ],
    }
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Reconcile a monthly order/payment dataset")
    parser.add_argument("--data-dir", type=Path, default=root / "data")
    parser.add_argument("--output-dir", type=Path, default=root / "output")
    parser.add_argument("--month", help="Reporting month in YYYY-MM; inferred from store_orders.csv when omitted")
    parser.add_argument("--snapshot-cutoff", help="Snapshot cutoff in ISO-8601; inferred from data files when omitted")
    parser.add_argument("--transit-days", type=int, default=2, help="Bank payout transit allowance in calendar days (default: 2)")
    args = parser.parse_args()
    if args.transit_days < 0:
        parser.error("--transit-days must be zero or greater")
    summary = build(args.data_dir, args.output_dir, args.month, args.snapshot_cutoff, args.transit_days)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
