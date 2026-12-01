"""사용법:  python -m sc1map [맵 파일 또는 폴더 ...] [-o 출력 폴더]

인자를 안 주면 maps/ 폴더의 .scm/.scx를 모두 분석해 output/<맵 이름>/ 에 씁니다.
"""
from __future__ import annotations

import argparse
import glob
import os
import sys
import traceback

from .analyze import analyze
from .report import Report, slug


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="sc1map", description="스타1 유즈맵 분석 → 기획서")
    ap.add_argument("paths", nargs="*", default=["maps"])
    ap.add_argument("-o", "--out", default="output")
    args = ap.parse_args(argv)

    files = []
    for p in args.paths:
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(p, "*.sc[mx]")))
        else:
            files.append(p)
    if not files:
        print("분석할 맵이 없습니다 (.scm / .scx)")
        return 1
    fails = 0
    for f in files:
        try:
            m = analyze(f)
            name = os.path.splitext(os.path.basename(f))[0]
            out = os.path.join(args.out, slug(name))
            Report(m).write(out)
            n = sum(1 for t in m["triggers"] if not t["empty"])
            print(f"[완료] {f} → {out}  (트리거 {n}, 유닛 {len(m['placed_units'])}, 경고 {len(m['warnings'])})")
        except Exception as e:  # 맵 하나 실패해도 나머지는 계속
            fails += 1
            print(f"[실패] {f}: {e}")
            traceback.print_exc()
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
