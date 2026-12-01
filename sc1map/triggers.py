"""트리거 조건/액션을 두 가지 글로 바꿈.

- code: SCMDraft 문법과 비슷한 한 줄 (맵 제작자에게 익숙한 형태)
- ko:   한국어 설명 (기획자가 읽는 형태)
"""
from __future__ import annotations

from . import data as D

KO_CMP = {0: "이상", 1: "이하", 10: "정확히"}
KO_MOD = {7: "=", 8: "+", 9: "−"}


def qty(n, cmp, unit="개"):
    if cmp == 10:
        return f"정확히 {n}{unit}"
    return f"{n}{unit} {KO_CMP.get(cmp, '?')}"


def mod(n, m):
    return f"{KO_MOD.get(m, '?')} {n}"


class Ctx:
    """이름 찾기용 맥락 (문자열, 로케이션, 스위치 이름)."""

    def __init__(self, chk, locations):
        self.chk = chk
        self.loc_names = {l["index"]: l["name"] for l in locations}
        self.unit_names = {}
        units, _ = chk.unit_settings()
        for u in units:
            n = u["custom_name"].strip()
            if n:
                self.unit_names[u["unit_id"]] = n
        self.switch_names = {}
        sw = chk.get("SWNM")
        if sw:
            import struct
            ids = struct.unpack_from(f"<{len(sw) // 4}I", sw)
            for i, sid in enumerate(ids):
                if sid:
                    self.switch_names[i] = chk.s(sid)

    def player(self, g: int) -> str:
        return D.PLAYER_GROUPS[g] if g < len(D.PLAYER_GROUPS) else f"EUD#{g}"

    def unit(self, u: int, with_custom=True) -> str:
        base = D.UNITS[u] if u < len(D.UNITS) else f"Unit#{u}"
        c = self.unit_names.get(u) if with_custom else None
        return f"{base} [{c}]" if c else base

    def loc(self, i: int) -> str:
        if i == 0:
            return "(없음)"
        return self.loc_names.get(i, f"Location {i}")

    def switch(self, i: int) -> str:
        return self.switch_names.get(i, f"Switch {i + 1}")

    def text(self, sid: int, limit: int | None = None) -> str:
        s = self.chk.s(sid).replace("\n", " / ").strip()
        if limit and len(s) > limit:
            s = s[:limit] + "…"
        return s


def is_eud_cond(c) -> bool:
    return c["type"] == 15 and (c["player"] > 26 or c["unit"] >= 233)


def is_eud_act(a) -> bool:
    return a["type"] == 45 and (a["player"] > 26 or a["unit"] >= 233)


