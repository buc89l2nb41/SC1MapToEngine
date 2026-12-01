"""분석 모델 (+ 00 기획 요약) → 한 장짜리 HTML 발표 자료 (기획서/09 한눈에 보기.html).

- 브라우저로 열면 16:9 슬라이드. ← → / 스페이스로 넘기고, G로 전체 목록, 인쇄하면 한 장에 한 슬라이드 PDF.
- 외부 파일·라이브러리 없음 (배치도 PNG도 안에 넣음).
- 각 슬라이드에 '자동 분석'(01~08, 사실) / '해석'(00 기획 요약) 표시를 단다.
"""
from __future__ import annotations

import base64
import html
import re
from collections import Counter

from .render import OWNER_COLORS, ROLE_COLORS

CATS = {
    "victory": "승리 조건", "defeat": "패배 조건", "enemy_spawn": "적 생성",
    "player_spawn": "플레이어 유닛 지급", "economy": "보상·경제", "teleport": "순간이동",
    "heal": "회복", "ai": "AI 명령", "presentation": "연출·안내", "variable": "변수 조작",
    "setup": "초기 설정", "rule": "규칙 강제", "ownership": "소유권 이전", "invincible": "무적",
}


# ---------------------------------------------------------------- 00 기획 요약 읽기
def parse_summary(text: str | None) -> dict:
    """'## 제목' 단위로 나눈다. 아직 빈 틀이면 {}."""
    if not text:
        return {}
    m = re.search(r"^status:\s*(.*)$", text, re.M)
    if not m or "작성됨" not in m.group(1):
        return {}
    body = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.S)
    out, cur = {}, None
    for line in body.splitlines():
        if line.startswith("## "):
            cur = line[3:].strip()
            out[cur] = []
        elif cur is not None:
            out[cur].append(line)
    return {k: v for k, v in out.items() if any(x.strip() for x in v)}


def _find(sm: dict, *keys):
    for k in sm:
        if any(key in k for key in keys):
            return sm[k]
    return None


def _tables(lines):
    """마크다운 표들 → [[행...]...] (머리 포함)."""
    out, cur = [], []
    for ln in lines + [""]:
        if ln.strip().startswith("|"):
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
                cur.append(cells)
        elif cur:
            out.append(cur)
            cur = []
    return out


