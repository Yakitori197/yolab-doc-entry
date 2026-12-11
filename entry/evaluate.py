import argparse
import json
import math
import statistics
from functools import partial
import time
from collections import Counter
from pathlib import Path

from .check import check
from .common import EN_FIELDS, ROOT, console, config
from .extract import extract
from .read import OCRUnavailable, words
from .samples import generate


def flatten(fields, rows):
    result = dict(fields)
    for n, row in enumerate(rows):
        result.update({f"{n}.{k}": v for k, v in row.items()})
    return result


def score(bases, ext, reader=None, locale="zh"):
    master, rules = config(locale=locale)
    parse = partial(extract, locale="en") if locale == "en" else extract
    seen = set()
    correct, counts = Counter(), Counter()
    durations, missed = [], []
    exact = faults = caught = 0
    for base in bases:
        start = time.perf_counter()
        path = base.with_suffix(ext)
        parsed = reader(path) if reader else parse(words(path))
        fields, rows = check(*parsed, master, rules, seen)
        durations.append(time.perf_counter() - start)
        actual = flatten(fields, rows)
        truth = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
        expected = flatten(truth["fields"], truth["rows"])
        clean = True
        for key in sorted(expected.keys() | actual.keys()):
            name = key.split(".")[-1]
            counts[name] += 1
            cell = actual.get(key, {})
            good = key in expected and cell.get("value") == expected[key]
            correct[name] += int(good)
            clean &= good
            injected = key in truth["errors"]
            faults += int(injected)
            caught += int(injected and cell.get("status") == "red")
            if (not good or injected) and cell.get("status") == "green":
                missed.append(
                    (
                        base.name,
                        key,
                        expected.get(key, "〈多出欄位〉"),
                        cell["value"],
                        "原單異常" if injected else "辨識錯值",
                    )
                )
        exact += int(clean)
    ms = sorted(t * 1000 for t in durations)
    return dict(
        correct=correct,
        counts=counts,
        exact=exact,
        faults=faults,
        caught=caught,
        missed=missed,
        median=statistics.median(ms),
        p95=ms[math.ceil(len(ms) * 0.95) - 1],
        n=len(ms),
    )


def report(bases, seed, reader=None, locale="zh"):
    lines = [
        "# 離線辨識評測",
        f"虛構單據、固定測試集。種子 {seed}，{len(bases)} 張原單各產生 PDF 與 JPG。",
        "",
        "逐格依真值與明細列序比對，缺列或多列均計錯。整張全對指原單內容完整抄錄。原單故意印錯仍須另外標紅。",
        "錯綠包括值辨識錯誤或原單異常卻標綠。耗時包含取字、抽取與規則，含首次載入，不含生成與計分。",
    ]
    english = locale == "en"
    if english:
        lines = [
            "# Offline extraction benchmark",
            f"Fixed fictional dataset. Seed {seed}, {len(bases)} originals, each rendered as PDF and JPG.",
            "",
            "Each field is compared with JSON ground truth in row order. Missing and extra rows count as errors.",
            "Exact matches include faithfully copied errors. A false green is a misread or deliberately incorrect value marked green.",
            "Timing includes cold start, reading, extraction and checks. Generation and scoring are excluded.",
        ]
    for ext, title in [(".pdf", "PDF"), (".jpg", "照片")]:
        if english and ext == ".jpg":
            title = "Simulated photos"
        lines += ["", f"## {title}", ""]
        try:
            s = score(bases, ext, reader, locale)
        except OCRUnavailable as exc:
            if english:
                raise
            lines.append(f"未執行。{exc}")
            continue
        lines += (
            [
                f"Exact matches {s['exact']}/{s['n']}. Injected errors flagged red {s['caught']}/{s['faults']}. False greens {len(s['missed'])}.",
                f"Median time {s['median']:.1f} ms, P95 {s['p95']:.1f} ms.",
                "",
                "| Field | Correct / compared | Accuracy |",
                "|---|---:|---:|",
            ]
            if english
            else [
                f"整張全對 {s['exact']}/{s['n']}。故意錯誤標紅 {s['caught']}/{s['faults']}。錯綠欄位 {len(s['missed'])}。",
                f"處理時間中位數 {s['median']:.1f} ms，P95 {s['p95']:.1f} ms。",
                "",
                "| 欄位 | 正確／比對格數 | 正確率 |",
                "|---|---:|---:|",
            ]
        )
        for k, n in s["counts"].items():
            c = s["correct"][k]
            if english:
                k = EN_FIELDS[k]
            lines.append(f"| {k} | {c}/{n} | {c/n:.1%} |")
        if english:
            lines += [
                "",
                "### False greens",
                "",
                "| Document | Field (zero-based row) | Original | Extracted | Type |",
                "|---|---|---|---|---|",
            ]
            for name, key, original, value, reason in s["missed"]:
                prefix, sep, field = key.rpartition(".")
                kind = "Injected error" if reason == "原單異常" else "Misread"
                if original == "〈多出欄位〉":
                    original = "(extra)"
                lines.append(
                    f"| {name} | {prefix}{sep}{EN_FIELDS[field]} | {original} | {value} | {kind} |"
                )
            if not s["missed"]:
                lines.append("| None | | | | |")
            continue
        lines += [
            "",
            "### 錯了卻沒被標出來的欄位",
            "",
            "| 單據 | 欄位（明細自 0 起） | 原單 | 抽取 | 類型 |",
            "|---|---|---|---|---|",
        ]
        lines += ["| " + " | ".join(row) + " |" for row in s["missed"]] or [
            "| 無 | | | | |"
        ]
    return "\n".join(lines) + "\n"


def main():
    console()
    p = argparse.ArgumentParser()
    p.add_argument("--locale", choices=("zh", "en"), default="zh")
    p.add_argument("--root", type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--seed", type=int)
    p.add_argument("--count", type=int)
    a = p.parse_args()
    english = a.locale == "en"
    a.root = a.root or ROOT / ("data/eval-en" if english else "data/eval")
    a.output = a.output or ROOT / (
        "docs/metrics-en.md" if english else "docs/metrics.md"
    )
    if a.seed is None:
        a.seed = 5150 if english else 4218
    if a.count is None:
        a.count = 36 if english else 63
    if a.count < 1:
        p.error("單據數量至少一張")
    result = report(
        generate(a.root, a.seed, a.count, a.locale), a.seed, locale=a.locale
    )
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(result, encoding="utf-8", newline="\n")
    print(result)


if __name__ == "__main__":
    main()
