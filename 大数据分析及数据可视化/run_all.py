# -*- coding: utf-8 -*-
"""一键运行本仓库全部数据可视化实验（第3章 7 个 + 第4章 2 个，共 9 个）。

用法：在仓库根目录执行 `python run_all.py`。
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    chapters = sorted(ROOT.glob("excel_visualization_ch*"))
    scripts = []
    for ch in chapters:
        scripts += sorted(ch.glob("exp*.py"))
    print(f"共发现 {len(scripts)} 个实验脚本，分属 {len(chapters)} 个章节\n")
    ok, failed = [], []
    for s in scripts:
        rel = s.relative_to(ROOT)
        print("=" * 68)
        print(f"RUN  {rel}")
        proc = subprocess.run([sys.executable, str(s)], cwd=str(s.parent),
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        if proc.returncode == 0:
            ok.append(str(rel))
            tail = (proc.stdout or "").strip().splitlines()[-2:]
            for line in tail:
                print("   ", line)
        else:
            failed.append((str(rel), (proc.stderr or "").strip()[-1200:]))
            print("    [失败]")
    print("\n" + "#" * 68)
    print(f"完成：{len(ok)} 成功 / {len(failed)} 失败")
    for rel, err in failed:
        print(f"\n[失败] {rel}\n{err}")
    print("#" * 68)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
