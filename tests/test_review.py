import csv
import io
import json
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from PIL import Image
from reportlab.pdfgen.canvas import Canvas
from entry import claude
from entry.common import ROOT, HEADER, TOTALS, COLUMNS
from entry.export import export
from entry.web import create_app, ingest


@pytest.fixture
def api():
    return TestClient(create_app())


def patch(api, d, key, action, **kw):
    return api.post(
        f"/api/docs/{d['id']}/field",
        json=dict(version=d["version"], key=key, action=action, **kw),
    )


def test_manual_edit_cannot_bypass_rules(api):
    d = api.post("/api/samples/delivery").json()
    prefix = "/api/docs/" + d["id"]
    assert not d["rows"][0]["料號"]["value"]
    old = d
    d = patch(api, d, "0.料號", "edit", value="ZINC-999").json()
    cell = d["rows"][0]["料號"]
    assert cell["status"] == "red" and cell["reason"] == "料號不在主檔"
    assert patch(api, old, "0.料號", "edit", value="RING-042").status_code == 409
    assert patch(api, d, "0.料號", "accept").status_code == 422
    assert (
        api.post(prefix + "/confirm", json={"version": d["version"]}).status_code == 422
    )
    for ext in ["csv", "xlsx"]:
        assert api.get(prefix + "/export/" + ext).status_code == 422
    d = patch(api, d, "0.料號", "accept", note="待供應商補正").json()
    assert d["rows"][0]["料號"]["handled"]
    d = patch(api, d, "0.數量", "edit", value="5").json()
    assert (
        not d["rows"][0]["料號"]["handled"] and d["rows"][0]["金額"]["status"] == "red"
    )


