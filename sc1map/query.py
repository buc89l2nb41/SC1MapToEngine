"""분석 결과에 대한 질문 답하기 (MCP 서버와 명령줄이 같이 씀).

모든 함수는 (마크다운 글, 구조화 데이터)를 돌려줍니다.
분석이 안 된 맵은 처음 물을 때 자동으로 분석합니다.
"""
from __future__ import annotations

import glob
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAPS_DIR = Path(os.environ.get("SC1MAP_MAPS_DIR") or ROOT / "maps")
OUT_DIR = Path(os.environ.get("SC1MAP_OUTPUT_DIR") or ROOT / "output")

DOCS = {
    "00": "00 기획 요약.md", "01": "01 개요.md", "02": "02 유닛과 능력치.md", "03": "03 업그레이드와 기술.md",
    "04": "04 맵과 로케이션.md", "05": "05 게임 시스템.md", "06": "06 트리거 전체.md",
    "07": "07 문구와 연출.md", "08": "08 엔진 이식 가이드.md",
}
DOC_ALIASES = {
    "요약": "00", "summary": "00", "개요": "01", "overview": "01", "유닛": "02", "units": "02",
    "업그레이드": "03", "upgrades": "03", "맵": "04", "로케이션": "04", "map": "04", "locations": "04",
    "시스템": "05", "systems": "05", "트리거": "06", "triggers": "06", "문구": "07", "texts": "07",
    "이식": "08", "porting": "08",
}
SYSTEMS = ["victory", "defeat", "objectives", "player_spawns", "enemy_spawns", "economy", "heal",
           "teleport", "variables", "texts", "rules"]


class QueryError(Exception):
    pass


# ---------------------------------------------------------------- 맵 찾기
def _slug(name: str) -> str:
    from .report import slug
    return slug(name)


def _norm(s: str) -> str:
    return re.sub(r"[\W_]+", "", s).lower()


def map_files() -> list[Path]:
    return sorted(Path(p) for p in glob.glob(str(MAPS_DIR / "*.sc[mx]")))


def analyzed() -> list[Path]:
    return sorted(p.parent.parent for p in OUT_DIR.glob("*/data/model.json"))


def resolve(map_name: str | None) -> Path:
    """맵 이름·파일 이름·폴더 이름 일부 → output/<맵> 폴더. 분석 안 됐으면 분석."""
    files = map_files()
    outs = analyzed()
    cands = {}
    for f in files:
        cands[f.stem] = ("file", f)
    for o in outs:
        cands.setdefault(o.name, ("out", o))
        try:
            nm = json.loads((o / "data" / "model.json").read_text(encoding="utf-8"))["info"]["name"]
            cands.setdefault(nm, ("out", o))
        except Exception:
            pass
    if not map_name:
        keys = {(_slug(k) if t == "file" else v.name) for k, (t, v) in cands.items()}
        if len(keys) == 1:
            map_name = next(iter(cands))
        else:
            raise QueryError("맵이 여러 개입니다. map 이름을 주세요: " + ", ".join(sorted(keys)))
    q = _norm(map_name)
    hit = [(k, v) for k, v in cands.items() if _norm(k) == q] or \
          [(k, v) for k, v in cands.items() if q and q in _norm(k)]
    if not hit:
        raise QueryError(f"'{map_name}' 맵을 찾지 못했습니다. list_maps로 목록을 보세요.")
    kind, path = hit[0][1]
    if kind == "out":
        return path
    out = OUT_DIR / _slug(path.stem)
    if not (out / "data" / "model.json").exists():
        analyze_file(path)
    return out


def analyze_file(path: Path) -> Path:
    from .analyze import analyze
    from .report import Report
    m = analyze(str(path))
    out = OUT_DIR / _slug(path.stem)
    Report(m).write(str(out))
    return out


def load(out: Path) -> dict:
    return json.loads((out / "data" / "model.json").read_text(encoding="utf-8"))


def summary_written(out: Path) -> bool:
    p = out / "기획서" / DOCS["00"]
    return p.exists() and "status: 작성 전" not in p.read_text(encoding="utf-8")[:300]


