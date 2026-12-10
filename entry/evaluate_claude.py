import argparse
from collections import Counter
from datetime import date
from . import claude
from .common import ROOT, console
from .samples import generate
from .evaluate import report


def main():
    console()
    p = argparse.ArgumentParser()
    p.add_argument("--confirm-cost", action="store_true")
    args = p.parse_args()
    count = 63
    print(
        f"{count} 張 PDF、{count} 張照片，共 {count*2} 次請求。粗估每張輸入 2500、輸出 1800 tokens，合計輸入 {count*2*2500:,}、輸出 {count*2*1800:,} tokens。",
        flush=True,
    )
    if not args.confirm_cost:
        return
    if not claude.available():
        p.exit(2, claude.NO_CREDENTIAL + "\n")
    used = Counter()
    models = set()

    def recognize(path):
        fields, rows, msg = claude.recognize(
            path, "application/pdf" if path.suffix == ".pdf" else "image/jpeg"
        )
        used["input"] += msg.usage.input_tokens
        used["output"] += msg.usage.output_tokens
        models.add(msg.model)
        return fields, rows

    bases = generate(ROOT / "data/eval-claude", 4218, count)
    try:
        result = report(bases, 4218, recognize).replace(
            "離線辨識評測", "Claude 辨識評測", 1
        )
    except claude.ClaudeError as exc:
        p.exit(2, str(exc) + "\n")
    result += f"\n日期 {date.today()}，請求模型 {claude.model()}，回傳模型 {', '.join(sorted(models))}。實際輸入 {used['input']}、輸出 {used['output']} tokens。\n"
    (ROOT / "docs/metrics-claude.md").write_text(result, encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
