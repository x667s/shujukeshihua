# -*- coding: utf-8 -*-
"""批量运行第3章「动态图表」全部实验脚本。"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    scripts = sorted(HERE.glob("exp*.py"))
    print(f"第3章共 {len(scripts)} 个实验脚本")
    ok, failed = [], []
    for s in scripts:
        proc = subprocess.run([sys.executable, str(s)], cwd=str(HERE),
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        if proc.returncode == 0:
            ok.append(s.name)
            for line in (proc.stdout or "").strip().splitlines()[-2:]:
                print("   ", line)
        else:
            failed.append((s.name, (proc.stderr or "").strip()[-1200:]))
    print(f"\n完成：{len(ok)} 成功 / {len(failed)} 失败")
    for name, err in failed:
        print(f"\n[失败] {name}\n{err}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
