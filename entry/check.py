import re
from datetime import date, timedelta

from .common import KINDS, tax, tax_id_ok


def check(fields, rows, master, rules, seen):
    def flag(cell, why):
        if cell["status"] == "red":
            cell["reason"] += "；" + why
        else:
            cell.update(status="red", reason=why)

    for group in [fields, *rows]:
        for cell in group.values():
            if not cell["value"] or cell["confidence"] < rules["green"]:
                cell.update(
                    status="yellow",
                    reason="缺少可讀內容" if not cell["value"] else "辨識信心偏低",
                )
            else:
                cell.update(status="green", reason="已讀取，通過適用檢查")

    def review(cell, reason):
        if cell["status"] == "green":
            cell.update(status="yellow", reason=reason)

    def amount(cell):
        if re.fullmatch(r"[0-9]+", cell["value"]):
            return int(cell["value"])
        flag(cell, "請確認非負整數金額或數量")
        return None

    kind = fields["種類"]["value"]
    party = fields["對象"]["value"]
    number = fields["單號"]["value"]
    allowed = master["suppliers" if kind == KINDS[1] else "customers"]
    if party not in allowed:
        flag(fields["對象"], "對象不在主檔")
    if not tax_id_ok(fields["統一編號"]["value"]):
        flag(fields["統一編號"], "統一編號檢查碼不符")
    if kind == "發票" and not re.fullmatch(r"[A-Z]{2}[0-9]{8}", number):
        flag(fields["單號"], "發票號碼格式不符")
    if party and number:
        if (party, number) in seen:
            flag(fields["單號"], "同一對象的單號重複")
        seen.add((party, number))
    try:
        day = date.fromisoformat(fields["日期"]["value"])
        if day.year < rules["first_year"] or day > date.today() + timedelta(
            days=rules["future_days"]
        ):
            raise ValueError
    except ValueError:
        flag(fields["日期"], "日期無效或超出合理範圍")
    amounts = []
    for row in rows:
        code = row["料號"]["value"]
        if code not in master["products"]:
            flag(row["料號"], "料號不在主檔")
        elif master["products"][code] != row["品名"]["value"]:
            flag(row["品名"], "品名與料號主檔不符")
        qty, price, line = [amount(row[k]) for k in ("數量", "單價", "金額")]
        amounts.append(line)
        if (
            None not in (qty, price, line)
            and abs(qty * price - line) > rules["amount_tolerance"]
        ):
            for key in ("數量", "單價"):
                review(row[key], "明細乘積不符，請核對原單")
            flag(row["金額"], f"數量×單價與金額差 {abs(qty*price-line)} 元")
    sub, duty, total = [amount(fields[k]) for k in ("小計", "稅額", "總計")]
    if not amounts or None in amounts or sum(amounts) != sub:
        flag(fields["小計"], "明細加總與小計不符或明細不完整")
    if sub is not None and duty != tax(sub, rules["tax_rate"]):
        flag(fields["稅額"], "稅額與設定稅率四捨五入結果不符")
    if None in (sub, duty):
        review(fields["總計"], "小計或稅額缺漏，總計無法核對")
    if None not in (sub, duty) and total != sub + duty:
        flag(fields["總計"], "小計加稅額與總計不符")
    return fields, rows
