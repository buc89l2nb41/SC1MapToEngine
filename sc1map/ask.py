"""명령줄로 질문하기 (MCP를 못 쓰는 에이전트·사람용).

  python -m sc1map.ask maps
  python -m sc1map.ask overview [맵]
  python -m sc1map.ask search 회복 [--map 맵]
  python -m sc1map.ask trigger 41 [--map 맵]
  python -m sc1map.ask unit Marine [--map 맵]
  python -m sc1map.ask location 16 [--map 맵]
  python -m sc1map.ask system victory [--map 맵]     (victory, defeat, objectives, player_spawns, enemy_spawns,
                                                      economy, heal, teleport, variables, texts, rules)
  python -m sc1map.ask doc 05 [--map 맵]             (00~08, 또는 makerhub 초안 이름)
  python -m sc1map.ask json trigger 41 ...           (앞에 json을 붙이면 구조화 데이터로)
"""
from __future__ import annotations

import json
import sys

from . import query as Q


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    as_json = bool(args) and args[0] == "json"
    if as_json:
        args = args[1:]
    mp = None
    if "--map" in args:
        i = args.index("--map")
        mp = args[i + 1] if i + 1 < len(args) else None
        del args[i:i + 2]
    if not args:
        print(__doc__)
        return 1
    cmd, rest = args[0], args[1:]
    arg = " ".join(rest)
    try:
        if cmd == "maps":
            text, data = Q.list_maps()
        elif cmd == "overview":
            text, data = Q.overview(arg or mp)
        elif cmd == "search":
            text, data = Q.search(mp, arg)
        elif cmd == "trigger":
            text, data = Q.trigger(mp, int(arg.lstrip("Tt")))
        elif cmd == "unit":
            text, data = Q.unit(mp, arg)
        elif cmd == "location":
            text, data = Q.location(mp, int(arg.lstrip("Ll")))
        elif cmd == "system":
            text, data = Q.system(mp, arg)
        elif cmd == "doc":
            text, data = Q.read_doc(mp, arg or "00")
        else:
            print(__doc__)
            return 1
    except Q.QueryError as e:
        print(f"오류: {e}")
        return 2
    if as_json:
        print(json.dumps(data, ensure_ascii=False, indent=1, default=str))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