# ---------------------------------------------------------------- 질문들
def list_maps():
    rows, data = [], []
    seen = set()
    for f in map_files():
        out = OUT_DIR / _slug(f.stem)
        done = (out / "data" / "model.json").exists()
        seen.add(out.name)
        item = {"map": f.stem, "file": f.name, "analyzed": done, "folder": str(out) if done else None,
                "summary_written": done and summary_written(out)}
        if done:
            m = load(out)
            item.update(name=m["info"]["name"], triggers=sum(1 for t in m["triggers"] if not t["empty"]),
                        signals=[s[0] for s in m["genre_signals"]])
        data.append(item)
    for out in analyzed():
        if out.name not in seen:
            m = load(out)
            data.append({"map": out.name, "file": m["info"]["file"], "analyzed": True, "folder": str(out),
                         "summary_written": summary_written(out), "name": m["info"]["name"],
                         "triggers": sum(1 for t in m["triggers"] if not t["empty"]),
                         "signals": [s[0] for s in m["genre_signals"]], "note": "maps/에 원본 없음"})
    if not data:
        return "분석할 맵이 없습니다. maps/ 폴더에 .scm/.scx를 넣으세요.", {"maps": []}
    for d in data:
        rows.append(f"- **{d['map']}** ({d['file']}) — " + (
            f"분석됨, 트리거 {d['triggers']}개, 기획 요약 {'있음' if d['summary_written'] else '아직 없음'}; "
            f"신호: {', '.join(d['signals'])}" if d["analyzed"] else "아직 분석 안 됨"))
    return "\n".join(["## 맵 목록", ""] + rows), {"maps": data}


def overview(map_name=None):
    out = resolve(map_name)
    m = load(out)
    i, s = m["info"], m["systems"]
    tby = {t["index"]: t for t in m["triggers"]}
    name = lambda ix: f"T{ix} {tby[ix]['title']}".strip()
    humans = ", ".join(f"P{p}" for p in m["humans"])
    comps = ", ".join(f"P{p}({m['players'][p - 1]['race']})" for p in m["computers"])
    lines = [f"## {i['name']}", "",
             f"- 파일: {i['file']} · {i['version_label']} · {i['width']}×{i['height']} · {i['tileset']}",
             f"- 사람: {humans} / 컴퓨터: {comps}",
             f"- 트리거 {sum(1 for t in m['triggers'] if not t['empty'])}개, 배치 유닛 {len(m['placed_units'])}개, "
             f"사용 로케이션 {len(m['locations'])}개",
             f"- 승리: {', '.join(name(x) for x in s['victory']) or '없음'}",
             f"- 패배: {', '.join(name(x) for x in s['defeat']) or '없음'}",
             "- 장르 신호: " + "; ".join(f"{a} ({b})" for a, b in m["genre_signals"])]
    if m["warnings"]:
        lines.append("- 주의: " + " / ".join(m["warnings"]))
    data = {"folder": str(out), "info": {k: v for k, v in i.items() if k != "archive_files"},
            "humans": m["humans"], "computers": m["computers"], "victory": s["victory"], "defeat": s["defeat"],
            "signals": m["genre_signals"], "summary_written": summary_written(out)}
    if summary_written(out):
        text = (out / "기획서" / DOCS["00"]).read_text(encoding="utf-8")
        body = text.split("---", 2)[-1].strip()
        lines += ["", "### 기획 요약 (00 문서)", "", body]
    else:
        lines += ["", "기획 요약(00 문서)은 아직 비어 있습니다. 01~08 문서를 읽고 채워야 합니다."]
    return "\n".join(lines), data


def read_doc(map_name=None, doc="00"):
    out = resolve(map_name)
    key = DOC_ALIASES.get(str(doc).strip().lower(), str(doc).strip()[:2].zfill(2))
    if key in DOCS:
        p = out / "기획서" / DOCS[key]
    else:
        p = out / "makerhub" / (doc if doc.endswith(".md") else doc + ".md")
    if not p.exists():
        names = list(DOCS.values()) + [f"makerhub/{x.name}" for x in (out / "makerhub").glob("*.md")]
        raise QueryError(f"문서 '{doc}'가 없습니다. 있는 문서: " + ", ".join(names))
    text = p.read_text(encoding="utf-8")
    return text, {"path": str(p), "chars": len(text)}


def _tline(t):
    return f"T{t['index']} {t['title']}".strip()