def cond_text(c, x: Ctx):
    t = c["type"]
    name = D.CONDITIONS.get(t, (f"Condition#{t}", ""))[0]
    p, n, u, loc = x.player(c["player"]), c["num"], x.unit(c["unit"]), x.loc(c["loc"])
    cmp_en, cmp_ko = D.COMPARISON.get(c["cmp"], str(c["cmp"])), KO_CMP.get(c["cmp"], "?")
    res = D.RESOURCE_TYPES[c["res"]] if c["res"] < 3 else str(c["res"])
    score = D.SCORE_TYPES[c["res"]] if c["res"] < 8 else str(c["res"])
    off = " (꺼짐)" if c["flags"] & 2 else ""
    if t == 1:
        code, ko = f'Countdown Timer({cmp_en}, {n})', f"카운트다운 타이머 {qty(n, c['cmp'], '초')}"
    elif t == 2:
        code, ko = f'Command("{p}", "{u}", {cmp_en}, {n})', f"{p}의 {u} 보유 {qty(n, c['cmp'])}"
    elif t == 3:
        code, ko = (f'Bring("{p}", "{u}", "{loc}", {cmp_en}, {n})',
                    f"[{loc}] 안 {p}의 {u} {qty(n, c['cmp'])}")
    elif t == 4:
        code, ko = f'Accumulate("{p}", {cmp_en}, {n}, {res})', f"{p}의 {res} {qty(n, c['cmp'], '')}"
    elif t == 5:
        code, ko = f'Kill("{p}", "{u}", {cmp_en}, {n})', f"{p}의 {u} 처치 수 {qty(n, c['cmp'])}"
    elif t in (6, 16):
        w = "많음" if t == 6 else "적음"
        code, ko = f'{name}("{u}")', f"{u} 보유 수가 가장 {w}"
    elif t in (7, 17):
        w = "많음" if t == 7 else "적음"
        code, ko = f'{name}("{u}", "{loc}")', f"[{loc}]의 {u} 보유 수가 가장 {w}"
    elif t in (8, 18):
        w = "많음" if t == 8 else "적음"
        code, ko = f'{name}("{u}")', f"{u} 처치 수가 가장 {w}"
    elif t in (9, 19):
        w = "높음" if t == 9 else "낮음"
        code, ko = f'{name}({score})', f"{score} 점수가 가장 {w}"
    elif t in (10, 20):
        w = "많음" if t == 10 else "적음"
        code, ko = f'{name}({res})', f"{res}가 가장 {w}"
    elif t == 11:
        st = D.SWITCH_STATE.get(c["cmp"], str(c["cmp"]))
        sw = x.switch(c["res"])
        code = f'Switch("{sw}", {"set" if c["cmp"] == 2 else "not set"})'
        ko = f"스위치 [{sw}] {'켜짐' if c['cmp'] == 2 else '꺼짐'}"
    elif t == 12:
        code, ko = f'Elapsed Time({cmp_en}, {n})', f"게임 경과 {qty(n, c['cmp'], '초')}"
    elif t == 14:
        code, ko = f'Opponents("{p}", {cmp_en}, {n})', f"{p}의 남은 적 {qty(n, c['cmp'], '명')}"
    elif t == 15:
        if is_eud_cond(c):
            code = f'Deaths("{p}", "{u}", {cmp_en}, {n})  // EUD'
            ko = f"[EUD 메모리 읽기] 주소 칸 {c['player']}/{c['unit']} 값 {qty(n, c['cmp'], '')}"
        else:
            code = f'Deaths("{p}", "{x.unit(c["unit"], False)}", {cmp_en}, {n})'
            ko = f"{p}의 [{x.unit(c['unit'], False)}] 데스 값 {qty(n, c['cmp'], '')}"
    elif t == 21:
        code, ko = f'Score("{p}", {score}, {cmp_en}, {n})', f"{p}의 {score} 점수 {qty(n, c['cmp'], '')}"
    elif t == 22:
        code, ko = "Always()", "항상"
    elif t == 23:
        code, ko = "Never()", "절대 안 함 (꺼 둔 트리거)"
    else:
        code, ko = f"{name}()", name
    return code + off, ko + off


def _count(n2: int) -> str:
    return "All" if n2 == 0 else str(n2)


def _count_ko(n2: int) -> str:
    return "전부" if n2 == 0 else f"{n2}개"


