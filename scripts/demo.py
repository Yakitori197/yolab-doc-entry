"""M1 非互動預覽，M2 才啟動網頁。"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from entry.common import ROOT, console, config
from entry.read import words
from entry.extract import extract
from entry.check import check

if __name__ == "__main__":
    console()
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true", help="執行離線預覽")
    p.add_argument("file", type=Path, nargs="?", default=ROOT / "samples/doc-002.pdf")
    args = p.parse_args()
    fields, rows = check(*extract(words(args.file)), *config(), set())
    print("離線模式：OCR＋規則抽取")
    for group in [fields, *rows]:
        print(
            " | ".join(
                f"{k} {v['value']} [{v['status']}] {v['reason']}"
                for k, v in group.items()
            )
        )