def trigger(map_name=None, index=1):
    out = resolve(map_name)
    m = load(out)
    t = next((x for x in m["triggers"] if x["index"] == int(index)), None)
    if not t:
        raise QueryError(f"T{index}가 없습니다 (1~{len(m['triggers'])}).")
    if t["empty"]:
        return f"T{index}는 빈 트리거 칸입니다.", {"trigger": t}
    lines = [f"## {_tline(t)}", "", f"- 실행 주체: {t['owner_text']} ({t.get('owner_side', '')})",
             f"- 반복: {'예' if t['repeat'] else '아니오'}", "", "**조건**"]
    lines += [f"{n}. {c['ko']}" for n, c in enumerate(t["conditions"], 1)] or ["- (없음)"]
    lines += ["", "**행동**"] + [f"{n}. {a['ko']}" for n, a in enumerate(t["actions"], 1)]
    lines += ["", "```text"] + [c["code"] for c in t["conditions"]] + ["--"] + [a["code"] for a in t["actions"]] + ["```"]
    clean = {k: v for k, v in t.items()}
    return "\n".join(lines), {"trigger": clean}


def unit(map_name=None, name=""):
    out = resolve(map_name)
    m = load(out)
    q = _norm(name)
    hits = [u for u in m["unit_settings"] if q and (q in _norm(u["unit"]) or q in _norm(u["custom_name"]))]
    if not hits:
        # 설정을 안 바꾼 유닛도 배치·트리거에 있으면 찾음
        names = {u["unit"] for u in m["placed_units"]} | set(m["unit_refs"])
        found = [n for n in names if q and q in _norm(n)]
        if not found:
            raise QueryError(f"'{name}' 유닛을 찾지 못했습니다.")
        return f"'{found[0]}'는 능력치를 바꾸지 않은 유닛(원작 기본값)입니다. 관련 트리거: " + \
            ", ".join(f"T{i}" for i in m["unit_refs"].get(found[0], [])), {"units": found}
    lines, data = [], []
    for u in hits[:5]:
        full = f"{u['unit']} [{u['custom_name'].strip()}]" if u["custom_name"].strip() else u["unit"]
        placed = {}
        for p in m["placed_units"]:
            if p["unit_id"] == u["unit_id"]:
                placed[p["owner"]] = placed.get(p["owner"], 0) + 1
        spawns = [s for s in m["systems"]["spawns"] if s["unit_id"] == u["unit_id"]]
        refs = m["unit_refs"].get(full, [])
        gw, aw = u.get("ground_weapon"), u.get("air_weapon")
        atk = []
        if gw:
            atk.append(f"지상 {gw['damage']}+{gw['upgrade_bonus']} ({gw['weapon']})")
        if aw and (not gw or aw["weapon_id"] != gw["weapon_id"]):
            atk.append(f"공중 {aw['damage']}+{aw['upgrade_bonus']} ({aw['weapon']})")
        d = u.get("default")
        lines += [f"## {u['custom_name'].strip() or u['unit']} ({u['unit']})", "",
                  f"- 체력 {u['hp']} / 보호막 {u['shield']} / 방어 {u['armor']}",
                  f"- 공격: {', '.join(atk) or '없음'}",
                  f"- 비용 미네랄 {u['minerals']} / 가스 {u['gas']}, 생산 {u['build_time_frames']}프레임 "
                  f"(약 {u['build_time_frames'] / 24:.1f}초)",
                  f"- 원작 기본: 체력 {d[0]}, 보호막 {d[1]}, 방어 {d[2]}, 비용 {d[3]}/{d[4]}" if d else "- 원작 기본: (표에 없음)",
                  "- 배치: " + (", ".join(f"P{o} {c}개" for o, c in sorted(placed.items())) or "없음"),
                  "- 생성: " + ("; ".join(f"T{s['trigger']} {s['title']} → {s['loc_name']}에 {s['count']}개"
                                         for s in spawns[:10]) or "없음"),
                  "- 관련 트리거: " + (", ".join(f"T{i}" for i in refs) or "없음"), ""]
        data.append({**u, "placed_by_owner": placed, "spawns": spawns, "trigger_refs": refs})
    if len(hits) > 5:
        lines.append(f"(그 밖에 {len(hits) - 5}개 더 있음 — 이름을 더 자세히 주세요)")
    return "\n".join(lines), {"units": data}


