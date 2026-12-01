"""scenario.chk 섹션 파서 → 파이썬 dict (그대로 JSON으로 저장 가능)."""
from __future__ import annotations

import struct
from collections import defaultdict

from . import data as D


def split_sections(chk: bytes):
    """섹션 목록. 같은 이름이 여러 번 나오면 모두 남깁니다(보호 맵 대비)."""
    out = defaultdict(list)
    pos = 0
    while pos + 8 <= len(chk):
        name = chk[pos:pos + 4].decode("latin-1")
        size = struct.unpack_from("<i", chk, pos + 4)[0]
        pos += 8
        if size < 0:  # 보호 기법: 음수 크기 → 뒤로 점프
            pos += size
            continue
        out[name].append(chk[pos:pos + size])
        pos += size
    return out


def _looks_korean(b: bytes) -> bool:
    """높은 바이트가 모두 완성형 한글(두 바이트 다 0xA1 이상) 짝이면 cp949로 봄."""
    i, pairs = 0, 0
    while i < len(b):
        c = b[i]
        if c < 0x80:
            i += 1
            continue
        if i + 1 < len(b) and 0xA1 <= c <= 0xFE and 0xA1 <= b[i + 1] <= 0xFE:
            pairs += 1
            i += 2
            continue
        return False
    return pairs > 0


def _decode(b: bytes) -> str:
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        pass
    if _looks_korean(b):
        return b.decode("cp949", errors="replace")
    return b.decode("cp1252", errors="replace")  # 영문 맵의 ’ “ ” 같은 문자


def _clean(s: str) -> str:
    """스타1 색 코드(\\x01~\\x1F)를 표시용 태그로 바꿈."""
    out = []
    for ch in s:
        o = ord(ch)
        if ch in "\r":
            continue
        if ch == "\n":
            out.append("\n")
        elif o < 0x20 and ch != "\t":
            out.append("")  # 색 코드는 지움 (원문은 raw_strings에 남김)
        else:
            out.append(ch)
    return "".join(out)


