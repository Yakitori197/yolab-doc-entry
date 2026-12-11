import re
from datetime import date, timedelta

from .messages import render
from .common import EN_KINDS, KINDS, tax, tax_id_ok


def check(fields, rows, master, rules, seen):
    locale = rules.get("locale", "zh")
    english = locale == "en"

    def mark(cell, status, code, **params):
        reasons = [{"code": code, "params": params}]
        if status == "red" and cell["status"] == "red":
            reasons = cell["reasons"] + reasons
        cell.update(
            status=status,
            reasons=reasons,
            reason=render(reasons, locale, "USD" if english else "TWD"),
        )

    def flag(cell, code, **params):
        mark(cell, "red", code, **params)

    for group in [fields, *rows]:
        for name, cell in group.items():
            if english and name == "統一編號" and not cell["value"]:
                mark(cell, "green", "optional")
            elif not cell["value"]:
                mark(cell, "yellow", "missing", name=name)
            elif cell["confidence"] < rules["green"]:
                mark(cell, "yellow", "uncertain")
            else:
                mark(cell, "green", "ok")

    def review(cell, code):
        if cell["status"] == "green":
            mark(cell, "yellow", code)

    def amount(cell, quantity=False):
        # Keep arithmetic and half-up tax rounding in integer minor units.
        value = cell["value"]
        if english and not quantity:
            if re.fullmatch(r"[0-9]+\.[0-9]{2}", value):
                return int(value.replace(".", ""))
            flag(cell, "usd")
        elif re.fullmatch(r"[0-9]+", value):
            return int(value)
        else:
            flag(cell, "integer")
        return None

    kind = fields["種類"]["value"]
    party = fields["對象"]["value"]
    number = fields["單號"]["value"]
    kinds = EN_KINDS if english else KINDS
    allowed = master["suppliers" if kind == kinds[1] else "customers"]
    if party not in allowed:
        flag(fields["對象"], "partner")
    tax_id = fields["統一編號"]["value"]
    if english and tax_id and not tax_id.strip():
        flag(fields["統一編號"], "blank_id")
    elif english and tax_id and fields["統一編號"].get("ocr"):
        review(fields["統一編號"], "ocr_id")
    if tax_id and not english:
        if not tax_id_ok(tax_id):
            flag(fields["統一編號"], "checksum")
        elif party in master["tax_ids"] and tax_id != master["tax_ids"][party]:
            flag(fields["統一編號"], "tax_partner", party=party)
        elif party not in master["tax_ids"]:
            review(fields["統一編號"], "unknown_partner")
    if not english and kind == "發票" and not re.fullmatch(r"[A-Z]{2}[0-9]{8}", number):
        flag(fields["單號"], "invoice")
    if party and number:
        if (party, number) in seen:
            flag(fields["單號"], "duplicate")
        seen.add((party, number))
    try:
        day = date.fromisoformat(fields["日期"]["value"])
        if day.year < rules["first_year"] or day > date.today() + timedelta(
            days=rules["future_days"]
        ):
            raise ValueError
    except ValueError:
        flag(fields["日期"], "date")
    amounts = []
    for row in rows:
        code = row["料號"]["value"]
        if code and code not in master["products"]:
            flag(row["料號"], "item")
        elif code and master["products"][code] != row["品名"]["value"]:
            flag(row["品名"], "description")
        qty, price, line = [
            amount(row[k], k == "數量") for k in ("數量", "單價", "金額")
        ]
        amounts.append(line)
        if (
            None not in (qty, price, line)
            and abs(qty * price - line) > rules["amount_tolerance"]
        ):
            for key in ("數量", "單價"):
                review(row[key], "operands")
            delta = abs(qty * price - line)
            flag(
                row["金額"],
                "line_delta",
                delta=f"{delta // 100}.{delta % 100:02d}" if english else str(delta),
            )
    sub, duty, total = [amount(fields[k]) for k in ("小計", "稅額", "總計")]
    if not amounts or None in amounts or sum(amounts) != sub:
        flag(fields["小計"], "subtotal")
    if sub is not None and duty != tax(sub, rules["tax_rate"]):
        flag(fields["稅額"], "tax")
    if None in (sub, duty):
        review(fields["總計"], "incomplete")
    if None not in (sub, duty) and total != sub + duty:
        flag(fields["總計"], "total")
    return fields, rows