def location(map_name=None, index=1):
    out = resolve(map_name)
    m = load(out)
    l = next((x for x in m["locations"] if x["index"] == int(index)), None)
    if not l:
        al = next((x for x in m["all_locations"] if x["index"] == int(index)), None)
        if al:
            return f"L{index}는 정의돼 있지만 트리거에서 쓰지 않습니다.", {"location": al}
        raise QueryError(f"L{index}가 없습니다.")
    from .report import elev
    lines = [f"## L{l['index']} {l['name']}", "",
             f"- 위치(타일): 왼쪽 위 ({l['left'] // 32}, {l['top'] // 32}), 크기 {l['width'] // 32}×{l['height'] // 32}",
             f"- 위치(픽셀): ({l['left']}, {l['top']}) ~ ({l['right']}, {l['bottom']})",
             f"- 감지 대상: {elev(l['elevation_flags'])}", "", "**역할 (트리거에서 추정)**"]
    lines += [f"- {k}: {', '.join(f'T{i}' for i in v)}" for k, v in l["roles"].items()]
    lines += ["", "**관련 트리거 이름**: " + (", ".join(l["trigger_titles"]) or "없음"), "", "**안에 있는 배치 유닛**"]
    lines += [f"- P{u['owner']} {u['unit']} ×{u['count']}" for u in l["units_inside"][:20]] or ["- 없음"]
    return "\n".join(lines), {"location": l}


def system(map_name=None, kind="victory"):
    out = resolve(map_name)
    m = load(out)
    s = m["systems"]
    tby = {t["index"]: t for t in m["triggers"]}

    def describe(ix):
        t = tby[ix]
        return (f"- **{_tline(t)}** ({t['owner_text']}): "
                f"{' 그리고 '.join(c['ko'] for c in t['conditions']) or '조건 없음'} → "
                f"{' → '.join(a['ko'] for a in t['actions'] if a['raw']['type'] != 47)}")

    k = kind.lower()
    if k in ("victory", "defeat"):
        ids = s[k]
        return "\n".join([f"## {'승리' if k == 'victory' else '패배'} 조건", ""] + [describe(i) for i in ids] or ["없음"]), {k: ids}
    if k == "objectives":
        lines = ["## 목표물", ""] + [f"- {u}: " + "; ".join(f"T{i} {c}" for i, c in v) for u, v in s["objectives"].items()]
        return "\n".join(lines), {"objectives": s["objectives"]}
    if k in ("player_spawns", "enemy_spawns"):
        side = "사람" if k == "player_spawns" else "컴퓨터"
        rows = [x for x in s["spawns"] if x["side"] == side]
        lines = [f"## {'플레이어 유닛 지급' if side == '사람' else '적 생성'} ({len(rows)}건, 합계 {sum(x['count'] for x in rows)})", ""]
        lines += [f"- T{x['trigger']} {x['title']}: {x['unit']} ×{x['count']} → {x['loc_name']}"
                  f"{' (반복)' if x['repeat'] else ''} / 조건: {x['when']}" for x in rows]
        return "\n".join(lines), {"spawns": rows}
    if k == "economy":
        lines = ["## 경제·보상", ""] + [f"- {_tline(tby[r['trigger']])}: {r['text']}{' (반복)' if r['repeat'] else ''}"
                                        f" / 조건: {r['when']}" for r in s["rewards"]]
        if s.get("board_names"):
            lines += ["", "화면 이름: " + ", ".join(f"{a} 점수 = \"{b}\"" for a, b in s["board_names"].items())]
        return "\n".join(lines), {"rewards": s["rewards"], "scores": s["scores"], "board_names": s.get("board_names")}
    if k == "heal":
        return "\n".join(["## 회복", ""] + [describe(h["trigger"]) for h in s["heals"]]), {"heals": s["heals"]}
    if k == "teleport":
        lines = ["## 순간이동", ""] + [f"- {_tline(tby[t['trigger']])} ({t['side']}): L{t['from']} → L{t['to']} / 조건: {t['when']}"
                                       for t in s["teleports"]]
        return "\n".join(lines), {"teleports": s["teleports"]}
    if k == "variables":
        lines = ["## 변수", "", "### 스위치"]
        for n, v in s["switches"].items():
            lines.append(f"- {n}: 바꿈 {', '.join(f'T{i} {op}' for i, op in v['set']) or '-'} / "
                         f"확인 {', '.join(f'T{i} {st}' for i, st in v['read']) or '-'}")
        lines += ["", "### 데스 값"] + ([f"- {n}: 쓰기 {v['write']} / 읽기 {v['read']}" for n, v in s["deaths"].items()] or ["- 없음"])
        lines += ["", f"EUD 조건·행동: {s['eud_count']}개"]
        return "\n".join(lines), {"switches": s["switches"], "deaths": s["deaths"], "eud": s["eud_count"]}
    if k == "texts":
        lines = ["## 화면 문구", ""] + [f"- {_tline(tby[x['trigger']])}: {x['text']}" for x in s["texts"]]
        if m["briefing"]:
            lines += ["", "### 브리핑"] + [f"> {b}" for b in m["briefing"]]
        return "\n".join(lines), {"texts": s["texts"], "briefing": m["briefing"]}
    if k == "rules":
        ids = [t["index"] for t in m["triggers"] if "rule" in t["categories"] or "defeat" in t["categories"]]
        return "\n".join(["## 규칙 강제·패배", ""] + [describe(i) for i in ids]), {"triggers": ids}
    raise QueryError(f"kind는 {', '.join(SYSTEMS)} 중 하나입니다.")


