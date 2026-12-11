import csv
import io
import json
from datetime import date
from types import SimpleNamespace

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from entry import claude
from entry.check import check
from entry.common import EN_FIELDS, ROOT, config
from entry.evaluate import flatten
from entry.extract import extract
from entry.read import Word, words
from entry.samples import generate
from entry.web import create_app, ingest


def test_english_layouts_and_errors(tmp_path):
    layouts = set()
    faults = set()
    for base in generate(tmp_path, 5150, 12, locale="en"):
        truth = json.loads(base.with_suffix(".json").read_text(encoding="utf8"))
        assert base.with_suffix(".jpg").stat().st_size
        layouts.add((truth["fields"]["種類"], truth["layout"]))
        fields, rows = extract(words(base.with_suffix(".pdf")), locale="en")
        check(fields, rows, *config(locale="en"), set())
        cells = flatten(fields, rows)
        assert {k: c["value"] for k, c in cells.items()} == flatten(
            truth["fields"], truth["rows"]
        )
        date.fromisoformat(fields["日期"]["value"])
        assert fields["統一編號"]["status"] == "green"
        assert {k for k, c in cells.items() if c["status"] == "red"} == set(
            truth["errors"]
        )
        faults.update(truth["errors"])
        if "0.金額" in truth["errors"]:
            cell = cells["0.金額"]
            assert cell["reasons"] == [
                {"code": "line_delta", "params": {"delta": "12.00"}}
            ]
            assert "$12.00" in cell["reason"]
    assert len(layouts) == 6
    assert faults == {"0.料號", "0.金額", "日期", "小計", "稅額"}


def test_switch_review_and_download():
    api = TestClient(create_app())
    doc = api.post("/api/samples/invoice?lang=en").json()
    prefix = "/api/docs/" + doc["id"]
    assert "$12.00" in doc["rows"][0]["金額"]["reason"]
    assert "數量×單價" in api.get(prefix).json()["rows"][0]["金額"]["reason"]
    error = api.get(prefix + "/export/csv?lang=en")
    assert error.status_code == 422 and error.json()["detail"].startswith("Confirm")
    for key in ["0.數量", "0.單價", "0.金額"]:
        doc = api.post(
            prefix + "/field?lang=en",
            json=dict(
                version=doc["version"], key=key, action="accept", note="See invoice"
            ),
        ).json()
    assert api.post(
        prefix + "/confirm?lang=en", json={"version": doc["version"]}
    ).is_success
    book = load_workbook(io.BytesIO(api.get(prefix + "/export/xlsx?lang=en").content))
    assert book.sheetnames == ["Header", "Line Items"]
    assert book["Header"]["E1"].value == "Tax ID"
    assert book["Line Items"]["E1"].value == "Unit Price"
    data = api.get(prefix + "/export/csv?lang=en").content.decode("utf-8-sig")
    row = next(csv.DictReader(io.StringIO(data)))
    assert row["Review Status"] == "Confirmed"
    assert row["Date"] == doc["fields"]["日期"]["value"]
    assert row["Amount"] == doc["rows"][0]["金額"]["value"]
    assert "Amount: See invoice" in row["Review Note"]


def test_english_claude_mock(monkeypatch, tmp_path):
    base = generate(tmp_path, 5150, 1, "en")[0]
    source = json.loads(base.with_suffix(".json").read_text(encoding="utf8"))

    def cells(group):
        return {
            EN_FIELDS[k]: {"value": v or None, "reason": ""} for k, v in group.items()
        }

    def create(**kwargs):
        schema = kwargs["output_config"]["format"]["schema"]["properties"]
        assert "Tax ID" in schema["fields"]["properties"]
        assert "Unit Price" in schema["rows"]["items"]["properties"]
        assert "Invoice" in kwargs["system"]
        result = dict(
            fields=cells(source["fields"]), rows=[cells(r) for r in source["rows"]]
        )
        block = SimpleNamespace(type="text", text=json.dumps(result))
        return SimpleNamespace(stop_reason="end_turn", content=[block])

    monkeypatch.setattr(claude, "available", lambda: True)
    messages = SimpleNamespace(create=create)
    monkeypatch.setattr(
        claude,
        "client",
        lambda: SimpleNamespace(beta=SimpleNamespace(messages=messages)),
    )
    api = TestClient(create_app())
    doc = api.post("/api/samples/order?mode=claude&lang=en").json()
    assert doc["kind"] == "Purchase Order" and doc["red"] == doc["yellow"] == 0


def test_chinese_reason_unchanged():
    api = TestClient(create_app())
    doc = api.post("/api/samples/invoice").json()
    assert doc["rows"][0]["金額"]["reason"] == "數量×單價與金額差 120 元"


def test_english_aliases_and_ocr_tax_id():
    def word(value, x, y):
        return Word(value, 1, (x, y, x + 0.08, y + 0.02), 1.0, ocr=True)

    fields, rows = extract(
        [
            word("Invoice", 0.1, 0.05),
            word("Invoice No.:INV-22", 0.1, 0.1),
            word("Tax ID", 0.1, 0.2),
            word("ABC-010", 0.4, 0.2),
            word("Date", 0.1, 0.3),
            word("02/28/2025", 0.4, 0.3),
            word("Tax", 0.1, 0.4),
            word("$1,234.56", 0.4, 0.4),
        ],
        "en",
    )
    check(fields, rows, *config(locale="en"), set())
    assert fields["單號"]["value"] == "INV-22"
    assert fields["稅額"]["value"] == "1234.56"
    assert fields["日期"]["value"] == "2025-02-28"
    assert fields["統一編號"]["status"] == "yellow"
    assert fields["統一編號"]["reasons"][0]["code"] == "ocr_id"


def test_configured_tax_and_optional_id():
    doc = ingest(ROOT / "samples/en/doc-000.pdf", "order", "offline", "en")
    fields, rows = doc.fields, doc.rows
    master, rules = config(locale="en")
    assert rules["tax_rate"] == 0.08
    assert not fields["統一編號"]["value"]
    check(fields, rows, master, rules, set())
    assert fields["稅額"]["status"] == fields["統一編號"]["status"] == "green"
    doc.update("統一編號", "edit", "DEMO-A", "", set())
    rules["tax_rate"] = 0.05
    check(fields, rows, master, rules, set())
    assert fields["稅額"]["status"] == "red"
    assert fields["統一編號"]["status"] == "green"
