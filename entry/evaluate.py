import argparse
import json
import math
import statistics
import time
from collections import Counter
from pathlib import Path

from .check import check
from .common import ROOT, console, config
from .extract import extract
from .read import OCRUnavailable, words
from .samples import generate


def flatten(fields, rows):
    result = dict(fields)
    for n, row in enumerate(rows):
        result.update({f"{n}.{k}": v for k, v in row.items()})
    return result


def score(bases, ext, reader=None):
    master, rules = config()
    seen = set()
    correct, counts = Counter(), Counter()
    durations, missed = [], []
    exact = faults = caught = 0
    for base in bases:
        start = time.perf_counter()
        path = base.with_suffix(ext)
        parsed = reader(path) if reader else extract(words(path))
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


def report(bases, seed, reader=None):
    lines = [
        "# 離線辨識評測",
        f"虛構單據、固定測試集。種子 {seed}，{len(bases)} 張原單各產生 PDF 與 JPG。",
        "",
        "逐格依真值與明細列序比對，缺列或多列均計錯。整張全對指原單內容完整抄錄。原單故意印錯仍須另外標紅。",
        "錯綠包括值辨識錯誤或原單異常卻標綠。耗時包含取字、抽取與規則，含首次載入，不含生成與計分。",
    ]
    for ext, title in [(".pdf", "PDF"), (".jpg", "照片")]:
        lines += ["", f"## {title}", ""]
        try:
            s = score(bases, ext, reader)
        except OCRUnavailable as exc:
            lines.append(f"未執行。{exc}")
            continue
        lines += [
            f"整張全對 {s['exact']}/{s['n']}。故意錯誤標紅 {s['caught']}/{s['faults']}。錯綠欄位 {len(s['missed'])}。",
            f"處理時間中位數 {s['median']:.1f} ms，P95 {s['p95']:.1f} ms。",
            "",
            "| 欄位 | 正確／比對格數 | 正確率 |",
            "|---|---:|---:|",
        ]
        for k, n in s["counts"].items():
            c = s["correct"][k]
            lines.append(f"| {k} | {c}/{n} | {c/n:.1%} |")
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
    p.add_argument("--root", type=Path, default=ROOT / "data/eval")
    p.add_argument("--output", type=Path, default=ROOT / "docs/metrics.md")
    p.add_argument("--seed", type=int, default=4218)
    p.add_argument("--count", type=int, default=63)
    a = p.parse_args()
    if a.count < 1:
        p.error("單據數量至少一張")
    result = report(generate(a.root, a.seed, a.count), a.seed)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(result, encoding="utf-8", newline="\n")
    print(result)


if __name__ == "__main__":
    main()