def search(map_name=None, query="", limit=20):
    """트리거(이름·설명·원문), 문구, 유닛, 로케이션 역할, 기획 요약에서 낱말 찾기."""
    out = resolve(map_name)
    m = load(out)
    words = [_norm(w) for w in query.split() if _norm(w)]
    if not words:
        raise QueryError("찾을 낱말을 주세요.")

    def ok(text):
        n = _norm(text)
        return all(w in n for w in words)

    hits = []
    for t in m["triggers"]:
        if t["empty"]:
            continue
        from .analyze import CATS
        blob = " ".join([t["title"], t["owner_text"]] + [CATS.get(c, c) for c in t["categories"]]
                        + [c["ko"] + c["code"] for c in t["conditions"]]
                        + [a["ko"] + a["code"] for a in t["actions"]])
        if ok(blob):
            hits.append({"kind": "trigger", "ref": f"T{t['index']}", "title": t["title"],
                         "text": " / ".join(a["ko"] for a in t["actions"] if a["raw"]["type"] != 47)[:300]})
    for u in m["unit_settings"]:
        if ok(u["unit"] + " " + u["custom_name"]):
            hits.append({"kind": "unit", "ref": u["unit"], "title": u["custom_name"].strip(),
                         "text": f"체력 {u['hp']}, 방어 {u['armor']}, 비용 {u['minerals']}/{u['gas']}"})
    for l in m["locations"]:
        if ok(f"L{l['index']} {l['name']} " + " ".join(l["roles"]) + " " + " ".join(l["trigger_titles"])):
            hits.append({"kind": "location", "ref": f"L{l['index']}", "title": l["name"],
                         "text": ", ".join(l["roles"])})
    summ = out / "기획서" / DOCS["00"]
    if summary_written(out):
        for line in summ.read_text(encoding="utf-8").splitlines():
            if line.strip() and ok(line):
                hits.append({"kind": "summary", "ref": "00 기획 요약", "title": "", "text": line.strip()[:300]})
    total = len(hits)
    hits = hits[:int(limit)]
    lines = [f"## '{query}' 찾기 결과 {total}건" + (f" (앞 {len(hits)}건)" if total > len(hits) else ""), ""]
    lines += [f"- [{h['kind']}] **{h['ref']}** {h['title']}: {h['text']}" for h in hits] or ["- 없음"]
    return "\n".join(lines), {"total": total, "hits": hits}


# ---------------------------------------------------------------- 자연어 질문 → 알맞은 질문 함수
INTENTS = [
    (("이기", "이겨", "승리", "클리어", "victory", "win"), "victory", "승리 조건"),
    (("지는", "지면", "져", "패배", "게임오버", "죽으면", "defeat", "lose"), "defeat", "패배 조건"),
    (("목표", "보스", "objective"), "objectives", "목표물"),
    (("회복", "치료", "힐", "heal"), "heal", "회복"),
    (("순간이동", "텔레포트", "워프", "이동문", "teleport"), "teleport", "순간이동"),
    (("경제", "돈", "골드", "gold", "미네랄", "자원", "보상", "교환", "economy"), "economy", "경제·보상"),
    (("웨이브", "매복", "적", "몹", "enemy", "wave"), "enemy_spawns", "적 생성"),
    (("지급", "부활", "영웅", "시작유닛", "spawn"), "player_spawns", "플레이어 유닛 지급"),
    (("규칙", "반칙", "치트", "금지", "rule"), "rules", "규칙 강제"),
    (("스위치", "변수", "switch", "variable"), "variables", "변수"),
    (("문구", "대사", "메시지", "브리핑", "text"), "texts", "화면 문구"),
]
_PARTICLE = re.compile(r"(은|는|이|가|을|를|에서|에게|에|의|로|으로|도|만|랑|하고|이야|야|요|까)$")
_STOP = {"어디", "어디서", "뭐", "뭐야", "무엇", "어떻게", "있어", "있나", "나와", "돼", "되나", "알려줘", "줘",
         "어떤", "얼마", "몇", "언제", "왜", "맵", "이", "그", "the", "is", "what", "where", "how"}