def act_text(a, x: Ctx):
    t = a["type"]
    name = D.ACTIONS.get(t, f"Action#{t}")
    p, u, loc = x.player(a["player"]), x.unit(a["unit"]), x.loc(a["loc"])
    n, n2 = a["num"], a["num2"]
    txt = x.text(a["string"])
    wav = x.chk.s(a["wav"]) if a["wav"] else ""
    mod_en, mod_ko = D.MODIFIER.get(n2, str(n2)), KO_MOD.get(n2, "?")
    off = " (꺼짐)" if a["flags"] & 2 else ""
    if t in (1, 2, 56):
        ko = {1: "승리", 2: "패배", 56: "무승부"}[t]
        code = f"{name}()"
    elif t == 3:
        code, ko = "Preserve Trigger()", "이 트리거를 계속 반복"
    elif t == 4:
        code, ko = f"Wait({a['time']})", f"{a['time'] / 1000:g}초 기다림"
    elif t in (5, 6, 54, 55, 30, 31, 58, 59):
        code, ko = f"{name}()", name
    elif t == 7:
        code = f'Transmission("{txt}", "{u}", "{loc}", {mod_en}, {n}, "{wav}", {a["time"]})'
        ko = f"[{loc}]의 {u} 초상화로 대사: \"{txt}\""
    elif t == 8:
        code, ko = f'Play WAV("{wav}", {a["time"]})', f"효과음 재생: {wav}"
    elif t == 9:
        disp = "Always Display" if a["flags"] & 4 else "Don't Always Display"
        code = f'Display Text Message({disp}, "{txt}")'
        ko = f"화면 글: \"{txt}\""
    elif t == 10:
        code, ko = f'Center View("{loc}")', f"카메라를 [{loc}]로 이동"
    elif t == 11:
        code = f'Create Unit with Properties("{p}", "{u}", {max(n2, 1)}, "{loc}", {n})'
        ko = f"{p}에게 {u} {max(n2, 1)}개를 [{loc}]에 생성 (속성 슬롯 {n})"
    elif t == 12:
        code, ko = f'Set Mission Objectives("{txt}")', f"목표 문구: \"{txt}\""
    elif t == 13:
        st = D.SWITCH_ACTION.get(n2, str(n2))
        code = f'Set Switch("{x.switch(n)}", {st.lower()})'
        ko = f"스위치 [{x.switch(n)}] " + {"Set": "켬", "Clear": "끔", "Toggle": "뒤집음",
                                             "Randomize": "무작위"}.get(st, st)
    elif t == 14:
        code, ko = f"Set Countdown Timer({mod_en}, {a['time']})", f"카운트다운 타이머 {mod(a['time'], n2)}초"
    elif t in (15, 16):
        script = n.to_bytes(4, "little").decode("latin-1")
        code = f'{name}("{script}"' + (f', "{loc}")' if t == 16 else ")")
        ko = f"AI 스크립트 {script} 실행" + (f" ([{loc}])" if t == 16 else "")
    elif t in (17, 18, 20):
        code = f'{name}("{txt}", "{u}"' + (f', "{loc}")' if t == 18 else ")")
        ko = f"순위표 \"{txt}\": {u} " + ("보유 수" if t != 20 else "처치 수")
    elif t == 19:
        res = D.RESOURCE_TYPES[a["unit"]] if a["unit"] < 3 else a["unit"]
        code, ko = f'{name}("{txt}", {res})', f"순위표 \"{txt}\": {res}"
    elif t == 21:
        sc = D.SCORE_TYPES[a["unit"]] if a["unit"] < 8 else a["unit"]
        code, ko = f'{name}("{txt}", {sc})', f"순위표 \"{txt}\": {sc} 점수"
    elif t in (33, 34, 35, 36, 37):
        code, ko = f'{name}("{txt}", ..., {n})', f"순위표 목표 \"{txt}\" = {n}"
    elif t == 32:
        code, ko = f"{name}({D.STATE_ACTION.get(n2, n2)})", f"순위표에 컴퓨터 표시 {D.STATE_ACTION.get(n2, n2)}"
    elif t == 40:
        code, ko = f"{name}({n})", f"탐욕 순위표 (목표 {n})"
    elif t in (22, 24):
        code = f'{name}("{p}", "{u}")'
        ko = f"{p}의 {u} 전부 " + ("처치" if t == 22 else "삭제")
    elif t in (23, 25):
        code = f'{name}("{p}", "{u}", {_count(n2)}, "{loc}")'
        ko = f"[{loc}]의 {p} {u} {_count_ko(n2)} " + ("처치" if t == 23 else "삭제")
    elif t == 26:
        res = D.RESOURCE_TYPES[a["unit"]] if a["unit"] < 3 else a["unit"]
        code, ko = f'Set Resources("{p}", {mod_en}, {n}, {res})', f"{p}의 {res} {mod(n, n2)}"
    elif t == 27:
        sc = D.SCORE_TYPES[a["unit"]] if a["unit"] < 8 else a["unit"]
        code, ko = f'Set Score("{p}", {mod_en}, {n}, {sc})', f"{p}의 {sc} 점수 {mod(n, n2)}"
    elif t == 28:
        code, ko = f'Minimap Ping("{loc}")', f"미니맵 [{loc}] 표시"
    elif t == 29:
        code, ko = f'Talking Portrait("{u}", {a["time"]})', f"{u} 초상화 {a['time'] / 1000:g}초 말하기"
    elif t == 38:
        code = f'Move Location("{p}", "{u}", "{loc}", "{x.loc(n)}")'
        ko = f"로케이션 [{x.loc(n)}]를 [{loc}] 안 {p}의 {u} 위치로 옮김"
    elif t == 39:
        code = f'Move Unit("{p}", "{u}", {_count(n2)}, "{loc}", "{x.loc(n)}")'
        ko = f"[{loc}]의 {p} {u} {_count_ko(n2)} → [{x.loc(n)}]로 순간이동"
    elif t == 41:
        code, ko = f'Set Next Scenario("{txt}")', f"다음 맵: {txt}"
    elif t == 42:
        code = f'Set Doodad State("{p}", "{u}", "{loc}", {D.STATE_ACTION.get(n2, n2)})'
        ko = f"[{loc}]의 {u} 장치 {D.STATE_ACTION.get(n2, n2)}"
    elif t == 43:
        st = D.STATE_ACTION.get(n2, n2)
        code = f'Set Invincibility("{p}", "{u}", "{loc}", {st})'
        ko = f"[{loc}]의 {p} {u} 무적 " + {"Enable": "켬", "Disable": "끔", "Toggle": "뒤집음"}.get(st, str(st))
    elif t == 44:
        code = f'Create Unit("{p}", "{u}", {max(n2, 1)}, "{loc}")'
        ko = f"{p}에게 {u} {max(n2, 1)}개를 [{loc}]에 생성"
    elif t == 45:
        if is_eud_act(a):
            code = f'Set Deaths("{p}", "{u}", {mod_en}, {n})  // EUD'
            ko = f"[EUD 메모리 쓰기] 주소 칸 {a['player']}/{a['unit']} 값 {mod(n, n2)}"
        else:
            un = x.unit(a["unit"], False)
            code = f'Set Deaths("{p}", "{un}", {mod_en}, {n})'
            ko = f"{p}의 [{un}] 데스 값 {mod(n, n2)}"
    elif t == 46:
        o = D.ORDERS.get(n2, n2)
        code = f'Order("{p}", "{u}", "{loc}", "{x.loc(n)}", {o})'
        ko = f"[{loc}]의 {p} {u}에게 [{x.loc(n)}]로 " + {"Move": "이동", "Patrol": "순찰", "Attack": "공격 이동"}.get(o, str(o)) + " 명령"
    elif t == 47:
        code, ko = f'Comment("{txt}")', f"주석: {txt}"
    elif t == 48:
        code = f'Give Units to Player("{p}", "{x.player(n)}", "{u}", {_count(n2)}, "{loc}")'
        ko = f"[{loc}]의 {p} {u} {_count_ko(n2)} → 소유권을 {x.player(n)}에게"
    elif t in (49, 50, 51):
        what = {49: "체력", 50: "기력", 51: "보호막"}[t]
        code = f'{name}("{p}", "{u}", {n}, {_count(n2)}, "{loc}")'
        ko = f"[{loc}]의 {p} {u} {_count_ko(n2)}의 {what}을 {n}%로"
    elif t == 52:
        code = f'{name}("{p}", {n}, {_count(n2)}, "{loc}")'
        ko = f"[{loc}]의 {p} 자원 지대 {_count_ko(n2)}의 남은 양을 {n}으로"
    elif t == 53:
        code = f'{name}("{p}", "{u}", {n}, {_count(n2)}, "{loc}")'
        ko = f"[{loc}]의 {p} {u} 격납 수 +{n}"
    elif t == 57:
        st = D.ALLIANCE.get(a["unit"], a["unit"])
        code, ko = f'Set Alliance Status("{p}", {st})', f"{p}를 {st}로 설정"
    else:
        code, ko = f"{name}(...)", name
    return code + off, ko + off


def trigger_owner_text(players: list[int]) -> str:
    names = []
    for i in players:
        if i < 8:
            names.append(f"Player {i + 1}")
        elif i == 17:
            names.append("All Players")
        elif 18 <= i <= 21:
            names.append(f"Force {i - 17}")
        else:
            names.append(f"#{i}")
    return ", ".join(names) or "(실행 주체 없음)"
