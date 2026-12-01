"""맵 하나를 읽어 엔진 중립 '분석 모델'(dict)로 만듦.

이 모델이 기획서(report.py)와 JSON 내보내기의 원본입니다.
"""
from __future__ import annotations

import os
from collections import Counter, defaultdict

from . import data as D
from .chk import Chk
from .mpq import MPQ
from .triggers import Ctx, act_text, cond_text, is_eud_act, is_eud_cond, trigger_owner_text

HUMAN = {2, 6}
COMPUTER = {1, 5}

CATS = {
    "victory": "승리 조건", "defeat": "패배 조건", "enemy_spawn": "적 생성",
    "player_spawn": "플레이어 유닛 지급", "economy": "보상·경제", "teleport": "순간이동",
    "heal": "회복", "ai": "AI 명령", "presentation": "연출·안내", "variable": "변수 조작",
    "setup": "초기 설정", "rule": "규칙 강제", "ownership": "소유권 이전", "invincible": "무적",
}


def _owner_slots(players_field, slots):
    """트리거 실행 주체(플레이어 칸 목록) → 슬롯 번호 집합."""
    out = set()
    for i in players_field:
        if i < 8:
            out.add(i + 1)
        elif i == 17:
            out |= {s["slot"] for s in slots[:8] if s["owner_id"] not in (0, 8)}
        elif 18 <= i <= 21:
            out |= {s["slot"] for s in slots[:8] if s["force"] == i - 17 and s["owner_id"] not in (0, 8)}
    return out


def _resolve(group, owners, slots, forces):
    """액션/조건의 대상 그룹 → 슬롯 집합 (Foes/Allies는 진영 기준 근사)."""
    if group < 8:
        return {group + 1}
    if group == 13:
        return set(owners)
    if group == 17:
        return {s["slot"] for s in slots[:8] if s["owner_id"] not in (0, 8)}
    if 18 <= group <= 21:
        return set(forces[group - 18]["members"])
    if group in (14, 15):
        my_forces = {slots[o - 1]["force"] for o in owners if o <= 8}
        same = {s["slot"] for s in slots[:8] if s["force"] in my_forces and s["owner_id"] not in (0, 8)}
        if group == 15:
            return same - set(owners)
        return {s["slot"] for s in slots[:8] if s["owner_id"] not in (0, 8)} - same
    return set()