def test_retain_and_export_real_files(api):
    d = api.post("/api/samples/invoice").json()
    prefix = "/api/docs/" + d["id"]
    assert d["red"] and d["yellow"]
    for key in ["0.數量", "0.單價"]:
        d = patch(api, d, key, "accept").json()
    d = patch(api, d, "0.金額", "accept", note="原單差 120 元，退回確認").json()
    assert d["red"] == d["yellow"] == 0
    d = api.post(prefix + "/confirm", json={"version": d["version"]}).json()
    assert d["seconds"] is not None and d["rows"][0]["金額"]["value"] == "5202"
    assert patch(api, d, "0.金額", "edit", value="0").status_code == 409
    book = load_workbook(io.BytesIO(api.get(prefix + "/export/xlsx").content))
    assert book.sheetnames == ["表頭", "明細"] and book["表頭"]["I2"].value == "已確認"
    assert "退回確認" in book["明細"]["H2"].value
    data = api.get(prefix + "/export/csv").content
    assert data.startswith(bytes.fromhex("efbbbf"))
    row = next(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    assert (
        row["DocumentDate"] == "2025/10/07"
        and row["LineAmount"] == "5202"
        and "退回確認" in row["ReviewNote"]
    )
    other = api.post("/api/samples/invoice").json()
    assert "重複" in other["fields"]["單號"]["reason"]


def test_big5_and_custom_order():
    d = ingest(ROOT / "samples/doc-000.pdf", "test", "offline")
    d.validate(set())
    d.confirm(set())
    result = export(
        d,
        "csv",
        dict(
            encoding="big5",
            date_format="%d-%m-%Y",
            columns={"日期": "開立日", "單號": "單號"},
        ),
    )
    assert result.decode("big5").splitlines()[:2] == [
        "開立日,單號",
        "01-07-2025,PO82347890",
    ]


def test_upload_errors_and_restart(api):
    def send(name, data):
        return api.post("/api/upload", params={"name": name}, content=data)

    for name, data, phrase in [
        ("x.txt", b"x", "格式"),
        ("a.pdf", b"%PDF-broken", "無法讀取"),
        ("a.jpg", b"not image", "無法讀取"),
        ("a.png", b"X" * (10 * 1024**2 + 1), "10 MiB"),
    ]:
        r = send(name, data)
        assert r.status_code >= 400 and phrase in r.json()["detail"]
    f = io.BytesIO()
    c = Canvas(f)
    for _ in range(6):
        c.showPage()
    c.save()
    assert "5 頁" in send("a.pdf", f.getvalue()).json()["detail"]
    f = io.BytesIO()
    Image.new("RGB", (160, 160), "white").save(f, "PNG")
    assert "未辨識" in send("a.png", f.getvalue()).json()["detail"]
    for name in ["doc-000.pdf", "doc-000.jpg"]:
        d = send(name, (ROOT / "samples" / name).read_bytes()).json()
        preview = api.get(f"/api/docs/{d['id']}/page/1")
        assert (
            Image.open(io.BytesIO(preview.content)).format == "JPEG"
            and d["fields"]["單號"]["box"]
        )
    assert TestClient(create_app()).get("/api/docs").json() == []


def test_claude_mock_passes_through_rules(api, monkeypatch):
    original = json.loads((ROOT / "samples/doc-007.json").read_text(encoding="utf8"))
    data = {
        k: (
            {n: {"value": v, "reason": ""} for n, v in val.items()}
            if k == "fields"
            else [
                {n: {"value": v, "reason": ""} for n, v in row.items()} for row in val
            ]
        )
        for k, val in original.items()
        if k in ("fields", "rows")
    }
    captured = {}

    def create(**kw):
        captured.update(kw)
        return SimpleNamespace(
            stop_reason="end_turn",
            content=[SimpleNamespace(type="text", text=json.dumps(data))],
        )

    monkeypatch.setattr(claude, "available", lambda: True)
    monkeypatch.setattr(
        claude,
        "client",
        lambda: SimpleNamespace(
            beta=SimpleNamespace(messages=SimpleNamespace(create=create))
        ),
    )
    d = api.post("/api/samples/order?mode=claude").json()
    assert (
        d["fields"]["統一編號"]["status"] == "red"
        and d["fields"]["統一編號"]["box"] is None
    )
    assert (
        captured["messages"][0]["content"][0]["source"]["media_type"]
        == "application/pdf"
    )
    assert (
        captured["output_config"]["format"]["type"] == "json_schema"
        and captured["fallbacks"] == "default"
    )
    assert captured["betas"] == ["server-side-fallback-2026-07-01"]
    monkeypatch.setattr(
        claude,
        "client",
        lambda: SimpleNamespace(
            beta=SimpleNamespace(
                messages=SimpleNamespace(
                    create=lambda **kw: SimpleNamespace(stop_reason="refusal")
                )
            )
        ),
    )
    assert "拒絕" in api.post("/api/samples/delivery?mode=claude").json()["detail"]
    monkeypatch.setattr(claude, "available", lambda: False)
    assert api.get("/api/options").json()["claude"] is False
    assert "未設定" in api.post("/api/samples/order?mode=claude").json()["detail"]


@pytest.mark.parametrize(
    "failure,phrase", [("auth", "認證"), ("rate", "速率"), ("network", "連線")]
)
def test_claude_errors_do_not_expose_sdk_message(monkeypatch, failure, phrase):
    import anthropic
    import httpx

    request = httpx.Request("POST", "https://example.invalid")
    if failure == "network":
        err = anthropic.APIConnectionError(request=request)
    else:
        kind = (
            anthropic.AuthenticationError
            if failure == "auth"
            else anthropic.RateLimitError
        )
        err = kind(
            "internal detail",
            response=httpx.Response(401 if failure == "auth" else 429, request=request),
            body={},
        )

    def fail(**kw):
        raise err

    monkeypatch.setattr(claude, "available", lambda: True)
    monkeypatch.setattr(
        claude,
        "client",
        lambda: SimpleNamespace(
            beta=SimpleNamespace(messages=SimpleNamespace(create=fail))
        ),
    )
    with pytest.raises(claude.ClaudeError, match=phrase) as caught:
        claude.recognize(ROOT / "samples/doc-000.jpg", "image/jpeg")
    assert "internal detail" not in str(caught.value)


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_excel_numeric_cells(api, lang):
    doc = api.post(f"/api/samples/order?lang={lang}").json()
    prefix = "/api/docs/" + doc["id"]
    response = api.post(prefix + "/confirm", json={"version": doc["version"]})
    assert response.is_success
    binary = api.get(prefix + f"/export/xlsx?lang={lang}").content
    header, lines = load_workbook(io.BytesIO(binary)).worksheets

    def check_number(cell, source, fmt):
        assert cell.data_type == "n"
        assert cell.value == float(source["value"])
        assert cell.number_format == fmt

    for col, key in zip("FGH", TOTALS):
        check_number(header[col + "2"], doc["fields"][key], "#,##0.00")
    for index, row in enumerate(doc["rows"], start=2):
        check_number(lines[f"D{index}"], row["數量"], "0")
        check_number(lines[f"E{index}"], row["單價"], "#,##0.00")
        check_number(lines[f"F{index}"], row["金額"], "#,##0.00")
    assert header["B2"].data_type == lines["B2"].data_type == "s"