class Chk:
    def __init__(self, raw: bytes):
        self.raw = raw
        self.sec = split_sections(raw)
        self.warnings: list[str] = []
        for name, lst in self.sec.items():
            if len(lst) > 1:
                self.warnings.append(f"섹션 {name}가 {len(lst)}번 나옵니다 (마지막 것을 씀)")
        self.strings = self._strings()

    def get(self, name: str) -> bytes | None:
        lst = self.sec.get(name)
        return lst[-1] if lst else None

    # ------------------------------------------------------------ 문자열
    def _strings(self):
        b = self.get("STRx")
        wide = b is not None
        if not wide:
            b = self.get("STR ")
        if not b:
            return [""]
        if wide:
            n = struct.unpack_from("<I", b, 0)[0]
            offs = struct.unpack_from(f"<{n}I", b, 4)
        else:
            n = struct.unpack_from("<H", b, 0)[0]
            offs = struct.unpack_from(f"<{n}H", b, 2)
        res = [""]
        for o in offs:
            if o >= len(b):
                res.append("")
                continue
            end = b.find(b"\0", o)
            res.append(_decode(b[o:end if end >= 0 else len(b)]))
        return res

    def s(self, idx: int) -> str:
        if 0 < idx < len(self.strings):
            return _clean(self.strings[idx])
        return ""

    # ------------------------------------------------------------ 기본 정보
    def info(self):
        ver = self.get("VER ")
        era = self.get("ERA ")
        dim = self.get("DIM ")
        sprp = self.get("SPRP")
        name_i, desc_i = struct.unpack("<HH", sprp) if sprp and len(sprp) >= 4 else (0, 0)
        w, h = struct.unpack("<HH", dim[:4]) if dim else (0, 0)
        v = struct.unpack("<H", ver[:2])[0] if ver else 0
        tileset = (struct.unpack("<H", era[:2])[0] & 7) if era else 0
        return {
            "name": self.s(name_i), "description": self.s(desc_i),
            "version": v, "version_label": {59: "스타1 원판", 63: "스타1 1.04 (하이브리드)",
                                             205: "브루드워"}.get(v, f"알 수 없음({v})"),
            "width": w, "height": h, "tileset": D.TILESETS[tileset],
        }

    def players(self):
        ownr = self.get("OWNR") or bytes(12)
        side = self.get("SIDE") or bytes(12)
        forc = self.get("FORC") or b""
        forc = forc + bytes(20 - len(forc))
        p_force = list(forc[:8])
        f_names = struct.unpack_from("<4H", forc, 8)
        f_flags = list(forc[16:20])
        players = []
        for i in range(12):
            players.append({
                "slot": i + 1, "owner": D.OWNER_TYPES.get(ownr[i], str(ownr[i])),
                "owner_id": ownr[i], "race": D.RACES.get(side[i], str(side[i])),
                "force": p_force[i] + 1 if i < 8 else None,
            })
        forces = []
        for f in range(4):
            fl = f_flags[f]
            forces.append({
                "index": f + 1, "name": " ".join(self.s(f_names[f]).split()) or f"Force {f + 1}",
                "random_start": bool(fl & 1), "allies": bool(fl & 2),
                "allied_victory": bool(fl & 4), "shared_vision": bool(fl & 8),
                "members": [p["slot"] for p in players[:8] if p["force"] == f + 1
                            and p["owner_id"] not in (0, 8)],
            })
        return players, forces

    # ------------------------------------------------------------ 배치
    def units(self):
        b = self.get("UNIT") or b""
        res = []
        for i in range(len(b) // 36):
            (serial, x, y, uid, _rel, _vsp, _vel, owner, hp, sh, en, resamt, hangar,
             state, _unused, _related) = struct.unpack_from("<IHHHHHHBBBBIHHII", b, i * 36)
            res.append({"x": x, "y": y, "unit_id": uid, "unit": D.UNITS[uid] if uid < 233 else f"#{uid}",
                        "owner": owner + 1, "hp": hp, "shield": sh, "energy": en,
                        "resources": resamt, "state": state})
        return res

    def locations(self):
        b = self.get("MRGN") or b""
        res = []
        for i in range(len(b) // 20):
            l, t, r, bt, sid, elev = struct.unpack_from("<IIIIHH", b, i * 20)
            name = self.s(sid)
            if i == 63:
                name = name or "Anywhere"
            if not (l or t or r or bt or sid) and i != 63:
                continue
            res.append({"index": i + 1, "name": name or f"Location {i + 1}",
                        "left": l, "top": t, "right": r, "bottom": bt,
                        "width": abs(r - l), "height": abs(bt - t), "elevation_flags": elev})
        return res

    def doodads_count(self):
        b = self.get("DD2 ") or b""
        return len(b) // 8

    # ------------------------------------------------------------ 설정
    def unit_settings(self):
        b = self.get("UNIx") or self.get("UNIS")
        if not b:
            return [], []
        n_w = 130 if len(b) >= 4168 else 100
        o = 0
        use_def = b[o:o + 228]; o += 228
        hp = struct.unpack_from("<228I", b, o); o += 912
        sh = struct.unpack_from("<228H", b, o); o += 456
        ar = b[o:o + 228]; o += 228
        bt = struct.unpack_from("<228H", b, o); o += 456
        mi = struct.unpack_from("<228H", b, o); o += 456
        ga = struct.unpack_from("<228H", b, o); o += 456
        nm = struct.unpack_from("<228H", b, o); o += 456
        dmg = struct.unpack_from(f"<{n_w}H", b, o); o += n_w * 2
        bon = struct.unpack_from(f"<{n_w}H", b, o)
        units = []
        for i in range(228):
            if use_def[i]:
                continue
            units.append({"unit_id": i, "unit": D.UNITS[i], "custom_name": self.s(nm[i]),
                          "hp": hp[i] >> 8, "shield": sh[i], "armor": ar[i],
                          "build_time_frames": bt[i], "minerals": mi[i], "gas": ga[i]})
        # 무기는 '기본값 사용' 칸이 없음 → 유닛이 사용자 설정일 때만 이 값이 적용됨
        weapons = [{"weapon_id": i, "weapon": D.WEAPONS[i], "damage": dmg[i], "upgrade_bonus": bon[i]}
                   for i in range(n_w)]
        return units, weapons

    def location_names_hidden(self) -> bool:
        """로케이션 이름 문자열 번호가 범위를 벗어나면 보호로 이름이 지워진 것."""
        b = self.get("MRGN") or b""
        bad = 0
        for i in range(len(b) // 20):
            sid = struct.unpack_from("<H", b, i * 20 + 16)[0]
            if sid >= len(self.strings):
                bad += 1
        return bad > 5

    def unit_availability(self):
        b = self.get("PUNI")
        if not b or len(b) < 5700:
            return {}
        per = [b[p * 228:(p + 1) * 228] for p in range(12)]
        glob = b[2736:2964]
        use = [b[2964 + p * 228:2964 + (p + 1) * 228] for p in range(12)]
        disabled_global = [D.UNITS[i] for i in range(228) if not glob[i]]
        per_player = {}
        for p in range(8):
            off = [D.UNITS[i] for i in range(228) if not use[p][i] and not per[p][i]]
            on = [D.UNITS[i] for i in range(228) if not use[p][i] and per[p][i] and not glob[i]]
            if off or on:
                per_player[p + 1] = {"disabled": off, "enabled_override": on}
        return {"globally_disabled": disabled_global, "per_player": per_player}

    def upgrade_settings(self):
        b = self.get("UPGx")
        n = 61
        if not b:
            b = self.get("UPGS"); n = 46
            if not b:
                return []
        o = 0
        use = b[o:o + n]; o += n
        if n == 61:
            o += 1
        vals = []
        for _ in range(6):
            vals.append(struct.unpack_from(f"<{n}H", b, o)); o += n * 2
        res = []
        for i in range(n):
            if use[i]:
                continue
            res.append({"upgrade_id": i, "upgrade": D.UPGRADES[i], "mineral_base": vals[0][i],
                        "mineral_factor": vals[1][i], "gas_base": vals[2][i], "gas_factor": vals[3][i],
                        "time_base": vals[4][i], "time_factor": vals[5][i]})
        return res

    def upgrade_levels(self):
        b = self.get("PUPx"); n = 61
        if not b:
            b = self.get("UPGR"); n = 46
            if not b:
                return {}
        mx = [b[p * n:(p + 1) * n] for p in range(12)]
        st = [b[12 * n + p * n:12 * n + (p + 1) * n] for p in range(12)]
        gmax = b[24 * n:25 * n]; gst = b[25 * n:26 * n]
        use = [b[26 * n + p * n:26 * n + (p + 1) * n] for p in range(12)]
        res = {"global": [], "per_player": {}}
        for i in range(n):
            if gmax[i] or gst[i]:
                res["global"].append({"upgrade": D.UPGRADES[i], "max": gmax[i], "start": gst[i]})
        for p in range(8):
            rows = [{"upgrade": D.UPGRADES[i], "max": mx[p][i], "start": st[p][i]}
                    for i in range(n) if not use[p][i]]
            if rows:
                res["per_player"][p + 1] = rows
        return res

    def tech_settings(self):
        b = self.get("TECx"); n = 44
        if not b:
            b = self.get("TECS"); n = 24
            if not b:
                return []
        use = b[:n]
        o = n
        vals = []
        for _ in range(4):
            vals.append(struct.unpack_from(f"<{n}H", b, o)); o += n * 2
        return [{"tech_id": i, "tech": D.TECHS[i], "minerals": vals[0][i], "gas": vals[1][i],
                 "time": vals[2][i], "energy": vals[3][i]} for i in range(n) if not use[i]]

    def tech_availability(self):
        b = self.get("PTEx"); n = 44
        if not b:
            b = self.get("PTEC"); n = 24
            if not b:
                return {}
        avail = [b[p * n:(p + 1) * n] for p in range(12)]
        res_ = [b[12 * n + p * n:12 * n + (p + 1) * n] for p in range(12)]
        gav = b[24 * n:25 * n]; gres = b[25 * n:26 * n]
        use = [b[26 * n + p * n:26 * n + (p + 1) * n] for p in range(12)]
        out = {"global_researched": [D.TECHS[i] for i in range(n) if gres[i]],
               "global_unavailable": [D.TECHS[i] for i in range(n) if not gav[i]],
               "per_player": {}}
        for p in range(8):
            rows = [{"tech": D.TECHS[i], "available": bool(avail[p][i]), "researched": bool(res_[p][i])}
                    for i in range(n) if not use[p][i]]
            if rows:
                out["per_player"][p + 1] = rows
        return out

    def cuwp(self):
        b = self.get("UPRP") or b""
        used = self.get("UPUS") or bytes(64)
        res = []
        for i in range(len(b) // 20):
            if i < len(used) and not used[i]:
                continue
            (_vsp, _vel, owner, hp, sh, en, amt, hangar, flags, _u) = struct.unpack_from("<HHBBBBIHHI", b, i * 20)
            res.append({"slot": i + 1, "hp": hp, "shield": sh, "energy": en, "resources": amt,
                        "hangar": hangar, "flags": flags})
        return res

    def wavs(self):
        b = self.get("WAV ") or b""
        ids = struct.unpack_from(f"<{len(b) // 4}I", b)
        return [self.s(i) for i in ids if i]

    # ------------------------------------------------------------ 트리거
    def triggers(self, section="TRIG"):
        b = self.get(section) or b""
        res = []
        for t in range(len(b) // 2400):
            base = t * 2400
            conds, acts = [], []
            for c in range(16):
                (loc, grp, num, unit, cmp, ctype, rtype, flags, _mask) = struct.unpack_from(
                    "<IIIHBBBBH", b, base + c * 20)
                if ctype == 0:
                    continue
                conds.append({"type": ctype, "loc": loc, "player": grp, "num": num, "unit": unit,
                              "cmp": cmp, "res": rtype, "flags": flags})
            for a in range(64):
                (loc, s_id, wav, time, grp, num, unit, atype, num2, flags, _p, _mask) = struct.unpack_from(
                    "<IIIIIIHBBBBH", b, base + 320 + a * 32)
                if atype == 0:
                    continue
                acts.append({"type": atype, "loc": loc, "string": s_id, "wav": wav, "time": time,
                             "player": grp, "num": num, "unit": unit, "num2": num2, "flags": flags})
            exflags = struct.unpack_from("<I", b, base + 2368)[0]
            players = list(b[base + 2372:base + 2400])
            res.append({"index": t + 1, "conditions": conds, "actions": acts, "exec_flags": exflags,
                        "players": [i for i in range(27) if players[i]]})
        return res