def analyze(path: str) -> dict:
    mpq = MPQ(path)
    files = []
    if mpq.has("(listfile)"):
        files = [l for l in mpq.read("(listfile)").decode("latin-1").splitlines() if l]
    chk = Chk(mpq.read("staredit\\scenario.chk"))
    warnings = list(chk.warnings)

    info = chk.info()
    info["file"] = os.path.basename(path)
    info["file_size"] = os.path.getsize(path)
    info["archive_files"] = files
    slots, forces = chk.players()
    humans = {s["slot"] for s in slots[:8] if s["owner_id"] in HUMAN}
    computers = {s["slot"] for s in slots[:8] if s["owner_id"] in COMPUTER}
    side = lambda s: "사람" if s in humans else ("컴퓨터" if s in computers else ("중립" if s >= 9 else "기타"))

    locations = chk.locations()
    if chk.location_names_hidden():
        warnings.append("로케이션 이름이 지워져 있습니다 (맵 보호). 'Location 번호'로 적고, 역할은 트리거에서 추정했습니다.")
    loc_by = {l["index"]: l for l in locations}
    ctx = Ctx(chk, locations)

    unit_cfg, weapons = chk.unit_settings()
    weapon_by = {w["weapon_id"]: w for w in weapons}
    custom_by = {u["unit_id"]: u for u in unit_cfg}
    for u in unit_cfg:
        gw, aw = D.UNIT_WEAPONS.get(u["unit_id"], (None, None))
        u["ground_weapon"] = weapon_by[gw] if gw is not None and gw in weapon_by else None
        u["air_weapon"] = weapon_by[aw] if aw is not None and aw in weapon_by else None
        u["default"] = D.DEFAULT_STATS.get(u["unit_id"])

    placed = chk.units()

    # ---------------------------------------------------------------- 트리거
    trigs = []
    loc_refs = defaultdict(lambda: defaultdict(list))   # loc -> 역할 -> [트리거 번호]
    unit_refs = defaultdict(set)                         # unit_id -> {트리거}
    switches = defaultdict(lambda: {"set": [], "read": []})
    deaths = defaultdict(lambda: {"write": [], "read": []})
    scores = defaultdict(lambda: {"write": [], "read": []})
    spawns, rewards, teleports, heals, texts, orders = [], [], [], [], [], []
    victory, defeat = [], []
    eud = 0

    for raw in chk.triggers():
        owners = _owner_slots(raw["players"], slots)
        title = ""
        for a in raw["actions"]:
            if a["type"] == 47:
                title = ctx.text(a["string"])
        if not raw["conditions"] and not raw["actions"]:
            trigs.append({"index": raw["index"], "empty": True, "title": "", "owners": [],
                          "owner_text": "", "categories": [], "conditions": [], "actions": []})
            continue
        conds = []
        for c in raw["conditions"]:
            code, ko = cond_text(c, ctx)
            conds.append({"code": code, "ko": ko, "raw": c})
            if is_eud_cond(c):
                eud += 1
            t = c["type"]
            if t == 11:
                switches[c["res"]]["read"].append((raw["index"], "켜짐" if c["cmp"] == 2 else "꺼짐"))
            if t == 15 and not is_eud_cond(c):
                deaths[(c["player"], c["unit"])]["read"].append((raw["index"], f"{D.COMPARISON.get(c['cmp'])} {c['num']}"))
            if t == 21:
                scores[c["res"]]["read"].append((raw["index"], f"{D.COMPARISON.get(c['cmp'])} {c['num']}"))
            if t in (3, 7, 17) and c["loc"]:
                who = _resolve(c["player"], owners, slots, forces) if t == 3 else owners
                role = "사람이 들어오면 발동" if who & humans else "컴퓨터 유닛 감지"
                loc_refs[c["loc"]][role].append(raw["index"])
            if t in (2, 3, 5, 15, 6, 7, 8, 16, 17, 18) and c["unit"] < 228:
                unit_refs[c["unit"]].add(raw["index"])

        acts = []
        cats = set()
        preserve = any(a["type"] == 3 for a in raw["actions"])
        cond_summary = " 그리고 ".join(c["ko"] for c in conds) or "(조건 없음)"
        for a in raw["actions"]:
            code, ko = act_text(a, ctx)
            acts.append({"code": code, "ko": ko, "raw": a})
            t = a["type"]
            tgt = _resolve(a["player"], owners, slots, forces)
            if a["unit"] < 228 and t in (11, 44, 22, 23, 24, 25, 39, 43, 46, 48, 49, 50, 51):
                unit_refs[a["unit"]].add(raw["index"])
            if t == 1:
                cats.add("victory"); victory.append(raw["index"])
            elif t in (2, 56):
                cats.add("defeat"); defeat.append(raw["index"])
            elif t in (11, 44):
                to_human = bool(tgt & humans)
                cats.add("player_spawn" if to_human else "enemy_spawn")
                if a["unit"] != 101:  # Map Revealer는 시야용
                    spawns.append({"trigger": raw["index"], "title": title, "side": "사람" if to_human else "컴퓨터",
                                   "player": ctx.player(a["player"]), "unit_id": a["unit"], "unit": ctx.unit(a["unit"]),
                                   "count": max(a["num2"], 1), "loc": a["loc"], "loc_name": ctx.loc(a["loc"]),
                                   "repeat": preserve, "when": cond_summary})
                role = "플레이어 유닛 생성 지점" if to_human else "적 생성 지점"
                if a["unit"] == 101:
                    role = "시야 밝히기"
                loc_refs[a["loc"]][role].append(raw["index"])
            elif t in (26, 27):
                cats.add("economy")
                rewards.append({"trigger": raw["index"], "title": title, "text": ko, "when": cond_summary,
                                "repeat": preserve})
                if t == 27:
                    scores[a["unit"]]["write"].append((raw["index"], f"{D.MODIFIER.get(a['num2'])} {a['num']}"))
            elif t == 39:
                cats.add("teleport")
                teleports.append({"trigger": raw["index"], "title": title, "from": a["loc"], "to": a["num"],
                                  "text": ko, "when": cond_summary,
                                  "side": "사람" if tgt & humans else "컴퓨터"})
                loc_refs[a["loc"]]["순간이동 출발"].append(raw["index"])
                loc_refs[a["num"]]["순간이동 도착"].append(raw["index"])
            elif t in (49, 51) and a["num"] >= 100 or t == 50:
                cats.add("heal")
                heals.append({"trigger": raw["index"], "title": title, "text": ko, "when": cond_summary,
                              "repeat": preserve})
                loc_refs[a["loc"]]["회복 범위"].append(raw["index"])
            elif t in (15, 16, 46):
                cats.add("ai")
                if t == 46:
                    orders.append({"trigger": raw["index"], "from": a["loc"], "to": a["num"], "text": ko})
                    loc_refs[a["loc"]]["AI 명령 출발"].append(raw["index"])
                    loc_refs[a["num"]]["AI 공격·이동 목표"].append(raw["index"])
            elif t in (7, 8, 9, 10, 12, 28, 29):
                cats.add("presentation")
                if t in (7, 9, 12) and a["string"]:
                    texts.append({"trigger": raw["index"], "title": title, "kind": D.ACTIONS[t],
                                  "text": ctx.text(a["string"])})
                if t in (10, 28) and a["loc"]:
                    loc_refs[a["loc"]]["카메라·미니맵 표시"].append(raw["index"])
            elif t in (13, 14, 45):
                cats.add("variable")
                if t == 13:
                    switches[a["num"]]["set"].append((raw["index"], D.SWITCH_ACTION.get(a["num2"], "?")))
                if t == 45:
                    if is_eud_act(a):
                        eud += 1
                    else:
                        deaths[(a["player"], a["unit"])]["write"].append(
                            (raw["index"], f"{D.MODIFIER.get(a['num2'])} {a['num']}"))
            elif t in (57, 17, 18, 19, 20, 21, 32, 33, 34, 35, 36, 37, 40):
                cats.add("setup")
            elif t == 48:
                cats.add("ownership")
                loc_refs[a["loc"]]["소유권 이전"].append(raw["index"])
            elif t == 43:
                cats.add("invincible")
            if t in (22, 23, 24, 25) and a["unit"] == 231 and tgt & humans:
                cats.add("rule")
                loc_refs[a["loc"]]["건물 금지 구역"].append(raw["index"])
            if t in (23, 25) and a["loc"] and a["unit"] != 231:
                loc_refs[a["loc"]]["유닛 제거 범위"].append(raw["index"])
        side_txt = ", ".join(sorted({side(o) for o in owners})) or "-"
        trigs.append({"index": raw["index"], "empty": False, "title": title, "owners": sorted(owners),
                      "owner_text": trigger_owner_text(raw["players"]), "owner_side": side_txt,
                      "repeat": preserve, "categories": sorted(cats), "conditions": conds, "actions": acts})

    if eud:
        warnings.append(f"EUD(메모리 직접 조작) 조건·액션이 {eud}개 있습니다. 이 부분은 의미를 자동으로 알 수 없습니다.")

    # 브리핑
    briefing = []
    for raw in chk.triggers("MBRF"):
        for a in raw["actions"]:
            if a["string"] and a["type"] in (3, 4, 8):  # MBRF: 3=Text, 8=Transmission 계열
                s = ctx.text(a["string"])
                if s:
                    briefing.append(s)

    # ---------------------------------------------------------------- 로케이션 정리
    loc_out = []
    for idx, roles in sorted(loc_refs.items()):
        l = loc_by.get(idx)
        if not l:
            continue
        inside = Counter()
        for u in (placed if idx != 64 else []):
            if l["left"] <= u["x"] <= l["right"] and l["top"] <= u["y"] <= l["bottom"]:
                inside[(u["owner"], ctx.unit(u["unit_id"]))] += 1
        titles = sorted({t["title"] for t in trigs for r in roles.values() for i in r if t["index"] == i and t["title"]})
        loc_out.append({**l, "roles": {k: sorted(set(v)) for k, v in roles.items()},
                        "trigger_titles": titles,
                        "units_inside": [{"owner": o, "unit": n, "count": c} for (o, n), c in inside.most_common()]})

    # ---------------------------------------------------------------- 배치 요약
    by_owner = defaultdict(Counter)
    for u in placed:
        by_owner[u["owner"]][ctx.unit(u["unit_id"])] += 1
    placed_summary = {o: [{"unit": n, "count": c} for n, c in cnt.most_common()] for o, cnt in sorted(by_owner.items())}

    # 목표 상태(컴퓨터 유닛 수를 확인하는 조건) — 보스·목표물 추정
    # 사람 쪽 트리거가 컴퓨터 유닛 수(또는 처치 수)를 보는 경우만. 컴퓨터가 자기 유닛을 세는 건 생성 상한이라 뺌.
    objectives = defaultdict(list)
    for t in trigs:
        if not set(t["owners"]) & humans:
            continue
        for c in t["conditions"]:
            r = c["raw"]
            if r["type"] == 3 and not (r["cmp"] == 10 and r["num"] == 0):
                continue  # 구역 진입 감지는 목표가 아님 (0개 남음 확인만 목표)
            if r["type"] in (2, 3, 5) and r["unit"] < 228:
                tgt = _resolve(r["player"], set(t["owners"]), slots, forces)
                if (r["type"] == 5 and tgt & humans) or (tgt and tgt <= computers):
                    objectives[ctx.unit(r["unit"])].append((t["index"], c["ko"]))

    # 순위표 이름 (예: Kills 점수를 'Gold'라는 이름으로 보여 줌)
    board_names = {}
    for t in trigs:
        for a in t["actions"]:
            r = a["raw"]
            if r["type"] == 21 and r["unit"] < 8:
                board_names[D.SCORE_TYPES[r["unit"]]] = ctx.text(r["string"])
            if r["type"] == 19 and r["unit"] < 3:
                board_names[D.RESOURCE_TYPES[r["unit"]]] = ctx.text(r["string"])

    # 보상은 트리거 하나에 한 줄로
    merged = {}
    for r in rewards:
        if r["trigger"] in merged:
            merged[r["trigger"]]["text"] += " / " + r["text"]
        else:
            merged[r["trigger"]] = dict(r)
    rewards = list(merged.values())

    model = {
        "info": info, "players": slots, "forces": forces,
        "humans": sorted(humans), "computers": sorted(computers),
        "unit_settings": unit_cfg,
        "weapons_used": [w for w in weapons if any(
            (u.get("ground_weapon") or {}).get("weapon_id") == w["weapon_id"] or
            (u.get("air_weapon") or {}).get("weapon_id") == w["weapon_id"] for u in unit_cfg)],
        "upgrades": chk.upgrade_settings(), "upgrade_levels": chk.upgrade_levels(),
        "techs": chk.tech_settings(), "tech_availability": chk.tech_availability(),
        "unit_availability": chk.unit_availability(), "cuwp": chk.cuwp(),
        "locations": loc_out, "all_locations": locations,
        "placed_units": placed, "placed_summary": placed_summary,
        "doodad_count": chk.doodads_count(),
        "triggers": trigs, "briefing": briefing,
        "systems": {
            "victory": victory, "defeat": defeat, "spawns": spawns, "rewards": rewards,
            "teleports": teleports, "heals": heals, "orders": orders, "texts": texts,
            "switches": {ctx.switch(k): v for k, v in sorted(switches.items())},
            "deaths": {f"{ctx.player(p)} / {ctx.unit(u, False)}": v for (p, u), v in deaths.items()},
            "scores": {D.SCORE_TYPES[k] if k < 8 else str(k): v for k, v in scores.items()},
            "board_names": board_names,
            "objectives": dict(objectives),
            "eud_count": eud,
        },
        "unit_refs": {ctx.unit(k): sorted(v) for k, v in unit_refs.items()},
        "tiles": _tiles(chk, info),
        "warnings": warnings,
        "custom_unit_names": {u["unit_id"]: u["custom_name"].strip() for u in unit_cfg if u["custom_name"].strip()},
        "_custom_by": custom_by,
    }
    model["genre_signals"] = _genre_signals(model)
    return model