def refs_in(text: str) -> list[str]:
    seen = []
    for r in re.findall(r"(?<![0-9A-Za-z])([TL]\d+)(?![0-9A-Za-z])", text):
        if r not in seen:
            seen.append(r)
    return seen


def ask(map_name=None, question=""):
    """'회복은 어디서?', 'T41', '해병 능력치' 같은 질문 → 알맞은 질문 함수로 답한다."""
    q = question.strip()
    if not q:
        raise QueryError("질문을 적어 주세요.")
    route = None
    m = re.search(r"(?<![A-Za-z])[Tt](\d+)(?!\d)", q)
    if m:
        text, data = trigger(map_name, int(m.group(1)))
        route = ("trigger", f"트리거 T{m.group(1)}", "06 트리거 전체")
    elif re.search(r"(?<![A-Za-z])[Ll](\d+)(?!\d)", q):
        n = int(re.search(r"(?<![A-Za-z])[Ll](\d+)(?!\d)", q).group(1))
        text, data = location(map_name, n)
        route = ("location", f"로케이션 L{n}", "04 맵과 로케이션")
    else:
        tokens = [_PARTICLE.sub("", t) for t in re.findall(r"\w+", q.lower())]
        joined = "".join(tokens)
        for keys, kind, label in INTENTS:
            if any(t.startswith(k) for t in tokens for k in keys) or any(len(k) > 2 and k in joined for k in keys):
                text, data = system(map_name, kind)
                route = ("system", label, "05 게임 시스템")
                break
        if not route:
            words = [t for t in tokens if t and t not in _STOP and len(t) > 1]
            out = resolve(map_name)
            md = load(out)
            for w in words:   # 유닛 이름
                if len(w) >= 3 and any(w in _norm(u["unit"] + u["custom_name"]) for u in md["unit_settings"]):
                    text, data = unit(map_name, w)
                    route = ("unit", f"유닛 '{w}'", "02 유닛과 능력치")
                    break
        if not route:
            merged = {}
            for w in words or [q]:
                try:
                    _, d = search(map_name, w, limit=50)
                except QueryError:
                    continue
                for h in d["hits"]:
                    key = (h["kind"], h["ref"], h["text"])
                    merged.setdefault(key, [h, 0])[1] += 1
            hits = [h for h, _ in sorted(merged.values(), key=lambda x: -x[1])][:15]
            if not hits:
                text = (f"'{q}'에 맞는 내용을 찾지 못했습니다.\n\n"
                        "이렇게 물어보세요: `이기는 조건은?`, `회복은 어디서?`, `T41`, `L16`, `Marine 능력치`")
            else:
                text = "\n".join([f"## '{q}' 관련 내용 {len(hits)}건", ""] +
                                 [f"- [{h['kind']}] **{h['ref']}** {h['title']}: {h['text']}" for h in hits])
            data = {"hits": hits}
            route = ("search", "낱말 찾기", "01~08 문서")
    kind, label, src = route
    refs = refs_in(text)
    brief = _brief(map_name, label, refs) if kind == "system" else None
    return text, {"route": kind, "label": label, "source": src, "refs": refs, "data": data, "brief": brief}


_NOISE_ACTS = {3, 4, 7, 8, 9, 10, 12, 17, 18, 19, 20, 21, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 40, 47}


def _cut(s: str, n: int) -> str:
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def _brief(map_name, label, refs):
    """시스템 답을 트리거마다 한 줄로 줄인 글 (화면 질문창용)."""
    m = load(resolve(map_name))
    tby = {t["index"]: t for t in m["triggers"]}
    ids = [int(r[1:]) for r in refs if r[0] == "T" and int(r[1:]) in tby]
    if not ids:
        return None
    lines = [f"## {label} · 트리거 {len(ids)}개", ""]
    for i in ids[:12]:
        t = tby[i]
        cond = " 그리고 ".join(c["ko"] for c in t["conditions"]) or "항상"
        acts = [a["ko"] for a in t["actions"] if a["raw"]["type"] not in _NOISE_ACTS] or \
            [a["ko"] for a in t["actions"] if a["raw"]["type"] != 47]
        lines.append(f"- **T{i} {t['title']}**{' (반복)' if t['repeat'] else ''}: {_cut(cond, 90)} → {_cut(' / '.join(acts[:2]), 110)}")
    if len(ids) > 12:
        lines.append(f"- … 그 밖에 {len(ids) - 12}개")
    return "\n".join(lines)
