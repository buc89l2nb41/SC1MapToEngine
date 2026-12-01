"""맵 배치도 그리기 (외부 라이브러리 없음).

스타1 타일 그래픽은 게임 설치 파일에 있어서 맵만으로는 진짜 지형 그림을 못 그립니다.
대신 타일 그룹 번호마다 색을 정해 '지형 구역'이 보이게 하고, 그 위에 로케이션과 유닛을 올립니다.
"""
from __future__ import annotations

import base64
import struct
import zlib

OWNER_COLORS = {1: "#f44336", 2: "#2196f3", 3: "#26a69a", 4: "#8e24aa", 5: "#ff9800",
                6: "#795548", 7: "#eeeeee", 8: "#fdd835", 12: "#90a4ae"}


_BASE = [(96, 112, 72), (70, 96, 60), (120, 104, 80), (64, 84, 112), (110, 90, 110),
         (130, 120, 70), (80, 110, 110), (100, 80, 60), (90, 120, 80), (110, 110, 120),
         (70, 70, 100), (120, 90, 80), (90, 100, 60), (100, 120, 130), (80, 90, 80), (120, 120, 100)]


def _group_color(g: int):
    """타일 그룹 → 색. 그룹은 2개씩 짝(왼쪽/오른쪽 반)이라 g//2로 묶음.
    - 0~31: 기본 지형(같은 색 = 같은 바닥)
    - 32~1023: 지형 경계·언덕·절벽 (회색)
    - 1024~: 장식물 타일 (어두운 회색)
    """
    if g >= 1024:
        return (45, 45, 50)
    if g >= 32:
        return (78, 78, 84)
    return _BASE[(g // 2) % len(_BASE)]


ROLE_COLORS = {"적 생성 지점": "#ff5252", "플레이어 유닛 생성 지점": "#40c4ff", "회복 범위": "#69f0ae",
               "순간이동 출발": "#e040fb", "순간이동 도착": "#e040fb", "AI 공격·이동 목표": "#ffab40"}


def _rgb(hexc):
    return tuple(int(hexc[i:i + 2], 16) for i in (1, 3, 5))


def _canvas(tiles, w, h, scale):
    W, H = w * scale, h * scale
    buf = bytearray(W * H * 3)
    for y in range(h):
        for x in range(w):
            c = bytes(_group_color(tiles[y * w + x] >> 4)) * scale
            for dy in range(scale):
                o = ((y * scale + dy) * W + x * scale) * 3
                buf[o:o + 3 * scale] = c
    return buf, W, H


def _png(buf, W, H) -> bytes:
    raw = b"".join(b"\0" + bytes(buf[y * W * 3:(y + 1) * W * 3]) for y in range(H))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def terrain_png(tiles, w, h, scale=4) -> bytes:
    buf, W, H = _canvas(tiles, w, h, scale)
    return _png(buf, W, H)


def layout_png(model, scale=6) -> bytes:
    """SVG를 못 여는 곳을 위한 그림 (글자 없음)."""
    info = model["info"]
    buf, W, H = _canvas(model["tiles"], info["width"], info["height"], scale)
    k = scale / 32.0

    def put(x, y, c):
        if 0 <= x < W and 0 <= y < H:
            o = (y * W + x) * 3
            buf[o:o + 3] = bytes(c)

    for l in model["locations"]:
        if l["index"] == 64:
            continue
        col = _rgb(next((ROLE_COLORS[r] for r in l["roles"] if r in ROLE_COLORS), "#ffffff"))
        x0, y0 = int(min(l["left"], l["right"]) * k), int(min(l["top"], l["bottom"]) * k)
        x1, y1 = int(max(l["left"], l["right"]) * k), int(max(l["top"], l["bottom"]) * k)
        for x in range(x0, x1 + 1):
            put(x, y0, col); put(x, y1, col)
        for y in range(y0, y1 + 1):
            put(x0, y, col); put(x1, y, col)
    for u in model["placed_units"]:
        c = _rgb(OWNER_COLORS.get(u["owner"], "#bbbbbb"))
        cx, cy = int(u["x"] * k), int(u["y"] * k)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                put(cx + dx, cy + dy, c)
    return _png(buf, W, H)


def layout_svg(model, png: bytes, scale=4) -> str:
    info = model["info"]
    W, H = info["width"] * scale, info["height"] * scale
    k = scale / 32.0  # 픽셀 → 그림 좌표
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H + 40}" width="{W}" height="{H + 40}" '
           f'font-family="sans-serif">',
           f'<rect width="{W}" height="{H + 40}" fill="#111"/>',
           f'<image href="data:image/png;base64,{base64.b64encode(png).decode()}" width="{W}" height="{H}" opacity="0.55"/>']
    for u in model["placed_units"]:
        c = OWNER_COLORS.get(u["owner"], "#bbb")
        out.append(f'<circle cx="{u["x"] * k:.1f}" cy="{u["y"] * k:.1f}" r="1.6" fill="{c}"/>')
    role_color = ROLE_COLORS
    for l in model["locations"]:
        if l["index"] == 64:
            continue
        roles = list(l["roles"])
        col = next((role_color[r] for r in roles if r in role_color), "#ffffff")
        x, y = min(l["left"], l["right"]) * k, min(l["top"], l["bottom"]) * k
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(l["width"] * k, 2):.1f}" '
                   f'height="{max(l["height"] * k, 2):.1f}" fill="{col}" fill-opacity="0.12" stroke="{col}" stroke-width="1"/>')
        out.append(f'<text x="{x + 1:.1f}" y="{y + 8:.1f}" font-size="8" fill="{col}">L{l["index"]}</text>')
    # 범례
    ly = H + 14
    items = [("사람 유닛 생성", "#40c4ff"), ("적 생성", "#ff5252"), ("회복", "#69f0ae"),
             ("순간이동", "#e040fb"), ("AI 목표", "#ffab40"), ("기타", "#ffffff")]
    x = 6
    for name, col in items:
        out.append(f'<rect x="{x}" y="{ly - 8}" width="10" height="10" fill="{col}"/>'
                   f'<text x="{x + 14}" y="{ly + 1}" font-size="10" fill="#ddd">{name}</text>')
        x += 14 + len(name) * 10 + 10
    out.append(f'<text x="6" y="{ly + 20}" font-size="9" fill="#999">점 = 배치 유닛 (색 = 플레이어). '
               f'배경: 색 = 바닥 종류, 회색 = 경계·절벽, 어두운 회색 = 장식 (실제 지형 그림 아님)</text>')
    out.append("</svg>")
    return "\n".join(out)