def _tiles(chk, info):
    import struct
    b = chk.get("MTXM") or chk.get("TILE") or b""
    w, h = info["width"], info["height"]
    n = min(len(b) // 2, w * h)
    vals = list(struct.unpack_from(f"<{n}H", b)) + [0] * (w * h - n)
    return vals


def _genre_signals(m):
    """장르 추정 근거. 점수가 아니라 '이런 신호가 있다'를 나열."""
    s = m["systems"]
    sig = []
    hs = [x for x in s["spawns"] if x["side"] == "사람"]
    es = [x for x in s["spawns"] if x["side"] == "컴퓨터"]
    single_hero = sum(1 for x in hs if x["count"] == 1)
    if single_hero >= 3:
        sig.append(("영웅 조작형(RPG·특수부대)", f"플레이어에게 유닛을 1개씩 지급하는 생성이 {single_hero}건"))
    if es:
        rep = sum(1 for x in es if x["repeat"])
        sig.append(("적 웨이브·매복", f"적 생성 {len(es)}건 (반복 {rep}건), 총 {sum(x['count'] for x in es)}마리"))
    if s["heals"]:
        sig.append(("회복 지점", f"회복 트리거 {len(s['heals'])}개"))
    if s["teleports"]:
        sig.append(("순간이동·구역 전환", f"순간이동 {len(s['teleports'])}건"))
    if s["rewards"]:
        sig.append(("처치 보상 경제", f"자원·점수 변경 {len(s['rewards'])}건"))
    if s["objectives"]:
        sig.append(("목표물 파괴형 진행", f"목표 유닛 조건 {len(s['objectives'])}종"))
    if len(m["humans"]) >= 2 and any(f["allies"] and len(f["members"]) >= 2 for f in m["forces"]):
        sig.append(("협동 플레이", f"사람 {len(m['humans'])}명이 같은 진영"))
    return sig
