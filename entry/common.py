import re
import sys
import tomllib
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEADER = ("種類", "單號", "日期", "對象", "統一編號")
COLUMNS = ("料號", "品名", "數量", "單價", "金額")
TOTALS = ("小計", "稅額", "總計")
KINDS = ("客戶訂單", "供應商送貨單", "發票")
NUMBER_LABELS = ("訂單編號", "送貨單號", "發票號碼")


EN_KINDS = ("Purchase Order", "Delivery Note", "Invoice")
EN_NUMBERS = ("PO Number", "Delivery No.", "Invoice No.")
EN_FIELDS = dict(
    zip(
        (*HEADER, *COLUMNS, *TOTALS),
        (
            "Type",
            "Document No.",
            "Date",
            "Partner",
            "Tax ID",
            "Item",
            "Description",
            "Qty",
            "Unit Price",
            "Amount",
            "Subtotal",
            "Sales tax",
            "Total",
        ),
    )
)


def console():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")


def config(directory=None, locale="zh"):
    directory = Path(directory or ROOT / "config")
    try:

        def read(name):
            return tomllib.loads((directory / name).read_text(encoding="utf-8-sig"))

        m, r = read("master.en.toml" if locale == "en" else "master.toml"), read(
            "rules.toml"
        )

        def require(valid):
            if not valid:
                raise ValueError("設定值無效")

        for key in ("customers", "suppliers"):
            require(
                isinstance(m[key], list)
                and m[key]
                and all(isinstance(x, str) and x for x in m[key])
            )
        if locale == "en":
            r.update(locale="en", tax_rate=m["tax_rate"], amount_tolerance=0)
        else:
            ids = m["tax_ids"]
            require(set(ids) == set(m["customers"]) | set(m["suppliers"]))
            require(all(isinstance(v, str) and tax_id_ok(v) for v in ids.values()))
            require(len(set(ids.values())) == len(ids))
        require(
            isinstance(m["factory"], str)
            and m["products"]
            and all(isinstance(x, str) for x in m["products"].values())
        )
        require(
            0 < r["green"] <= 1
            and 0 <= r["tax_rate"] <= 1
            and r["amount_tolerance"] >= 0
        )
        require(1900 <= r["first_year"] <= date.today().year and r["future_days"] >= 0)
        require(r["rounding"] == "HALF_UP")
    except (
        OSError,
        ValueError,
        KeyError,
        AssertionError,
        TypeError,
        AttributeError,
    ) as exc:
        from .messages import LocalizedError

        raise LocalizedError("config") from exc
    return m, r


def tax_id_ok(value):
    if not re.fullmatch(r"[0-9]{8}", value):
        return False
    products = [int(n) * w for n, w in zip(value, (1, 2, 1, 2, 1, 2, 4, 1))]
    total = sum(p // 10 + p % 10 for p in products)
    return total % 5 == 0 or (value[6] == "7" and (total + 1) % 5 == 0)


def tax(subtotal, rate):
    return int(
        (Decimal(subtotal) * Decimal(str(rate))).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )
