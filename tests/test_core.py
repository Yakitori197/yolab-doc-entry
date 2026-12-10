import json
import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from entry.check import check
from entry.common import ROOT, config, tax, tax_id_ok
from entry.evaluate import flatten, score
from entry.extract import extract
from entry.read import words
from entry.samples import generate


@pytest.fixture
def sample():
    return extract(words(ROOT / "samples/doc-000.pdf"))


@pytest.mark.parametrize(
    "value,ok",
    [
        ("04595257", True),
        ("04595252", True),
        ("10458574", True),
        ("10458575", True),
        ("10458570", True),
        ("123", False),
        ("00000012", False),
        ("abcdefgh", False),
    ],
)
def test_id(value, ok):
    assert tax_id_ok(value) is ok


def test_new_seed_and_faults(tmp_path):
    bases = generate(tmp_path, 87234, 15)
    result = score(bases, ".pdf")
    assert result["exact"] == 15
    assert result["caught"] == result["faults"] and result["faults"] >= 5
    assert not result["missed"]
    assert (
        len(
            {
                json.loads(p.with_suffix(".json").read_text(encoding="utf8"))["layout"]
                for p in bases
            }
        )
        == 3
    )
    for p in bases:
        assert p.with_suffix(".jpg").is_file()


def test_location_and_text(sample):
    fields, rows = sample
    assert (
        fields["種類"]["value"] == "客戶訂單" and rows[0]["料號"]["value"] == "RING-042"
    )
    for cell in flatten(fields, rows).values():
        x, y, r, b = cell["box"]
        assert cell["page"] == 1 and 0 <= x < r <= 1 and 0 <= y < b <= 1


@pytest.mark.parametrize(
    "key,value,target",
    [
        ("日期", "2025-02-30", "日期"),
        ("日期", "2099-03-01", "日期"),
        ("對象", "測試缺漏", "對象"),
        ("統一編號", "00000012", "統一編號"),
        ("小計", "0", "小計"),
        ("稅額", "0", "稅額"),
        ("總計", "0", "總計"),
        ("0.料號", "NEW", "0.料號"),
        ("0.品名", "無對應", "0.品名"),
        ("0.數量", "321", "0.金額"),
        ("0.單價", "", "0.單價"),
        ("0.金額", "200", "0.金額"),
    ],
)
def test_each_rule(sample, key, value, target):
    fields, rows = sample
    cells = flatten(fields, rows)
    cells[key]["value"] = value
    check(fields, rows, *config(), set())
    assert cells[target]["status"] == "red" and cells[target]["reason"]
    assert cells[key]["value"] == value


def test_rounding_tolerance(sample):
    fields, rows = sample
    assert tax(10, 0.05) == 1
    rows[0]["金額"]["value"] = str(int(rows[0]["金額"]["value"]) + 1)
    check(fields, rows, *config(), set())
    assert rows[0]["金額"]["status"] == "green"
    assert fields["小計"]["status"] == "red"


def test_uncertain_operands(sample):
    fields, rows = sample
    fields["稅額"]["value"] = ""
    rows[0]["數量"]["value"] = "06"
    check(fields, rows, *config(), set())
    assert (
        fields["總計"]["status"] == "yellow" and rows[0]["數量"]["status"] == "yellow"
    )


def test_low_confidence_and_duplicate(sample):
    fields, rows = sample
    fields["單號"]["confidence"] = 0.5
    seen = set()
    check(fields, rows, *config(), seen)
    assert fields["單號"]["status"] == "yellow"
    check(fields, rows, *config(), seen)
    assert fields["單號"]["status"] == "red" and "重複" in fields["單號"]["reason"]


def test_invalid_config(tmp_path):
    (tmp_path / "master.toml").write_text("customers = 7", encoding="utf8")
    (tmp_path / "rules.toml").write_text("green = 0.9", encoding="utf8")
    with pytest.raises(ValueError, match="設定檔"):
        config(tmp_path)


@pytest.mark.parametrize(
    "command",
    [["scripts/demo.py", "--check"], ["-m", "entry.evaluate", "--count", "1"]],
)
def test_cp1252(command, tmp_path):
    if "--count" in command:
        command = command + [
            "--root",
            str(tmp_path / "data"),
            "--output",
            str(tmp_path / "metrics.md"),
        ]
    run = subprocess.run(
        [sys.executable, *command],
        cwd=ROOT,
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "cp1252"},
        timeout=150,
    )
    assert run.returncode == 0, run.stderr.decode("utf8", errors="replace")
    assert "離線" in run.stdout.decode("utf8")


def test_wrong_green_report(monkeypatch, tmp_path):
    cells, rows = extract(words(ROOT / "samples/doc-000.pdf"))
    edited = deepcopy(cells)
    edited["單號"]["value"] = "PO11111111"
    from entry import evaluate

    monkeypatch.setattr(evaluate, "extract", lambda _: (edited, rows))
    result = evaluate.score([ROOT / "samples/doc-000"], ".pdf")
    assert result["exact"] == 0
    assert result["missed"] == [
        ("doc-000", "單號", cells["單號"]["value"], "PO11111111", "辨識錯值")
    ]
