"""분석 모델 → 기획서 마크다운 + JSON.

출력 폴더 구조
  README.md                 한눈에 보기 + 문서 목록
  기획서/01~08 *.md         분석 기획서 (사실 기반, 자동 생성)
  기획서/09 한눈에 보기.html 발표 자료 (슬라이드)
  기획서/배치도.svg, 지형.png
  makerhub/*.md             MakerHub 프로젝트 bible/ 에 바로 넣을 수 있는 초안
  data/*.json               엔진으로 옮길 때 쓰는 원본 데이터
"""
from __future__ import annotations

import datetime
import json
import os
import re
from collections import Counter, defaultdict

from . import data as D
from .deck import build_deck
from .render import layout_png, layout_svg, terrain_png

TODAY = datetime.date.today().isoformat()


def esc(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def table(head, rows) -> str:
    out = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
    for r in rows:
        out.append("| " + " | ".join(esc(c) for c in r) + " |")
    return "\n".join(out)


def front(tags, src) -> str:
    return f"---\ntags: [{', '.join(tags)}]\nsource: \"{src}\"\ngenerated: {TODAY}\n---\n"


def sec(frames: int) -> str:
    return f"{frames} ({frames / 24:.1f}초)"


def tref(idxs) -> str:
    idxs = sorted(set(idxs))
    return ", ".join(f"T{i}" for i in idxs[:12]) + (f" 외 {len(idxs) - 12}" if len(idxs) > 12 else "")


def elev(flags: int) -> str:
    """로케이션 감지 높이. 비트가 켜지면 그 높이를 '감지 안 함'."""
    if not flags:
        return "전부"
    names = ["낮은 지상", "중간 지상", "높은 지상", "낮은 공중", "중간 공중", "높은 공중"]
    on = [n for i, n in enumerate(names) if not flags & (1 << i)]
    ground = [n for n in on if "지상" in n]
    air = [n for n in on if "공중" in n]
    parts = []
    if len(ground) == 3:
        parts.append("지상 전부")
    elif ground:
        parts.append("·".join(ground))
    if len(air) == 3:
        parts.append("공중 전부")
    elif air:
        parts.append("·".join(air))
    return " + ".join(parts) + "만" if parts else "없음"


def slug(name: str) -> str:
    s = re.sub(r"[^\w\- ]+", "", name).strip().replace(" ", "_")
    return s or "map"


class Report:
    def __init__(self, m: dict):
        self.m = m
        self.src = m["info"]["file"]
        self.tby = {t["index"]: t for t in m["triggers"]}

    def ttitle(self, i):
        t = self.tby.get(i)
        return f"T{i} {t['title']}".strip() if t else f"T{i}"

    # ================================================================ 01 개요
    def overview(self):
        m, i = self.m, self.m["info"]
        s = m["systems"]
        n_trig = sum(1 for t in m["triggers"] if not t["empty"])
        lines = [front(["기획", "분석", "개요"], self.src), f"# {i['name'] or i['file']} — 개요\n",
                 "> 이 문서는 SC1MapToEngine이 맵 파일을 읽어 자동으로 만든 분석 기획서입니다. "
                 "숫자와 목록은 맵 데이터 그대로이고, '추정'이라고 적힌 곳만 해석입니다.\n",
                 "## 맵 정보\n",
                 table(["항목", "값"], [
                     ["맵 이름", i["name"]], ["파일", f"{i['file']} ({i['file_size']:,} 바이트)"],
                     ["버전", i["version_label"]], ["크기", f"{i['width']} × {i['height']} 타일 "
                                                         f"({i['width'] * 32} × {i['height'] * 32} 픽셀)"],
                     ["지형 종류", i["tileset"]], ["트리거", f"{n_trig}개 (빈 칸 포함 {len(m['triggers'])}개)"],
                     ["배치 유닛", f"{len(m['placed_units'])}개"], ["사용 로케이션", f"{len(m['locations'])}개 "
                                                                     f"(정의된 것 {len(m['all_locations'])}개)"],
                     ["장식물(두대드)", f"{m['doodad_count']}개"],
                     ["맵 안 파일", ", ".join(i["archive_files"]) or "(목록 없음)"],
                 ]), "\n## 맵 설명 (원문)\n", "```text\n" + (i["description"] or "(없음)") + "\n```\n"]
        if m["warnings"]:
            lines += ["## 분석할 때 알아 둘 점\n"] + [f"- {w}" for w in m["warnings"]] + [""]

        lines += ["## 플레이어 구성\n"]
        rows = []
        for p in m["players"][:8]:
            if p["owner_id"] in (0, 8):
                continue
            f = m["forces"][p["force"] - 1] if p["force"] else None
            rows.append([f"Player {p['slot']}", p["owner"], p["race"], f["name"] if f else "-"])
        lines += [table(["슬롯", "조종", "종족", "진영"], rows), ""]
        lines += ["## 진영 설정\n", table(["진영", "이름", "구성", "동맹", "동맹 승리", "시야 공유", "무작위 시작"], [
            [f["index"], f["name"], ", ".join(f"P{x}" for x in f["members"]) or "-",
             "예" if f["allies"] else "", "예" if f["allied_victory"] else "",
             "예" if f["shared_vision"] else "", "예" if f["random_start"] else ""]
            for f in m["forces"] if f["members"]]), ""]

        lines += ["## 장르 추정 근거\n", "자동으로 찾은 신호입니다. 최종 장르 판단은 사람이 합니다.\n",
                  table(["신호", "근거"], m["genre_signals"]), ""]

        lines += ["## 한눈에 보는 구조\n"]
        cat_count = Counter(c for t in m["triggers"] for c in t["categories"])
        from .analyze import CATS
        lines += [table(["트리거 종류", "개수"], [[CATS.get(k, k), v] for k, v in cat_count.most_common()]), ""]
        lines += [f"- 승리 트리거: {', '.join(self.ttitle(x) for x in s['victory']) or '없음'}",
                  f"- 패배 트리거: {', '.join(self.ttitle(x) for x in s['defeat']) or '없음'}",
                  f"- 적 생성: {sum(1 for x in s['spawns'] if x['side'] == '컴퓨터')}건 / "
                  f"플레이어 유닛 지급: {sum(1 for x in s['spawns'] if x['side'] == '사람')}건",
                  f"- 스위치 {len(s['switches'])}개, 데스 변수 {len(s['deaths'])}개, EUD {s['eud_count']}개", ""]
        if m["briefing"]:
            lines += ["## 브리핑\n"] + [f"> {b}\n" for b in m["briefing"]]
        return "\n".join(lines)

    # ================================================================ 02 유닛
    def units(self):
        m = self.m
        lines = [front(["기획", "유닛", "밸런스"], self.src), "# 유닛과 능력치\n",
                 "맵에서 **사용자 설정**으로 바꾼 유닛만 적습니다. 나머지는 원작 기본값을 씁니다.\n",
                 "- 체력·보호막·방어력·비용은 맵에 적힌 값입니다.",
                 "- 생산 시간은 게임 프레임 수와, 최고 속도(초당 약 24프레임) 기준 초입니다.",
                 "- '원작 기본'은 비교용 참고값입니다 (주요 유닛만).",
                 "- 공격력은 그 유닛 무기의 기본 피해 + 업그레이드 1단계당 증가량입니다.\n"]
        refs = m["unit_refs"]
        placed = Counter(u["unit_id"] for u in m["placed_units"])
        spawned = Counter()
        for s in m["systems"]["spawns"]:
            spawned[s["unit_id"]] += s["count"]

        def used(u):
            return placed[u["unit_id"]] or spawned[u["unit_id"]] or D.UNITS[u["unit_id"]] in " ".join(refs)

        cfg = sorted(m["unit_settings"], key=lambda u: (not used(u), u["unit_id"]))
        rows = []
        for u in cfg:
            if not used(u):
                continue
            gw, aw = u["ground_weapon"], u["air_weapon"]
            atk = []
            if gw:
                atk.append(f"지상 {gw['damage']}+{gw['upgrade_bonus']}")
            if aw and aw is not gw:
                atk.append(f"공중 {aw['damage']}+{aw['upgrade_bonus']}")
            elif aw:
                atk[-1] = atk[-1].replace("지상", "지상·공중")
            d = u["default"]
            dtxt = f"{d[0]}/{d[1]}/{d[2]}, {d[3]}/{d[4]}" if d else ""
            rows.append([u["custom_name"].strip() or "-", D.UNITS[u["unit_id"]], u["hp"], u["shield"], u["armor"],
                         " / ".join(atk) or "-", f"{u['minerals']}/{u['gas']}", sec(u["build_time_frames"]),
                         placed[u["unit_id"]] or "", spawned[u["unit_id"]] or "", dtxt])
        lines += ["## 맵에서 쓰는 유닛\n",
                  table(["맵 이름", "원작 유닛", "체력", "보호막", "방어", "공격", "비용(미네랄/가스)", "생산 시간",
                         "배치 수", "생성 수", "원작 기본(체력/보호막/방어, 비용)"], rows), ""]
        rest = [u for u in cfg if not used(u)]
        if rest:
            lines += ["## 설정은 바꿨지만 배치·생성되지 않는 유닛\n",
                      "생산 건물에서 뽑을 수 있게 열어 둔 유닛이거나, 쓰지 않는 설정입니다.\n",
                      table(["맵 이름", "원작 유닛", "체력", "보호막", "방어", "비용", "생산 시간"],
                            [[u["custom_name"].strip() or "-", D.UNITS[u["unit_id"]], u["hp"], u["shield"], u["armor"],
                              f"{u['minerals']}/{u['gas']}", sec(u["build_time_frames"])] for u in rest]), ""]
        lines += ["## 무기 설정 (맵 유닛이 쓰는 것)\n",
                  table(["무기", "기본 피해", "업그레이드당"], [[w["weapon"], w["damage"], w["upgrade_bonus"]]
                                                          for w in m["weapons_used"]]), ""]
        av = m["unit_availability"]
        if av:
            lines += ["## 생산 가능 여부\n"]
            if av.get("globally_disabled"):
                lines += [f"**모든 플레이어 생산 금지 ({len(av['globally_disabled'])}종):** "
                          + ", ".join(av["globally_disabled"]), ""]
            for p, v in av.get("per_player", {}).items():
                if v["enabled_override"]:
                    lines.append(f"- Player {p}만 생산 허용: {', '.join(v['enabled_override'])}")
                if v["disabled"]:
                    lines.append(f"- Player {p} 생산 금지: {', '.join(v['disabled'])}")
            lines.append("")
        if m["cuwp"]:
            lines += ["## 유닛 생성 속성 슬롯 (CUWP)\n",
                      table(["슬롯", "체력%", "보호막%", "기력%", "자원", "격납"],
                            [[c["slot"], c["hp"], c["shield"], c["energy"], c["resources"], c["hangar"]]
                             for c in m["cuwp"]]), ""]
        return "\n".join(lines)

    # ================================================================ 03 업그레이드
    def upgrades(self):
        m = self.m
        lines = [front(["기획", "업그레이드", "밸런스"], self.src), "# 업그레이드와 기술\n"]
        lv = m["upgrade_levels"]
        rows = []
        for g in lv.get("global", []):
            if g["max"]:
                rows.append(["전체 기본", g["upgrade"], g["start"], g["max"]])
        for p, lst in lv.get("per_player", {}).items():
            for g in lst:
                rows.append([f"Player {p}", g["upgrade"], g["start"], g["max"]])
        if rows:
            lines += ["## 업그레이드 단계 제한\n", table(["대상", "업그레이드", "시작 단계", "최대 단계"], rows), ""]
        if m["upgrades"]:
            lines += ["## 업그레이드 비용 (사용자 설정)\n",
                      "n단계 비용 = 기본 + 증가량 × (n − 1)\n",
                      table(["업그레이드", "미네랄 기본", "미네랄 증가", "가스 기본", "가스 증가", "시간 기본", "시간 증가"],
                            [[u["upgrade"], u["mineral_base"], u["mineral_factor"], u["gas_base"], u["gas_factor"],
                              u["time_base"], u["time_factor"]] for u in m["upgrades"]]), ""]
        if m["techs"]:
            lines += ["## 기술 비용 (사용자 설정)\n",
                      table(["기술", "미네랄", "가스", "시간", "기력 소모"],
                            [[t["tech"], t["minerals"], t["gas"], t["time"], t["energy"]] for t in m["techs"]]), ""]
        ta = m["tech_availability"]
        if ta:
            if ta.get("global_researched"):
                lines.append(f"- 처음부터 연구됨: {', '.join(ta['global_researched'])}")
            if ta.get("global_unavailable"):
                lines.append(f"- 연구 불가: {', '.join(ta['global_unavailable'])}")
            for p, rows in ta.get("per_player", {}).items():
                on = [r["tech"] for r in rows if r["researched"]]
                off = [r["tech"] for r in rows if not r["available"]]
                if on:
                    lines.append(f"- Player {p} 처음부터 연구됨: {', '.join(on)}")
                if off:
                    lines.append(f"- Player {p} 연구 불가: {', '.join(off)}")
        return "\n".join(lines) + "\n"

    # ================================================================ 04 맵
    def mapdoc(self):
        m = self.m
        i = m["info"]
        lines = [front(["기획", "맵", "레벨디자인"], self.src), "# 맵과 로케이션\n",
                 "![배치도](배치도.svg)\n",
                 "SVG가 안 보이면 [배치도.png](배치도.png)를 엽니다 (같은 그림, 로케이션 번호 글자만 없음).\n",
                 "배경은 타일 종류로 칠한 그림입니다: 색 = 바닥 종류, 회색 = 지형 경계·언덕·절벽, 어두운 회색 = 장식물. "
                 "실제 지형 그림은 게임 설치 파일이 있어야 그릴 수 있습니다. 네모는 트리거에서 쓰는 로케이션, 점은 배치 유닛입니다.\n",
                 "## 좌표 규칙\n",
                 f"- 맵 크기: {i['width']} × {i['height']} 타일, 1타일 = 32픽셀. 원점은 왼쪽 위, 아래로 갈수록 y가 커집니다.",
                 "- 엔진으로 옮길 때: `월드 x = 픽셀 x / 32 × 타일 크기`, `월드 y(앞뒤) = 픽셀 y / 32 × 타일 크기` "
                 "(엔진에 따라 y축 방향을 뒤집습니다. 08 문서 참고).\n",
                 "## 로케이션 역할표\n",
                 "트리거에서 어떻게 쓰이는지로 역할을 추정했습니다.\n"]
        rows = []
        for l in m["locations"]:
            roles = "; ".join(f"{k}({tref(v)})" for k, v in l["roles"].items())
            inside = ", ".join(f"P{u['owner']} {u['unit']}×{u['count']}" for u in l["units_inside"][:4])
            if len(l["units_inside"]) > 4:
                inside += " …"
            rows.append([f"L{l['index']}", l["name"], f"({l['left'] // 32},{l['top'] // 32})",
                         f"{l['width'] // 32}×{l['height'] // 32}", elev(l["elevation_flags"]), roles,
                         ", ".join(l["trigger_titles"][:4]), inside])
        lines += [table(["번호", "이름", "왼쪽 위(타일)", "크기(타일)", "감지 대상", "추정 역할 (사용 트리거)",
                         "관련 트리거 이름", "안에 있는 배치 유닛"], rows), "",
                  "'감지 대상'이 '전부'가 아니면 그 높이의 유닛만 셉니다. 예: '공중 전부만'인 구역은 "
                  "띄운 건물·비행 유닛만 감지합니다. 이식할 때 구역 필터로 옮깁니다.\n"]
        lines += ["## 배치 유닛 (플레이어별)\n"]
        for o, lst in m["placed_summary"].items():
            who = f"Player {o}"
            p = m["players"][o - 1] if o <= 12 else None
            if p:
                who += f" ({p['owner']}, {p['race']})"
            total = sum(x["count"] for x in lst)
            lines += [f"### {who} — {total}개\n",
                      table(["유닛", "수"], [[x["unit"], x["count"]] for x in lst]), ""]
        return "\n".join(lines)

    # ================================================================ 05 시스템
    def systems(self):
        m, s = self.m, self.m["systems"]
        lines = [front(["기획", "시스템", "규칙"], self.src), "# 게임 시스템 분석\n",
                 "트리거를 기능별로 묶어 '이 맵이 어떤 규칙으로 돌아가는지' 정리합니다.\n"]

        def tlist(idxs):
            out = []
            for i in idxs:
                t = self.tby[i]
                out.append(f"- **{self.ttitle(i)}** ({t['owner_text']})")
                out.append(f"  - 조건: {' 그리고 '.join(c['ko'] for c in t['conditions']) or '없음'}")
                out.append(f"  - 결과: {' → '.join(a['ko'] for a in t['actions'] if a['raw']['type'] != 47)}")
            return out

        lines += ["## 1. 승리·패배 조건\n", "### 승리\n"] + (tlist(s["victory"]) or ["- 없음"]) + \
                 ["", "### 패배\n"] + (tlist(s["defeat"]) or ["- 없음"]) + [""]

        if s["objectives"]:
            lines += ["## 2. 목표물 (컴퓨터 유닛 수를 확인하는 조건)\n",
                      "보스·목표 건물처럼 '몇 개 남았나'를 보는 유닛입니다.\n",
                      table(["유닛", "확인하는 트리거"], [[u, "; ".join(f"T{i}: {k}" for i, k in v[:6])
                                                       + (" …" if len(v) > 6 else "")]
                                                      for u, v in s["objectives"].items()]), ""]

        hs = [x for x in s["spawns"] if x["side"] == "사람"]
        es = [x for x in s["spawns"] if x["side"] == "컴퓨터"]
        lines += ["## 3. 플레이어 유닛 지급\n",
                  table(["트리거", "받는 쪽", "유닛", "수", "위치", "반복", "언제"],
                        [[self.ttitle(x["trigger"]), x["player"], x["unit"], x["count"], x["loc_name"],
                          "예" if x["repeat"] else "", x["when"]] for x in hs]) if hs else "- 없음", ""]

        lines += ["## 4. 적 생성 (웨이브·매복)\n"]
        if es:
            by_t = defaultdict(list)
            for x in es:
                by_t[x["trigger"]].append(x)
            rows = []
            for ti, lst in by_t.items():
                comp = Counter()
                for x in lst:
                    comp[x["unit"]] += x["count"]
                rows.append([self.ttitle(ti), lst[0]["when"],
                             ", ".join(sorted({x["loc_name"] for x in lst})),
                             "; ".join(f"{u} ×{c}" for u, c in comp.most_common()),
                             sum(comp.values()), "예" if lst[0]["repeat"] else ""])
            lines += [table(["트리거", "발동 조건", "생성 위치", "구성", "합계", "반복"], rows), ""]
            total = Counter()
            for x in es:
                total[x["unit"]] += x["count"]
            lines += ["### 적 유닛 총량 (반복 트리거는 1회분)\n",
                      table(["유닛", "합계"], total.most_common()), ""]
        else:
            lines += ["- 없음", ""]

        if s["orders"]:
            lines += ["### AI 명령\n"] + [f"- T{o['trigger']}: {o['text']}" for o in s["orders"]] + [""]

        lines += ["## 5. 경제·보상\n"]
        if s["rewards"]:
            lines += [table(["트리거", "조건", "효과", "반복"],
                            [[self.ttitle(r["trigger"]), r["when"], r["text"], "예" if r["repeat"] else ""]
                             for r in s["rewards"]]), ""]
        else:
            lines += ["- 없음", ""]
        if s["scores"]:
            lines += ["### 점수를 변수·화폐로 쓰는 곳\n",
                      table(["점수 종류", "화면 이름(순위표)", "바꾸는 트리거", "확인하는 트리거"],
                            [[k, s["board_names"].get(k, ""), tref([i for i, _ in v["write"]]),
                              tref([i for i, _ in v["read"]])]
                             for k, v in s["scores"].items()]), ""]
            for k, label in s["board_names"].items():
                if k in s["scores"]:
                    lines.append(f"- 이 맵은 **{k}** 점수를 화면에서 **\"{label}\"**이라는 화폐로 보여 줍니다. "
                                 "새 게임에서는 처치 점수와 분리된 재화 변수로 만드는 것을 권합니다.")
            lines.append("")

        lines += ["## 6. 회복\n"]
        lines += [table(["트리거", "조건", "효과", "반복"],
                        [[self.ttitle(h["trigger"]), h["when"], h["text"], "예" if h["repeat"] else ""]
                         for h in s["heals"]]) if s["heals"] else "- 없음", ""]

        lines += ["## 7. 순간이동\n"]
        lines += [table(["트리거", "대상", "출발 → 도착", "조건"],
                        [[self.ttitle(t["trigger"]), t["side"], f"L{t['from']} → L{t['to']}", t["when"]]
                         for t in s["teleports"]]) if s["teleports"] else "- 없음", ""]

        lines += ["## 8. 변수 (스위치·데스 값)\n"]
        if s["switches"]:
            lines += ["### 스위치\n", table(["스위치", "켜고 끄는 트리거", "확인하는 트리거"],
                                          [[k, "; ".join(f"T{i} {op}" for i, op in v["set"]),
                                            "; ".join(f"T{i} {st}" for i, st in v["read"])]
                                           for k, v in s["switches"].items()]), ""]
        if s["deaths"]:
            lines += ["### 데스 값 (정수 변수로 쓰는 경우)\n", table(["플레이어 / 유닛 칸", "쓰기", "읽기"],
                                                           [[k, "; ".join(f"T{i} {op}" for i, op in v["write"]),
                                                             "; ".join(f"T{i} {op}" for i, op in v["read"])]
                                                            for k, v in s["deaths"].items()]), ""]
        if not s["switches"] and not s["deaths"]:
            lines += ["- 없음", ""]

        # 흐름도
        lines += ["## 9. 이벤트 흐름도\n",
                  "스위치·목표물로 이어지는 트리거 관계입니다. 화살표 = '앞 트리거가 바꾼 상태를 뒤 트리거가 확인'.\n",
                  "```mermaid", "flowchart LR"]
        def node(i):
            t = self.tby[i]
            return f'T{i}["T{i} {esc(t["title"] or "트리거").replace(chr(34), "")}"]'
        seen = set()
        for k, v in s["switches"].items():
            sid = "S_" + re.sub(r"\W", "_", k)
            lines.append(f'  {sid}(("{k}"))')
            for i, op in v["set"]:
                lines.append(f"  {node(i)} -->|{op}| {sid}")
            for i, st in v["read"]:
                lines.append(f"  {sid} -->|{st}?| {node(i)}")
        for n, (u, v) in enumerate(s["objectives"].items()):
            oid = f"O{n}"
            lines.append(f'  {oid}[/"목표: {esc(u).replace(chr(34), "")}"/]')
            for i, _ in v:
                if (oid, i) in seen:
                    continue
                seen.add((oid, i))
                lines.append(f"  {oid} --> {node(i)}")
        lines += ["```", ""]
        return "\n".join(lines)

    # ================================================================ 06 트리거
    def triggers(self):
        m = self.m
        from .analyze import CATS
        lines = [front(["기획", "트리거", "원본"], self.src), "# 트리거 전체\n",
                 "맵의 모든 트리거를 순서대로 적습니다. 각 트리거마다 한국어 설명과, 맵 에디터 문법에 가까운 원문을 같이 둡니다.\n",
                 "## 목록\n",
                 table(["번호", "이름(주석)", "실행 주체", "종류", "반복"],
                       [[f"T{t['index']}", t["title"] or "-", t["owner_text"],
                         ", ".join(CATS.get(c, c) for c in t["categories"]), "예" if t.get("repeat") else ""]
                        for t in m["triggers"] if not t["empty"]]), ""]
        empty = [t["index"] for t in m["triggers"] if t["empty"]]
        if empty:
            lines += [f"빈 트리거 칸 {len(empty)}개: {tref(empty)} (보호용이거나 지운 자리)\n"]
        for t in m["triggers"]:
            if t["empty"]:
                continue
            lines += [f"## T{t['index']} {t['title']}\n",
                      f"- 실행 주체: {t['owner_text']} ({t.get('owner_side', '')})",
                      f"- 종류: {', '.join(CATS.get(c, c) for c in t['categories']) or '-'}",
                      f"- 반복: {'예 (Preserve Trigger)' if t['repeat'] else '아니오 (한 번만)'}\n",
                      "**조건**\n"]
            lines += [f"{n}. {c['ko']}" for n, c in enumerate(t["conditions"], 1)] or ["- (없음: 바로 실행)"]
            lines += ["", "**행동**\n"]
            lines += [f"{n}. {a['ko']}" for n, a in enumerate(t["actions"], 1)]
            lines += ["", "<details><summary>원문</summary>\n", "```text", "Conditions:"]
            lines += [f"    {c['code']};" for c in t["conditions"]]
            lines += ["Actions:"] + [f"    {a['code']};" for a in t["actions"]]
            lines += ["```", "</details>", ""]
        return "\n".join(lines)

    # ================================================================ 07 문구
    def texts(self):
        s = self.m["systems"]
        lines = [front(["기획", "문구", "연출", "스토리"], self.src), "# 문구와 연출\n",
                 "화면에 나오는 글을 트리거 순서대로 모았습니다. 스토리·말투·안내 흐름을 볼 때 씁니다.\n"]
        if self.m["briefing"]:
            lines += ["## 브리핑\n"] + [f"> {b}\n" for b in self.m["briefing"]]
        lines += ["## 게임 중 문구\n",
                  table(["트리거", "종류", "문구"], [[self.ttitle(x["trigger"]), x["kind"], x["text"]]
                                                for x in s["texts"]]), ""]
        snd = sorted({a["raw"]["wav"] and a["ko"] for t in self.m["triggers"] for a in t["actions"]
                      if a["raw"]["type"] == 8} - {0, ""})
        if snd:
            lines += ["## 효과음\n"] + [f"- {x}" for x in snd] + [""]
        return "\n".join(lines)

    # ================================================================ 08 이식
    def porting_needs(self):
        m, s = self.m, self.m["systems"]
        cats = Counter(c for t in m["triggers"] for c in t["categories"])
        need = []
        if m["locations"]:
            need.append(("영역(볼륨) 시스템", f"로케이션 {len(m['locations'])}개 → 트리거 볼륨/구역"))
        if cats["enemy_spawn"]:
            need.append(("적 생성기", f"웨이브·매복 {len({x['trigger'] for x in s['spawns'] if x['side'] == '컴퓨터'})}개"))
        if cats["player_spawn"]:
            need.append(("플레이어 유닛 지급/부활", "지정 위치에 1명씩 생성"))
        if cats["economy"] or s["scores"]:
            need.append(("화폐·점수", "처치 점수를 화폐처럼 사용 → 별도 재화 변수로 분리 권장"))
        if cats["heal"]:
            need.append(("회복 구역", "구역 안 아군 체력 100%"))
        if cats["teleport"]:
            need.append(("순간이동 문", "입구 볼륨 → 출구 지점"))
        if cats["ai"]:
            need.append(("적 AI", "구역 간 공격 이동 명령, AI 스크립트"))
        if s["switches"] or s["deaths"]:
            need.append(("게임 상태 변수", f"스위치 {len(s['switches'])}개, 정수 {len(s['deaths'])}개"))
        if cats["presentation"]:
            need.append(("메시지·카메라·미니맵 핑", "화면 글, 카메라 이동, 핑"))
        if cats["rule"]:
            need.append(("규칙 강제", "특정 구역 건물 금지 등"))
        return need

    def porting(self):
        need = self.porting_needs()

        lines = [front(["기획", "이식", "엔진"], self.src), "# 다른 엔진으로 옮기기\n",
                 "## 이 맵을 옮길 때 필요한 시스템\n", table(["시스템", "이 맵에서"], need), "",
                 "## 개념 대응표\n",
                 table(["스타1", "일반 개념", "Unreal", "Unity", "Godot", "Roblox Studio"], [
                     ["로케이션", "직사각형 구역", "Trigger Box / Volume", "BoxCollider (isTrigger)", "Area2D/Area3D",
                      "Part (CanCollide 끔) + GetPartsInPart / Zone"],
                     ["트리거 (조건→행동)", "규칙 / 이벤트", "Blueprint 이벤트, GameMode 타이머로 매 틱 검사",
                      "MonoBehaviour + 코루틴", "Node + _process / Timer", "Script + Heartbeat"],
                     ["Preserve Trigger", "반복 규칙", "조건 검사를 계속 돌림", "같음", "같음", "같음"],
                     ["Wait", "지연", "Delay 노드 / Timer", "WaitForSeconds", "await create_timer", "task.wait"],
                     ["Switch", "불리언 변수", "GameState 변수", "ScriptableObject/정적 변수", "Autoload 변수",
                      "ReplicatedStorage 값"],
                     ["Deaths 값", "정수 변수 (플레이어별)", "PlayerState 변수", "Dictionary<int,int>", "Dictionary",
                      "IntValue / Attribute"],
                     ["Score / Kills", "점수·화폐", "PlayerState 변수", "같음", "같음", "leaderstats"],
                     ["Create Unit", "스폰", "SpawnActor", "Instantiate", "instantiate()", "Clone + Parent"],
                     ["Move Unit", "순간이동", "SetActorLocation", "transform.position", "global_position",
                      "PivotTo"],
                     ["Order (Attack)", "AI 공격 이동", "AI MoveTo + 공격 BT", "NavMeshAgent", "NavigationAgent",
                      "Humanoid:MoveTo + PathfindingService"],
                     ["Modify Hit Points", "체력 설정", "Health 컴포넌트", "같음", "같음", "Humanoid.Health"],
                     ["Display Text", "화면 메시지", "UMG 위젯", "UI Text", "Label", "TextLabel / 채팅"],
                     ["Leader Board", "순위표", "UMG", "UI", "UI", "leaderstats"],
                     ["Current Player", "트리거 주인 각자", "플레이어마다 따로 검사", "같음", "같음", "Players 반복"],
                 ]), "",
                 "## 좌표 바꾸기\n",
                 "- 스타1: 원점 왼쪽 위, x 오른쪽, y 아래. 1타일 = 32픽셀.",
                 "- Unreal (Z 위): `X = py/32 × 타일크기`, `Y = px/32 × 타일크기` (또는 X/Y를 그대로 쓰고 Y를 뒤집음).",
                 "- Unity (Y 위, Z 앞): `x = px/32 × 타일크기`, `z = −py/32 × 타일크기`.",
                 "- Godot 2D: 그대로 `(px, py) × (타일크기/32)`. Godot 3D는 Unity와 같은 식.",
                 "- Roblox (Y 위): `X = px/32 × 스터드`, `Z = py/32 × 스터드`.\n",
                 "## 데이터 파일 (data/)\n",
                 table(["파일", "내용"], [
                     ["model.json", "분석 전체 (이 문서들의 원본)"],
                     ["units.json", "맵 유닛 능력치 (사용자 설정만)"],
                     ["spawns.json", "유닛 생성 목록 (트리거, 위치, 수, 조건)"],
                     ["locations.json", "로케이션 좌표(픽셀·타일)와 추정 역할"],
                     ["triggers.json", "트리거 원본 값 + 한국어 설명"],
                     ["placed_units.json", "배치 유닛 좌표"],
                 ]), "",
                 "## 저작권 주의\n",
                 "- 게임 규칙·흐름·숫자 구조는 참고해도 되지만, 스타크래프트의 유닛 이름·그림·소리·대사, "
                 "그리고 이 맵만의 고유한 이름·문구는 그대로 쓰지 않습니다.",
                 "- 새 게임에서는 유닛·세계관·문구를 새로 만들고, 이 분석은 '구조 참고 자료'로만 씁니다.\n"]
        return "\n".join(lines)

    # ================================================================ MakerHub 초안
    def makerhub(self):
        m, s = self.m, self.m["systems"]
        i = m["info"]
        out = {}
        sig = ", ".join(x[0] for x in m["genre_signals"])
        out["한 줄 소개.md"] = "\n".join([
            "---", "tags: [기획]", f"refs: [\"SC1 유즈맵: {i['name']}\"]", "---", "# 한 줄 소개\n",
            f"(참고 맵: {i['name']}. 자동 추정 신호: {sig})\n",
            "## 핵심 재미\n",
            "- (아래 '참고 맵의 반복 동작'을 보고 새 게임의 한 문장으로 바꿔 적습니다)\n",
            "### 참고 맵의 반복 동작 (자동)\n",
        ] + [f"- {a}: {b}" for a, b in m["genre_signals"]] + [
            "", "## 목표 플랫폼\n", "- (PC / 모바일 / 웹 …)\n", "## 만들 것 / 안 만들 것\n",
            table(["만들 것", "안 만들 것"], [["참고 맵의 규칙 구조", "원작 유닛 이름·그림·소리"],
                                         ["", "참고 맵의 고유 문구·이름"]]), ""])

        rows = []
        placed = Counter(u["unit_id"] for u in m["placed_units"])
        spawned = Counter()
        for x in s["spawns"]:
            spawned[x["unit_id"]] += x["count"]
        # 진영 = 그 유닛을 가진 플레이어들의 진영 이름 (배치 + 생성)
        def fname(slot):
            p = m["players"][slot - 1] if 1 <= slot <= 8 else None
            if not p or not p["force"]:
                return "중립"
            return m["forces"][p["force"] - 1]["name"].strip() or f"진영 {p['force']}"
        owners_of = defaultdict(set)
        for u in m["placed_units"]:
            owners_of[u["unit_id"]].add(u["owner"])
        for x in s["spawns"]:
            if x["side"] == "사람":
                owners_of[x["unit_id"]] |= set(m["humans"])
            else:
                owners_of[x["unit_id"]] |= set(m["computers"]) if not x["player"].startswith("Player")                     else {int(x["player"].split()[1])}
        side_of = {k: ", ".join(sorted({fname(o) for o in v})) for k, v in owners_of.items()}
        for u in m["unit_settings"]:
            if not (placed[u["unit_id"]] or spawned[u["unit_id"]]):
                continue
            gw = u["ground_weapon"] or u["air_weapon"]
            rows.append([u["custom_name"].strip() or D.UNITS[u["unit_id"]], side_of.get(u["unit_id"], ""),
                         f"{u['minerals']}/{u['gas']}", u["hp"] + u["shield"],
                         f"{gw['damage']}+{gw['upgrade_bonus']}" if gw else "-", "", ""])
        out["유닛 표.md"] = "\n".join(["---", "tags: [기획, 유닛]", "---", "# 유닛 표\n",
                                     f"참고 맵 {i['name']}의 숫자입니다. 이름은 새 게임에 맞게 바꿉니다. "
                                     "체력은 체력+보호막 합입니다.\n",
                                     table(["이름", "진영", "비용", "체력", "공격", "강한 상대", "약한 상대"], rows), ""])

        eco = []
        for r in s["rewards"]:
            eco.append([r["when"], r["text"]])
        out["자원과 경제.md"] = "\n".join(["---", "tags: [기획, 경제]", "---", "# 자원과 경제\n",
                                       "참고 맵에서 자원·점수가 들어오고 나가는 곳입니다.\n",
                                       table(["얻는 곳 / 조건", "효과"], eco) if eco else "- 없음", ""])

        fac = []
        for f in m["forces"]:
            if not f["members"]:
                continue
            races = sorted({m["players"][p - 1]["race"] for p in f["members"]})
            ctrl = sorted({m["players"][p - 1]["owner"] for p in f["members"]})
            fac += [f"## {f['name'].strip() or '진영 ' + str(f['index'])}\n",
                    f"- 구성: {', '.join(f'P{p}' for p in f['members'])} ({', '.join(ctrl)})",
                    f"- 원작 종족: {', '.join(races)}", "- 성격: ", "- 대표 색: ", "- 유닛 실루엣 특징: ", ""]
        out["진영.md"] = "\n".join(["---", "tags: [기획, 진영, 아트]", "---", "# 진영\n"] + fac)

        rows = []
        for l in m["locations"]:
            if l["index"] == 64:
                continue
            rows.append([f"L{l['index']}", ", ".join(l["roles"]), ", ".join(l["trigger_titles"][:3])])
        out["맵 구성.md"] = "\n".join(["---", "tags: [기획, 맵]", "---", "# 맵 구성\n",
                                     f"- 크기와 동선: {i['width']}×{i['height']} 타일 ({i['tileset']})",
                                     "- 동선 그림: 분석 폴더의 `기획서/배치도.svg`를 bible/refs/에 복사\n",
                                     "## 주요 지점\n",
                                     table(["지점", "역할", "관련 트리거"], rows), ""])
        return out

    # ================================================================ 00 틀
    def summary_template(self):
        i = self.m["info"]
        sig = "\n".join(f"- {a}: {b}" for a, b in self.m["genre_signals"])
        return f"""---
tags: [기획, 분석, 요약]
source: "{self.src}"
status: 작성 전
---

# {i['name']} — 기획 요약

> 이 문서는 자동 생성되지 않습니다. 01~08 문서를 읽고 사람이나 AI가 해석을 적습니다.
> 다시 분석을 돌려도 이 파일은 덮어쓰지 않습니다.

## 자동으로 찾은 신호

{sig}

## 한 줄 요약

## 핵심 반복 동작

## 진행 흐름 (단계별)

## 플레이어 성장 구조

## 적 구성과 난이도 곡선

## 경제 구조

## 협동 요소

## 규칙 강제·반칙 방지

## 재미 포인트 / 약점

## 새 게임에 가져갈 것 / 바꿀 것 / 버릴 것

## MakerHub로 옮길 때
"""

    # ================================================================ 저장
    def write(self, out_dir: str):
        doc = os.path.join(out_dir, "기획서")
        mh = os.path.join(out_dir, "makerhub")
        dd = os.path.join(out_dir, "data")
        for d in (doc, mh, dd):
            os.makedirs(d, exist_ok=True)
        docs = [("01 개요.md", self.overview), ("02 유닛과 능력치.md", self.units),
                ("03 업그레이드와 기술.md", self.upgrades), ("04 맵과 로케이션.md", self.mapdoc),
                ("05 게임 시스템.md", self.systems), ("06 트리거 전체.md", self.triggers),
                ("07 문구와 연출.md", self.texts), ("08 엔진 이식 가이드.md", self.porting)]
        for name, fn in docs:
            with open(os.path.join(doc, name), "w", encoding="utf-8") as f:
                f.write(fn())
        # 00 기획 요약은 사람(또는 AI)이 쓰는 해석 문서 → 있으면 덮어쓰지 않음
        summary = os.path.join(doc, "00 기획 요약.md")
        if not os.path.exists(summary):
            with open(summary, "w", encoding="utf-8") as f:
                f.write(self.summary_template())
        i = self.m["info"]
        png = terrain_png(self.m["tiles"], i["width"], i["height"])
        with open(os.path.join(doc, "지형.png"), "wb") as f:
            f.write(png)
        layout = layout_png(self.m)
        with open(os.path.join(doc, "배치도.png"), "wb") as f:
            f.write(layout)
        with open(os.path.join(doc, "배치도.svg"), "w", encoding="utf-8") as f:
            f.write(layout_svg(self.m, png))
        # 09 발표 자료: 자동 분석 + (작성됐으면) 00 기획 요약
        with open(summary, encoding="utf-8") as f:
            summary_text = f.read()
        with open(os.path.join(doc, "09 한눈에 보기.html"), "w", encoding="utf-8") as f:
            f.write(build_deck(self.m, summary_text, layout, self.porting_needs()))
        for name, text in self.makerhub().items():
            with open(os.path.join(mh, name), "w", encoding="utf-8") as f:
                f.write(text)

        def dump(name, obj):
            with open(os.path.join(dd, name), "w", encoding="utf-8") as f:
                json.dump(obj, f, ensure_ascii=False, indent=1, default=str)

        model = {k: v for k, v in self.m.items() if not k.startswith("_") and k != "tiles"}
        dump("model.json", model)
        dump("units.json", self.m["unit_settings"])
        dump("spawns.json", self.m["systems"]["spawns"])
        dump("locations.json", self.m["locations"])
        dump("triggers.json", self.m["triggers"])
        dump("placed_units.json", self.m["placed_units"])

        readme = [f"# {i['name']} 분석\n",
                  f"원본: `{i['file']}` · 만든 날: {TODAY} · 도구: SC1MapToEngine\n",
                  "## 문서\n",
                  table(["문서", "내용"], [
                      ["[00 기획 요약](기획서/00%20기획%20요약.md)", "해석 문서: 핵심 재미, 진행 흐름, 가져갈 것 (사람·AI가 작성)"],
                      ["[01 개요](기획서/01%20개요.md)", "맵 정보, 플레이어·진영, 장르 신호, 구조 요약"],
                      ["[02 유닛과 능력치](기획서/02%20유닛과%20능력치.md)", "바뀐 유닛 능력치, 무기, 생산 가능 여부"],
                      ["[03 업그레이드와 기술](기획서/03%20업그레이드와%20기술.md)", "업그레이드 단계·비용, 기술"],
                      ["[04 맵과 로케이션](기획서/04%20맵과%20로케이션.md)", "배치도, 로케이션 역할표, 배치 유닛"],
                      ["[05 게임 시스템](기획서/05%20게임%20시스템.md)", "승패, 목표, 스폰, 경제, 회복, 순간이동, 변수, 흐름도"],
                      ["[06 트리거 전체](기획서/06%20트리거%20전체.md)", "모든 트리거 (한국어 + 원문)"],
                      ["[07 문구와 연출](기획서/07%20문구와%20연출.md)", "화면 글, 브리핑, 효과음"],
                      ["[08 엔진 이식 가이드](기획서/08%20엔진%20이식%20가이드.md)", "필요 시스템, 엔진별 대응, 좌표 변환"],
                      ["[09 한눈에 보기](기획서/09%20한눈에%20보기.html)", "발표 자료 (브라우저로 열기, ← → 넘기기, G 전체 보기, 인쇄 → PDF)"],
                  ]), "",
                  "## MakerHub에서 쓰기\n",
                  "`makerhub/` 의 파일은 MakerHub 프로젝트의 `bible/` 문서 틀(한 줄 소개, 유닛 표, 자원과 경제, 진영, "
                  "맵 구성)과 같은 모양입니다. 새 프로젝트의 `bible/`에 복사한 뒤 새 게임에 맞게 고쳐 씁니다.\n"]
        with open(os.path.join(out_dir, "README.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(readme))
