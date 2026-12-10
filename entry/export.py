import csv
import io
import tomllib
from datetime import date

from openpyxl import Workbook
from .common import ROOT, HEADER, TOTALS, COLUMNS
from .review import ReviewError


def values(group):
    return {key: cell["value"] for key, cell in group.items()}


def notes(group):
    return "；".join(f"{k}：{c['note']}" for k, c in group.items() if c.get("note"))


def export(doc, fmt, settings=None):
    if doc.seconds is None:
        raise ReviewError("僅能匯出已確認入帳的單據。")
    header = values(doc.fields)
    if fmt == "xlsx":
        book = Workbook()

        def sheet_row(sheet, data):
            sheet.append(list(data))
            for cell in sheet[sheet.max_row]:
                if cell.data_type == "f":
                    cell.data_type = "s"

        sheet = book.active
        sheet.title = "表頭"
        keys = (*HEADER, *TOTALS)
        sheet_row(sheet, [*keys, "確認狀態", "註記"])
        sheet_row(sheet, [*(header[k] for k in keys), "已確認", notes(doc.fields)])
        sheet = book.create_sheet("明細")
        sheet_row(sheet, ["單號", *COLUMNS, "確認狀態", "註記"])
        for row in doc.rows:
            sheet_row(
                sheet,
                [
                    header["單號"],
                    *(row[k]["value"] for k in COLUMNS),
                    "已確認",
                    notes(row),
                ],
            )
        stream = io.BytesIO()
        book.save(stream)
        return stream.getvalue()
    if fmt != "csv":
        raise ReviewError("不支援此匯出格式。")
    try:
        cfg = settings or tomllib.loads(
            (ROOT / "config/export.toml").read_text(encoding="utf8")
        )
        encoding = cfg["encoding"]
        if encoding not in ("utf-8-sig", "big5"):
            raise ValueError
        columns = cfg["columns"]
        if not columns or len(set(columns.values())) != len(columns):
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
                "確認狀態": "已確認",
                "註記": "；".join(filter(None, [notes(doc.fields), notes(row)])),
            }
            writer.writerow([record[k] for k in columns])
        return buf.getvalue().encode(encoding)
    except (KeyError, ValueError, UnicodeError, OSError, TypeError) as exc:
        raise ReviewError(
            "CSV 對應或編碼無法使用，請檢查 config/export.toml。"
        ) from exc
