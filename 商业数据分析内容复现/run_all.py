# -*- coding: utf-8 -*-
"""批量运行全部实验脚本，并汇总成功/失败情况。

用法：在仓库根目录执行 `python run_all.py`。
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    scripts = sorted(ROOT.glob("chapter*/exp*.py"))
    print(f"共发现 {len(scripts)} 个实验脚本\n")
    ok, failed = [], []
    for s in scripts:
        rel = s.relative_to(ROOT)
        print("=" * 70)
        print(f"RUN  {rel}")
        print("=" * 70)
        proc = subprocess.run(
            [sys.executable, str(s)],
            cwd=str(s.parent),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode == 0:
            ok.append(str(rel))
            # 仅在末尾摘要中汇报
        else:
            failed.append((str(rel), proc.stderr.strip()[-1500:]))
        tail = (proc.stdout or "").strip().splitlines()[-3:]
        for line in tail:
            print("   ", line)

    print("\n" + "#" * 70)
    print(f"完成：{len(ok)} 成功 / {len(failed)} 失败")
    for rel, err in failed:
        print(f"\n[失败] {rel}\n{err}")
    print("#" * 70)


if __name__ == "__main__":
    main()