def _items(lines, numbered=None):
    """목록 항목 → [(깊이, 글)]."""
    out = []
    for ln in lines:
        m = re.match(r"^(\s*)(?:[-*]|\d+\.)\s+(.*)", ln)
        if m and (numbered is None or bool(re.match(r"\s*\d+\.", ln)) == numbered):
            out.append((len(m.group(1)) // 2, m.group(2)))
    return out


def _paras(lines):
    """표·목록·제목이 아닌 문단 글."""
    return [ln.strip() for ln in lines
            if ln.strip() and not re.match(r"^\s*(\||[-*]\s|\d+\.\s|>|#)", ln)]


def _after(lines, label):
    """'**라벨**' 줄 다음의 목록."""
    out, on = [], False
    for ln in lines:
        if ln.strip().startswith("**"):
            on = label in ln
            continue
        if on:
            out.append(ln)
    return _items(out)


# ---------------------------------------------------------------- 글 꾸미기
def inline(s) -> str:
    s = html.escape(str(s))
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    s = re.sub(r"(?<![0-9A-Za-z>])(T\d+(?:~T?\d+)?|L\d+)(?![0-9A-Za-z])", r'<span class="ref">\1</span>', s)
    return s


def ul(items, cls="") -> str:
    out = [f'<ul class="{cls}">']
    for depth, t in items:
        out.append(f'<li class="d{min(depth, 2)}">{inline(t)}</li>')
    out.append("</ul>")
    return "".join(out)


def tbl(rows, cls="") -> str:
    if not rows:
        return ""
    head, *body = rows
    h = "".join(f"<th>{inline(c)}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body)
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


# ---------------------------------------------------------------- 발표 자료
class Deck:
    def __init__(self, m: dict, summary_text: str | None, png: bytes | None, needs=None):
        self.m = m
        self.s = m["systems"]
        self.sm = parse_summary(summary_text)
        self.png = png
        self.needs = needs or []
        self.slides = []
        self.trig = {t["index"]: t for t in m["triggers"]}

    # ---- 공통
    def add(self, title, body, kind="auto", sub="", src=""):
        badge = {"auto": ("자동 분석", "b-auto"), "interp": ("해석 · 00 기획 요약", "b-interp"),
                 "mix": ("해석 + 자동 분석", "b-mix"), "cover": ("", "")}[kind]
        self.slides.append((title, body, badge, sub, src))

    def kpi(self, n, label, note=""):
        return (f'<div class="kpi"><div class="kn">{html.escape(str(n))}</div>'
                f'<div class="kl">{html.escape(label)}</div>'
                + (f'<div class="kx">{html.escape(note)}</div>' if note else "") + "</div>")

    def short(self, t):
        return t.get("title") or f"Trigger {t['index']}"

    def cond_text(self, t):
        return " 그리고 ".join(c["ko"] for c in t.get("conditions", []) if c.get("ko")) or "항상"

    # ---- 숫자
    def numbers(self):
        m, s = self.m, self.s
        enemy = sum(x["count"] for x in s["spawns"] if x["side"] == "컴퓨터" and x["count"] > 0)
        placed_enemy = sum(1 for u in m["placed_units"] if u["owner"] in m["computers"])
        return [
            (len(m["humans"]), "사람 플레이어"),
            (len([t for t in m["triggers"] if not t.get("empty")]), "트리거"),
            (len(m["locations"]), "쓰인 로케이션"),
            (f"{placed_enemy:,}", "처음 배치된 컴퓨터 유닛"),
            (f"{enemy:,}", "이벤트로 나오는 적"),
            (len(s["texts"]), "화면 글"),
        ]

    # ================================================================ 슬라이드들
    def cover(self):
        i, m = self.m["info"], self.m
        force = next((f["name"] for f in m["forces"] if set(m["humans"]) & set(f["members"])), "")
        tags = "".join(f'<span class="tag">{html.escape(g[0])}</span>' for g in m["genre_signals"][:6])
        body = f"""
<div class="cover">
  <div class="eyebrow">StarCraft UMS 분석 기획서</div>
  <h1 class="ctitle">{html.escape(i['name'])}</h1>
  <div class="cmeta">{html.escape(i['tileset'])} · {i['width']}×{i['height']} 타일 · 사람 {len(m['humans'])}명
  {(' · 진영 ' + html.escape(force)) if force else ''}</div>
  <div class="tags">{tags}</div>
  <div class="cfoot">원본 <code>{html.escape(i['file'])}</code> · SC1MapToEngine 자동 생성
  · 해석 슬라이드 {'있음 (00 기획 요약)' if self.sm else '없음 (00 기획 요약이 비어 있음)'}</div>
</div>"""
        self.add("", body, "cover")

    def glance(self):
        sm = self.sm
        kpis = "".join(self.kpi(n, l) for n, l in self.numbers())
        one = _find(sm, "한 줄 요약")
        if one:
            lead = "".join(f"<p>{inline(p)}</p>" for p in _paras(one))
            kind = "mix"
        else:
            lead = "<p>장르 신호 (트리거에서 찾은 특징):</p>" + ul(
                [(0, f"**{g}** — {why}") for g, why in self.m["genre_signals"]])
            kind = "auto"
        sig = "".join(f'<div class="sig"><b>{html.escape(g)}</b><span>{html.escape(why)}</span></div>'
                      for g, why in self.m["genre_signals"]) if one else ""
        body = (f'<div class="lead">{lead}</div><div class="kpis">{kpis}</div>'
                + (f'<h3 class="sigh">트리거에서 찾은 특징</h3><div class="sigs">{sig}</div>' if sig else ""))
        self.add("이 맵은 어떤 게임인가", body, kind, sub="한 줄 요약과 숫자로 보는 규모")

    def loop(self):
        sec = _find(self.sm, "핵심 반복")
        if not sec:
            return
        steps = [t for d, t in _items(sec, numbered=True) if d == 0]
        if not steps:
            return
        n = len(steps)
        cards = []
        for k, t in enumerate(steps):
            head, _, rest = t.partition("→")
            cards.append(f'<div class="step"><div class="sn">{k + 1}</div>'
                         f'<div class="st">{inline(head.strip())}</div>'
                         + (f'<div class="sr">→ {inline(rest.strip())}</div>' if rest else "") + "</div>")
        arrows = '<div class="arrow">▶</div>'.join(cards)
        note = [p.lstrip("→ ").strip() for p in _paras(sec)]
        body = (f'<div class="loop" style="--n:{n}">{arrows}</div>'
                f'<div class="back">↺ {n}번에서 다시 1번으로</div>'
                + "".join(f'<div class="callout">{inline(p)}</div>' for p in note))
        self.add("핵심 반복 동작 (코어 루프)", body, "interp", sub="플레이어가 계속 되풀이하는 것")

    def timeline(self):
        sec = _find(self.sm, "진행 흐름")
        if not sec:
            return
        tabs = _tables(sec)
        if not tabs:
            return
        rows = tabs[0][1:]
        items = []
        for r in rows:
            stage = r[0] if r else ""
            text = r[1] if len(r) > 1 else ""
            ref = r[2] if len(r) > 2 else ""
            num, _, name = stage.partition(".")
            items.append(f'<div class="tl"><div class="tlb">{inline(num.strip())}</div>'
                         f'<div class="tln">{inline(name.strip() or stage)}</div>'
                         f'<div class="tlt">{inline(text)}</div><div class="tlr">{inline(ref)}</div></div>')
        note = _paras(sec)
        body = '<div class="timeline">' + "".join(items) + "</div>" + "".join(
            f'<div class="foot-note">{inline(p)}</div>' for p in note[:1])
        self.add("진행 흐름", body, "interp", sub="입장부터 승리까지 단계별로")

    def mapslide(self):
        m = self.m
        i = m["info"]
        W, H = i["width"] * 32, i["height"] * 32
        locs = [l for l in m["locations"] if l["index"] != 64]
        locs.sort(key=lambda l: (-len(l["roles"]), -len(l.get("trigger_titles", []))))
        top = locs[:9]
        img = ""
        if self.png:
            marks = []
            for l in top:
                cx = (min(l["left"], l["right"]) + max(l["left"], l["right"])) / 2 / W * 100
                cy = (min(l["top"], l["bottom"]) + max(l["top"], l["bottom"])) / 2 / H * 100
                marks.append(f'<span class="pin" style="left:{cx:.1f}%;top:{cy:.1f}%">L{l["index"]}</span>')
            b64 = base64.b64encode(self.png).decode()
            img = (f'<div class="mapbox" style="aspect-ratio:{W}/{H}"><img src="data:image/png;base64,{b64}" alt="배치도">'
                   + "".join(marks) + "</div>")
        rows = [["로케이션", "추정 역할", "트리거 이름"]]
        for l in top:
            roles = ", ".join(list(l["roles"])[:3])
            titles = ", ".join(l.get("trigger_titles", [])[:2])
            rows.append([f"L{l['index']}", roles, titles])
        legend = "".join(f'<span class="lg"><i style="border-color:{c}"></i>{html.escape(r)}</span>'
                         for r, c in ROLE_COLORS.items() if r != "순간이동 도착")
        owners = "".join(f'<span class="lg"><i class="dot" style="background:{OWNER_COLORS.get(p, "#bbb")}"></i>P{p}</span>'
                         for p in sorted({u["owner"] for u in m["placed_units"]}) if p in OWNER_COLORS)
        warn = "".join(f'<div class="foot-note">※ {html.escape(w)}</div>' for w in m["warnings"][:1])
        body = (f'<div class="two map2"><div>{img}<div class="legend">{legend}</div>'
                f'<div class="legend">배치 유닛: {owners}</div></div>'
                f'<div>{tbl(rows, "small")}{warn}</div></div>')
        self.add("맵 구성", body, "auto", sub="트리거가 많이 쓰는 구역 (네모 = 로케이션, 점 = 배치 유닛)",
                 src="04 맵과 로케이션")

    def winlose(self):
        s = self.s

        def card(idx, cls):
            t = self.trig.get(idx)
            if not t:
                return ""
            acts = [a["ko"] for a in t.get("actions", []) if a.get("ko") and not a["ko"].startswith("주석")]
            return (f'<div class="card {cls}"><div class="ch"><span class="ref">T{idx}</span> {inline(self.short(t))}'
                    f' <span class="who">{inline(t.get("owner_text", ""))}</span></div>'
                    f'<div class="cw"><b>조건</b> {inline(self.cond_text(t))}</div>'
                    f'<div class="cw"><b>결과</b> {inline(" / ".join(acts[:3]))}</div></div>')

        win = "".join(card(i, "win") for i in s["victory"][:3]) or '<div class="card">승리 트리거 없음</div>'
        lose = "".join(card(i, "lose") for i in s["defeat"][:4]) or '<div class="card">패배 트리거 없음</div>'
        obj = []
        for unit, refs in list(s["objectives"].items())[:4]:
            idxs = sorted({r[0] for r in refs})
            obj.append([unit, " ".join(f"T{x}" for x in idxs[:8])])
        objhtml = tbl([["목표 유닛", "이 유닛 수를 보는 트리거"]] + obj, "small") if obj else ""
        body = (f'<div class="two"><div><h3>이기는 조건</h3>{win}<h3>목표물</h3>{objhtml}</div>'
                f'<div><h3>지는 조건</h3>{lose}</div></div>')
        self.add("승리·패배와 목표", body, "auto", src="05 게임 시스템")

    def growth(self):
        sec = _find(self.sm, "성장")
        if not sec:
            return
        ups = {u["upgrade"]: u for u in self.m["upgrades"]}
        lv = sorted(self.m["upgrade_levels"].get("global", []), key=lambda x: -x["max"])
        rows = [["업그레이드", "최대 단계", "단계당 미네랄", "시간"]]
        for x in [x for x in lv if x["max"] > 3][:8]:
            u = ups.get(x["upgrade"], {})
            t = u.get("time_base", 0) + u.get("time_factor", 0)
            rows.append([x["upgrade"], str(x["max"]), f"{u.get('mineral_factor', '-')}", "즉시" if t == 0 else f"{t / 15:.0f}초"])
        right = f'<h3>단계가 많은 업그레이드 (자동 분석)</h3>{tbl(rows, "small")}' if len(rows) > 1 else ""
        body = f'<div class="two"><div>{ul(_items(sec), "big")}</div><div>{right}</div></div>' if right else ul(_items(sec), "big")
        self.add("플레이어 성장 구조", body, "mix" if right else "interp", sub="무엇으로 강해지는가", src="03 업그레이드와 기술")

    def economy(self):
        sec = _find(self.sm, "경제")
        s = self.s
        if sec:
            tabs = _tables(sec)
            cols = "".join(f"<div>{tbl(t)}</div>" for t in tabs[:2])
            note = "".join(f'<div class="callout">{inline(p)}</div>' for p in _paras(sec))
            body = f'<div class="two">{cols}</div>{note}'
            kind = "mix"
        else:
            rows = [["트리거", "언제", "무엇이 바뀌나"]]
            for r in s["rewards"][:10]:
                rows.append([f"T{r['trigger']} {r.get('title', '')}", r.get("when", ""), r.get("text", "")])
            body = tbl(rows, "small")
            kind = "auto"
        if s["board_names"]:
            names = ", ".join(f"{k} 점수 = 화면의 '{v}'" for k, v in s["board_names"].items())
            body += f'<div class="foot-note">순위표 이름: {html.escape(names)} (자원·점수 변경 트리거 {len(s["rewards"])}개)</div>'
        self.add("경제 구조", body, kind, sub="들어오는 곳과 나가는 곳", src="05 게임 시스템")

    def enemies(self):
        m, s = self.m, self.s
        cnt = Counter()
        for p in m["computers"]:
            for u in m["placed_summary"].get(str(p), m["placed_summary"].get(p, [])):
                cnt[u["unit"]] += u["count"]
        spawn = Counter()
        for x in s["spawns"]:
            if x["side"] == "컴퓨터" and x["count"] > 0:
                spawn[x["unit"]] += x["count"]
        mx = max(list(cnt.values()) + list(spawn.values()) + [1])

        def bars(c, title):
            rows = "".join(f'<div class="bar"><span class="bl">{inline(u)}</span>'
                           f'<span class="bt"><i style="width:{n / mx * 100:.1f}%"></i></span><span class="bn">{n:,}</span></div>'
                           for u, n in c.most_common(7))
            return f"<h3>{title}</h3>{rows}"

        sec = _find(self.sm, "적 구성", "난이도")
        left = ul(_items(sec), "") if sec else ""
        right = bars(cnt, "처음 배치된 컴퓨터 유닛") + bars(spawn, "이벤트로 나오는 적")
        if left:
            body = f'<div class="two"><div>{left}</div><div>{right}</div></div>'
        else:
            body = right
        self.add("적 구성과 난이도", body, "mix" if left else "auto", src="04·05 문서")

    def coop_rules(self):
        coop = _find(self.sm, "협동")
        rules = _find(self.sm, "규칙")
        if not coop and not rules:
            return
        left = f"<h3>협동 요소</h3>{ul(_items(coop))}" if coop else ""
        right = ""
        if rules and _tables(rules):
            right = f"<h3>규칙 강제·반칙 방지</h3>{tbl(_tables(rules)[0], 'small')}"
        self.add("협동과 규칙", f'<div class="two w37"><div>{left}</div><div>{right}</div></div>', "interp")

    def units(self):
        skip = ("Beacon", "Flag", "Map Revealer", "Start Location", "Mineral Field", "Vespene Geyser")
        us = [u for u in self.m["unit_settings"]
              if not any(k in u["unit"] for k in skip)
              and (u.get("custom_name") or u["hp"] != (u.get("default") or [u["hp"]])[0])]
        us.sort(key=lambda u: -u["hp"])
        us = us[:10]
        if not us:
            return
        mx = max(u["hp"] for u in us) or 1
        rows = []
        for u in us:
            d = u.get("default") or []
            base = f"<s>{d[0]:,}</s> → " if d and d[0] != u["hp"] else ""
            w = u.get("ground_weapon") or u.get("air_weapon") or {}
            dmg = f"{w.get('damage', '')} (+{w.get('upgrade_bonus', 0)})" if w else "-"
            name = html.escape(u.get("custom_name") or u["unit"])
            rows.append(f'<tr><td><b>{name}</b><div class="mut">{html.escape(u["unit"])}</div></td>'
                        f'<td class="hpc"><div class="hpbar"><i style="width:{u["hp"] / mx * 100:.1f}%"></i></div>'
                        f'<span>{base}{u["hp"]:,}</span></td><td>{u["armor"]}</td><td>{dmg}</td>'
                        f'<td>{u["minerals"]:,}</td></tr>')
        body = ('<table class="small units"><thead><tr><th>유닛 (맵에서 붙인 이름)</th><th>체력 (원작 → 맵)</th>'
                '<th>방어</th><th>공격 (+단계당)</th><th>미네랄</th></tr></thead><tbody>'
                + "".join(rows) + "</tbody></table>")
        self.add("유닛 능력치 하이라이트", body, "auto", sub="체력 순 상위 10개 (바뀐 유닛만)", src="02 유닛과 능력치")

    def fun(self):
        sec = _find(self.sm, "재미")
        if not sec:
            return
        good = _after(sec, "재미")
        bad = _after(sec, "약점")
        body = (f'<div class="two"><div class="pane good"><h3>재미 포인트</h3>{ul(good)}</div>'
                f'<div class="pane bad"><h3>약점 (새 게임에서 고칠 곳)</h3>{ul(bad)}</div></div>')
        self.add("재미 포인트와 약점", body, "interp")

    def keep(self):
        sec = _find(self.sm, "가져갈")
        if not sec or not _tables(sec):
            return
        t = _tables(sec)[0]
        head, rows = t[0], t[1:]
        cols = []
        for k, cls in enumerate(["keep", "change", "drop"]):
            if k >= len(head):
                break
            items = [(0, r[k]) for r in rows if k < len(r) and r[k]]
            cols.append(f'<div class="pane {cls}"><h3>{inline(head[k])}</h3>{ul(items)}</div>')
        self.add("새 게임에 가져갈 것 / 바꿀 것 / 버릴 것", f'<div class="three">{"".join(cols)}</div>', "interp")

    def triggers(self):
        m = self.m
        live = [t for t in m["triggers"] if not t.get("empty")]
        cats = Counter(c for t in live for c in t["categories"])
        mx = max(cats.values() or [1])
        rows = "".join(f'<div class="bar"><span class="bl">{CATS.get(c, c)}</span>'
                       f'<span class="bt"><i style="width:{n / mx * 100:.1f}%"></i></span><span class="bn">{n}</span></div>'
                       for c, n in cats.most_common())
        rep = sum(1 for t in live if t.get("repeat"))
        s = self.s
        kpis = "".join([self.kpi(len(live), "트리거"), self.kpi(rep, "반복 트리거", "Preserve Trigger"),
                        self.kpi(len(s["switches"]), "스위치"), self.kpi(len(s["deaths"]), "정수 변수", "Deaths"),
                        self.kpi(s["eud_count"], "EUD")])
        body = (f'<div class="two w64"><div><h3>종류별 트리거 수 (한 트리거가 여러 종류일 수 있음)</h3>{rows}</div>'
                f'<div class="kpis col">{kpis}</div></div>')
        self.add("트리거 구성", body, "auto", src="06 트리거 전체")

    def porting(self):
        rows = [["필요한 시스템", "이 맵에서"]] + [list(x) for x in self.needs]
        left = tbl(rows, "small")
        sec = _find(self.sm, "MakerHub")
        right = f"<h3>MakerHub로 옮길 때</h3>{ul(_items(sec))}" if sec else (
            "<h3>다음 단계</h3>" + ul([(0, "`기획서/00 기획 요약.md`를 채우고 다시 분석하면 해석 슬라이드가 생깁니다."),
                                     (0, "`makerhub/` 초안을 새 프로젝트 `bible/`에 복사합니다."),
                                     (0, "엔진별 대응표와 좌표 변환은 08 문서를 봅니다.")]))
        body = f'<div class="two"><div><h3>엔진으로 옮길 때 만들 것</h3>{left}</div><div>{right}</div></div>'
        body += ('<div class="foot-note">규칙·흐름·숫자 구조만 참고합니다. 스타크래프트의 이름·그림·소리와 '
                 '이 맵의 고유 문구는 새 게임에 그대로 쓰지 않습니다.</div>')
        self.add("엔진 이식과 다음 단계", body, "mix" if sec else "auto", src="08 엔진 이식 가이드")

    # ================================================================ 조립
    def build(self) -> str:
        for fn in (self.cover, self.glance, self.loop, self.timeline, self.mapslide, self.winlose,
                   self.growth, self.economy, self.enemies, self.coop_rules, self.units, self.fun,
                   self.keep, self.triggers, self.porting):
            fn()
        name = self.m["info"]["name"]
        total = len(self.slides)
        parts = []
        for k, (title, body, (blabel, bcls), sub, src) in enumerate(self.slides, 1):
            head = ""
            if title:
                head = (f'<header><div><h2>{html.escape(title)}</h2>'
                        + (f'<div class="sub">{html.escape(sub)}</div>' if sub else "") + "</div>"
                        + (f'<span class="badge {bcls}">{blabel}</span>' if blabel else "") + "</header>")
            foot = (f'<footer><span>{html.escape(name)}</span><span>{html.escape(src)}</span>'
                    f'<span>{k} / {total}</span></footer>') if title else ""
            parts.append(f'<section class="slide{" is-cover" if not title else ""}" data-title="{html.escape(title or name)}">'
                         f'{head}<div class="body">{body}</div>{foot}</section>')
        return PAGE.replace("{{TITLE}}", html.escape(name)).replace("{{SLIDES}}", "\n".join(parts))


def build_deck(model, summary_text=None, png=None, needs=None) -> str:
    return Deck(model, summary_text, png, needs).build()


PAGE = r"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}} — 한눈에 보기</title>
<style>
:root{--ink:#1d2433;--mut:#6b7385;--line:#e3e6ee;--bg:#eef0f5;--paper:#fff;--navy:#1f2a44;--acc:#3d6df2;
--auto:#2f6fd6;--interp:#c77a12;--good:#1f9d6b;--bad:#d24b4b;--soft:#f5f7fb}
*{box-sizing:border-box}html,body{margin:0;height:100%}
body{background:var(--bg);color:var(--ink);font-family:"Pretendard","Noto Sans KR","Malgun Gothic",system-ui,sans-serif;overflow:hidden}
#stage{position:fixed;inset:0;display:flex;align-items:center;justify-content:center}
.slide{width:1280px;height:720px;background:var(--paper);position:absolute;display:none;flex-direction:column;
box-shadow:0 10px 40px rgba(20,30,60,.18);border-radius:6px;overflow:hidden;transform-origin:center}
.slide.on{display:flex}
header{display:flex;align-items:flex-start;justify-content:space-between;padding:34px 56px 14px;border-bottom:3px solid var(--navy)}
h2{margin:0;font-size:34px;letter-spacing:-.5px;color:var(--navy)}
.sub{color:var(--mut);font-size:16px;margin-top:6px}
.badge{font-size:13px;font-weight:700;padding:6px 12px;border-radius:999px;white-space:nowrap;margin-top:6px}
.b-auto{background:#e6efff;color:var(--auto)}.b-interp{background:#fff1dc;color:var(--interp)}
.b-mix{background:linear-gradient(90deg,#fff1dc,#e6efff);color:#7a5a20}
.body{flex:1;padding:22px 56px 10px;font-size:var(--fs,17px);line-height:1.5;overflow:hidden}
footer{display:flex;justify-content:space-between;padding:10px 56px 16px;color:var(--mut);font-size:12px;border-top:1px solid var(--line)}
h3{font-size:1.05em;margin:.2em 0 .5em;color:var(--navy)}
p{margin:.3em 0}
ul{margin:0;padding-left:1.1em}li{margin:.25em 0}li.d1{margin-left:1.2em;font-size:.93em;color:#394256}li.d2{margin-left:2.4em;font-size:.9em}
ul.big li{margin:.45em 0}
code{background:var(--soft);padding:1px 5px;border-radius:4px;font-size:.9em}
.ref{display:inline-block;font-size:.72em;font-weight:700;color:var(--acc);background:#edf2ff;border-radius:4px;padding:0 5px;vertical-align:1px;white-space:nowrap}
table{border-collapse:collapse;width:100%;font-size:.95em}
th{background:var(--navy);color:#fff;text-align:left;font-weight:600;padding:7px 10px;white-space:nowrap}
td{border-bottom:1px solid var(--line);padding:6px 10px;vertical-align:top}
table.small{font-size:.82em}table.small td,table.small th{padding:5px 8px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:32px}
.two.w64{grid-template-columns:3fr 2fr}.two.w37{grid-template-columns:2fr 3fr}.two.map2{grid-template-columns:1fr 1.15fr}
.three{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}
.pane{min-height:300px}
.pane{border-radius:10px;padding:16px 18px;background:var(--soft);border-top:5px solid var(--mut)}
.pane.good,.pane.keep{border-color:var(--good)}.pane.bad,.pane.drop{border-color:var(--bad)}.pane.change{border-color:var(--interp)}
.callout{margin-top:18px;padding:12px 16px;border-left:5px solid var(--interp);background:#fff8ec;border-radius:0 8px 8px 0}
.foot-note{margin-top:12px;color:var(--mut);font-size:.82em}
/* 표지 */
.slide.is-cover{background:linear-gradient(135deg,#1f2a44 0%,#2c3d66 60%,#3d6df2 140%);color:#fff}
.slide.is-cover .body{display:flex;align-items:center;padding:0 90px}
.eyebrow{letter-spacing:4px;font-size:15px;opacity:.75;text-transform:uppercase}
.ctitle{font-size:64px;margin:14px 0 10px;line-height:1.1;letter-spacing:-1px}
.cmeta{font-size:20px;opacity:.85}
.tags{margin-top:34px;display:flex;flex-wrap:wrap;gap:10px}
.tag{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.3);padding:7px 14px;border-radius:999px;font-size:15px}
.cfoot{margin-top:60px;font-size:13px;opacity:.65}.cfoot code{background:rgba(255,255,255,.12);color:#fff}
/* 숫자 */
.lead{font-size:1.25em;line-height:1.6;padding:6px 0 18px;border-bottom:1px solid var(--line)}
.lead ul{font-size:.8em}
.kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:14px;margin-top:22px}
.kpis.col{grid-template-columns:1fr 1fr;align-content:start;margin-top:0}
.kpi{background:var(--soft);border-radius:10px;padding:16px 14px}
.kn{font-size:34px;font-weight:800;color:var(--navy);letter-spacing:-1px}
.kl{color:var(--mut);font-size:14px}.kx{color:var(--mut);font-size:11px}
.sigh{margin-top:22px}.sigs{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.sig{border:1px solid var(--line);border-radius:8px;padding:8px 12px;font-size:.82em}.sig b{display:block;color:var(--navy)}.sig span{color:var(--mut)}
/* 루프 */
.loop{display:flex;align-items:stretch;gap:8px;margin-top:12px}
.step{flex:1;background:var(--soft);border-radius:12px;padding:16px;border-top:5px solid var(--acc);position:relative}
.sn{width:34px;height:34px;border-radius:50%;background:var(--acc);color:#fff;font-weight:800;display:flex;align-items:center;justify-content:center;margin-bottom:10px}
.st{font-weight:600}.sr{margin-top:8px;color:#394256;font-size:.92em}
.arrow{align-self:center;color:var(--acc);font-size:22px}
.back{text-align:center;margin-top:12px;color:var(--acc);font-weight:700;border:2px dashed #c9d6fb;border-radius:999px;padding:6px}
/* 타임라인 */
.timeline{position:relative;padding-left:6px}
.tl{display:grid;grid-template-columns:34px 120px 1fr 120px;gap:12px;align-items:start;padding:5px 0;border-bottom:1px dashed var(--line);font-size:.86em}
.tlb{width:28px;height:28px;border-radius:50%;background:var(--navy);color:#fff;font-weight:700;display:flex;align-items:center;justify-content:center;font-size:.9em}
.tl:last-child .tlb{background:var(--good)}
.tln{font-weight:700;color:var(--navy)}.tlr{text-align:right}
/* 맵 */
.mapbox{position:relative;width:min(100%,470px);margin:0 auto;border-radius:8px;overflow:hidden;background:#222}
.mapbox img{width:100%;height:100%;display:block;image-rendering:pixelated}
.pin{position:absolute;transform:translate(-50%,-50%);background:#fff;color:var(--navy);font-size:11px;font-weight:800;padding:1px 5px;border-radius:4px;box-shadow:0 1px 4px rgba(0,0,0,.5)}
.legend{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:12px;color:var(--mut);margin-top:8px}
.lg{display:inline-flex;align-items:center;gap:5px}.lg i{width:14px;height:10px;border:2px solid;display:inline-block}
.lg i.dot{width:9px;height:9px;border:0;border-radius:50%}
/* 카드 */
.card{border:1px solid var(--line);border-left:6px solid var(--mut);border-radius:8px;padding:10px 14px;margin-bottom:10px;font-size:.9em}
.card.win{border-left-color:var(--good)}.card.lose{border-left-color:var(--bad)}
.ch{font-weight:700;margin-bottom:4px}.who{font-weight:400;color:var(--mut);font-size:.85em}
.cw b{color:var(--mut);font-weight:600;margin-right:6px}
/* 막대 */
.bar{display:grid;grid-template-columns:minmax(150px,42%) 1fr 56px;gap:10px;align-items:center;font-size:.82em;margin:5px 0}
.bl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bt{background:var(--soft);border-radius:4px;height:14px;overflow:hidden}.bt i{display:block;height:100%;background:var(--acc);border-radius:4px}
.bn{text-align:right;font-variant-numeric:tabular-nums;font-weight:700}
.units .mut{color:var(--mut);font-size:.85em}.hpc{min-width:240px}
.hpbar{background:var(--soft);height:8px;border-radius:4px;overflow:hidden;margin-bottom:3px}.hpbar i{display:block;height:100%;background:var(--bad)}
.hpc s{color:var(--mut)}
/* 조작 */
#ui{position:fixed;bottom:14px;right:18px;display:flex;gap:6px;align-items:center;font-size:13px;color:var(--mut);z-index:5}
#ui button{border:1px solid var(--line);background:#fff;border-radius:6px;padding:6px 11px;cursor:pointer;font:inherit;color:var(--ink)}
#bar{position:fixed;top:0;left:0;height:3px;background:var(--acc);transition:width .2s;z-index:5}
/* 전체 보기 */
body.grid{overflow:auto}
body.grid #stage{position:static;display:grid;grid-template-columns:repeat(auto-fill,minmax(400px,1fr));gap:22px;padding:24px}
body.grid .slide{display:flex;position:relative;transform:none!important;zoom:.32;cursor:pointer}
body.grid #ui .nav{display:none}
@media print{
 @page{size:1280px 720px;margin:0}
 body{overflow:visible;background:#fff}#ui,#bar{display:none}
 #stage{position:static;display:block}
 .slide{display:flex!important;position:relative;transform:none!important;zoom:1!important;box-shadow:none;border-radius:0;break-after:page}
}
</style></head>
<body>
<div id="bar"></div>
<div id="stage">
{{SLIDES}}
</div>
<div id="ui"><button class="nav" id="prev" title="이전 (←)">◀</button><span class="nav" id="num"></span>
<button class="nav" id="next" title="다음 (→)">▶</button><button id="grid" title="전체 보기 (G)">전체 보기</button></div>
<script>
(function(){
 var S=[].slice.call(document.querySelectorAll('.slide')),i=0;
 function fit(s){ // 글이 넘치면 글자를 줄인다
  var b=s.querySelector('.body');if(!b)return;var f=21;b.style.setProperty('--fs',f+'px');
  while(b.scrollHeight>b.clientHeight+2&&f>11){f-=.5;b.style.setProperty('--fs',f+'px');}
 }
 function scale(){var k=Math.min(innerWidth/1320,innerHeight/760);S.forEach(function(s){s.style.transform=document.body.classList.contains('grid')?'':'scale('+k+')';});}
 function show(n){i=Math.max(0,Math.min(S.length-1,n));S.forEach(function(s,k){s.classList.toggle('on',k===i);});
  fit(S[i]);document.getElementById('num').textContent=(i+1)+' / '+S.length;
  document.getElementById('bar').style.width=((i+1)/S.length*100)+'%';
  try{history.replaceState(null,'','#'+(i+1));}catch(e){}}
 function grid(on){document.body.classList.toggle('grid',on);S.forEach(function(s){s.style.display=on?'flex':'';fit(s);});scale();if(!on)show(i);}
 document.getElementById('prev').onclick=function(){show(i-1)};
 document.getElementById('next').onclick=function(){show(i+1)};
 document.getElementById('grid').onclick=function(){grid(!document.body.classList.contains('grid'))};
 S.forEach(function(s,k){s.addEventListener('click',function(){if(document.body.classList.contains('grid')){i=k;grid(false);}});});
 addEventListener('keydown',function(e){
  if(e.key==='g'||e.key==='G'){grid(!document.body.classList.contains('grid'));return;}
  if(document.body.classList.contains('grid'))return;
  if(['ArrowRight','PageDown',' ','Enter'].indexOf(e.key)>=0){e.preventDefault();show(i+1);}
  else if(['ArrowLeft','PageUp','Backspace'].indexOf(e.key)>=0){e.preventDefault();show(i-1);}
  else if(e.key==='Home')show(0);else if(e.key==='End')show(S.length-1);});
 addEventListener('resize',scale);
 addEventListener('hashchange',function(){var n=parseInt(location.hash.slice(1),10);if(!isNaN(n)&&n-1!==i)show(n-1);});
 S.forEach(function(s){s.classList.add('on');fit(s);s.classList.remove('on');});
 var h=parseInt(location.hash.slice(1),10);scale();show(isNaN(h)?0:h-1);
})();
</script>
</body></html>
"""
