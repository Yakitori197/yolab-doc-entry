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
    if args.file.suffix.lower() not in {".pdf", ".jpg", ".jpeg", ".png"}:
        p.exit(2, "不支援此格式，請提供 PDF、JPG 或 PNG。\n")
    if not args.file.is_file():
        p.exit(2, "找不到指定的單據檔案。\n")
    from entry.read import OCRUnavailable

    try:
        tokens = words(args.file)
    except OCRUnavailable as exc:
        p.exit(2, f"{exc}\n")
    except Exception:
        # PDF and image decoders raise different exceptions for corrupt inputs.
        p.exit(2, "無法讀取單據，請確認檔案可開啟且未加密。\n")
    if not tokens:
        p.exit(2, "未讀到文字，請提供有文字層的 PDF 或清晰的單據照片。\n")
    fields, rows = extract(tokens)
    if not rows and not any(cell["value"] for cell in fields.values()):
        p.exit(2, "未辨識到單據欄位，請確認內容與版面。\n")
    check(fields, rows, *config(), set())
    print("離線模式：OCR＋規則抽取")
    for group in [fields, *rows]:
        print(
            " | ".join(
                f"{k} {v['value']} [{v['status']}] {v['reason']}"
                for k, v in group.items()
            )
        )
