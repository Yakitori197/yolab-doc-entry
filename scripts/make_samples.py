import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from entry.common import console
from entry.samples import generate

if __name__ == "__main__":
    console()
    p = argparse.ArgumentParser()
    p.add_argument("--root", default="samples")
    p.add_argument("--seed", type=int, default=4218)
    p.add_argument("--count", type=int, default=9)
    a = p.parse_args()
    print(f"已產生 {len(generate(a.root,a.seed,a.count))} 組展示單據。")
