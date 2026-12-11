import csv
import io
import re
import tomllib
from datetime import date
from decimal import Decimal

from openpyxl import Workbook
from .common import ROOT, HEADER, TOTALS, COLUMNS
from .review import ReviewError


def values(group):
    return {key: cell["value"] for key, cell in group.items()}


def export(doc, fmt, settings=None, locale=None):
    if doc.seconds is None:
        raise ReviewError("unconfirmed")
    english = (locale or doc.locale) == "en"
    header = values(doc.fields)
    if fmt not in ("csv", "xlsx"):
        raise ReviewError("export_format")
    if english or fmt == "csv":
        try:
            cfg = settings or tomllib.loads(
                (ROOT / "config/export.toml").read_text(encoding="utf8")
            )
            if english:
                cfg = {**cfg, **cfg["en"]}
            columns = cfg["columns"]
            if not columns or len(set(columns.values())) != len(columns):
                raise ValueError
        except (KeyError, ValueError, OSError, TypeError, AttributeError) as exc:
            raise ReviewError("mapping") from exc

    def label(key):
        if not english:
            return key
        try:
            return columns[key]
        except KeyError as exc:
            raise ReviewError("mapping") from exc

    separator = "; " if english else "；"
    confirmed = "Confirmed" if english else "已確認"

    def notes(group):
        colon = ": " if english else "："
        return separator.join(
            label(k) + colon + c["note"] for k, c in group.items() if c.get("note")
        )

    if fmt == "xlsx":
        book = Workbook()

        def sheet_row(sheet, data, keys=()):
            sheet.append(list(data))
            cells = sheet[sheet.max_row]
            for key, cell in zip(keys, cells):
                if key not in ("數量", "單價", "金額", *TOTALS):
                    continue
                # Keep non-numeric exceptions accepted by the reviewer verbatim.
                if not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", cell.value):
                    continue
                cell.value = Decimal(cell.value)
                if key != "數量":
                    cell.number_format = "#,##0.00"
                elif cell.value == cell.value.to_integral_value():
                    cell.number_format = "0"
            for cell in cells:
                if cell.data_type == "f":
                    cell.data_type = "s"

        sheet = book.active
        sheet.title = "Header" if english else "表頭"
        keys = (*HEADER, *TOTALS)
        sheet_row(sheet, [label(k) for k in (*keys, "確認狀態", "註記")])
        sheet_row(sheet, [*(header[k] for k in keys), confirmed, notes(doc.fields)], keys)
        sheet = book.create_sheet("Line Items" if english else "明細")
        sheet_row(sheet, [label(k) for k in ("單號", *COLUMNS, "確認狀態", "註記")])
        for row in doc.rows:
            sheet_row(
                sheet,
                [
                    header["單號"],
                    *(row[k]["value"] for k in COLUMNS),
                    confirmed,
                    notes(row),
                ],
                ("單號", *COLUMNS),
            )
        stream = io.BytesIO()
        book.save(stream)
        return stream.getvalue()
    try:
        encoding = cfg["encoding"]
        if encoding not in ("utf-8-sig", "big5"):
            raise ValueError
        try:
            header["日期"] = date.fromisoformat(header["日期"]).strftime(
                cfg["date_format"]
            )
        except ValueError:
            pass  # Explicitly retained original date is exported verbatim.
        buf = io.StringIO(newline="")
        writer = csv.writer(buf)
        writer.writerow(columns.values())
        for row in doc.rows:
            record = {
                **header,
                **values(row),
                "確認狀態": confirmed,
                "註記": separator.join(filter(None, [notes(doc.fields), notes(row)])),
            }
            writer.writerow([record[k] for k in columns])
        return buf.getvalue().encode(encoding)
    except (KeyError, ValueError, UnicodeError, OSError, TypeError) as exc:
        raise ReviewError("mapping") from exc
