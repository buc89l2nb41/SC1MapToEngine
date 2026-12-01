"""스타1 맵(.scm/.scx)용 최소 MPQ 리더.

외부 라이브러리 없이 동작합니다. 지원 범위:
- MPQ v0 헤더 (스타1/브루드워 맵)
- 해시/블록 테이블 복호화, 파일 키 복호화 (FIX_KEY 포함)
- 압축: PKWARE implode(0x08), zlib(0x02), bzip2(0x10)
- 리스트파일이 없어도 이름으로 직접 찾기 (staredit\\scenario.chk)

맵 보호 기법 중 일부(가짜 블록, 잘못된 크기 값 등)는 관대하게 처리하지만,
목적은 분석이지 보호 해제가 아닙니다.
"""
from __future__ import annotations

import bz2
import struct
import zlib

# ---------------------------------------------------------------- 암호 테이블
_CRYPT = [0] * 0x500


def _init_crypt() -> None:
    seed = 0x00100001
    for i in range(0x100):
        idx = i
        for _ in range(5):
            seed = (seed * 125 + 3) % 0x2AAAAB
            t1 = (seed & 0xFFFF) << 16
            seed = (seed * 125 + 3) % 0x2AAAAB
            t2 = seed & 0xFFFF
            _CRYPT[idx] = t1 | t2
            idx += 0x100


_init_crypt()

HASH_OFFSET, HASH_A, HASH_B, HASH_KEY = 0, 1, 2, 3


def hash_string(s: str, kind: int) -> int:
    seed1, seed2 = 0x7FED7FED, 0xEEEEEEEE
    for ch in s.upper().encode("latin-1"):
        seed1 = (_CRYPT[(kind << 8) + ch] ^ (seed1 + seed2)) & 0xFFFFFFFF
        seed2 = (ch + seed1 + seed2 + (seed2 << 5) + 3) & 0xFFFFFFFF
    return seed1


def decrypt(data: bytes, key: int) -> bytes:
    n = len(data) // 4
    words = struct.unpack(f"<{n}I", data[: n * 4])
    out = []
    seed = 0xEEEEEEEE
    for w in words:
        seed = (seed + _CRYPT[0x400 + (key & 0xFF)]) & 0xFFFFFFFF
        v = (w ^ (key + seed)) & 0xFFFFFFFF
        out.append(v)
        key = (((~key << 0x15) + 0x11111111) | (key >> 0x0B)) & 0xFFFFFFFF
        seed = (v + seed + (seed << 5) + 3) & 0xFFFFFFFF
    return struct.pack(f"<{n}I", *out) + data[n * 4:]


# ---------------------------------------------------------------- PKWARE explode
# Mark Adler의 blast.c를 파이썬으로 옮긴 것
class _Bits:
    def __init__(self, data: bytes):
        self.data, self.pos, self.buf, self.cnt = data, 0, 0, 0

    def bits(self, need: int) -> int:
        val, cnt = self.buf, self.cnt
        while cnt < need:
            if self.pos >= len(self.data):
                raise EOFError("implode 데이터가 일찍 끝남")
            val |= self.data[self.pos] << cnt
            self.pos += 1
            cnt += 8
        self.buf = val >> need
        self.cnt = cnt - need
        return val & ((1 << need) - 1)


class _Huff:
    def __init__(self, rep: list[int]):
        lengths = []
        for r in rep:
            lengths += [(r & 15)] * ((r >> 4) + 1)
        self.count = [0] * 14
        for l in lengths:
            self.count[l] += 1
        offs = [0] * 14
        for l in range(1, 13):
            offs[l + 1] = offs[l] + self.count[l]
        self.symbol = [0] * len(lengths)
        for sym, l in enumerate(lengths):
            if l:
                self.symbol[offs[l]] = sym
                offs[l] += 1

    def decode(self, s: _Bits) -> int:
        code = first = index = 0
        for l in range(1, 14):
            code |= s.bits(1) ^ 1
            c = self.count[l]
            if code < first + c:
                return self.symbol[index + (code - first)]
            index += c
            first += c
            first <<= 1
            code <<= 1
        raise ValueError("implode 허프만 코드 오류")


_LITLEN = [11, 124, 8, 7, 28, 7, 188, 13, 76, 4, 10, 8, 12, 10, 12, 10, 8, 23, 8,
           9, 7, 6, 7, 8, 7, 6, 55, 8, 23, 24, 12, 11, 7, 9, 11, 12, 6, 7, 22, 5,
           7, 24, 6, 11, 9, 6, 7, 22, 7, 11, 38, 7, 9, 8, 25, 11, 8, 11, 9, 12,
           8, 12, 5, 38, 5, 38, 5, 11, 7, 5, 6, 21, 6, 10, 53, 8, 7, 24, 10, 27,
           44, 253, 253, 253, 252, 252, 252, 13, 12, 45, 12, 45, 12, 61, 12, 45,
           44, 173]
_LENLEN = [2, 35, 36, 53, 38, 23]
_DISTLEN = [2, 20, 53, 230, 247, 151, 248]
_BASE = [3, 2, 4, 5, 6, 7, 8, 9, 10, 12, 16, 24, 40, 72, 136, 264]
_EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8]
_H_LIT, _H_LEN, _H_DIST = _Huff(_LITLEN), _Huff(_LENLEN), _Huff(_DISTLEN)


def explode(data: bytes) -> bytes:
    s = _Bits(data)
    lit = s.bits(8)
    dict_bits = s.bits(8)
    if lit > 1 or dict_bits < 4 or dict_bits > 6:
        raise ValueError("implode 헤더 오류")
    out = bytearray()
    while True:
        if s.bits(1):
            sym = _H_LEN.decode(s)
            length = _BASE[sym] + s.bits(_EXTRA[sym])
            if length == 519:
                break
            sym = 2 if length == 2 else dict_bits
            dist = (_H_DIST.decode(s) << sym) + s.bits(sym) + 1
            if dist > len(out):
                raise ValueError("implode 거리 오류")
            start = len(out) - dist
            for i in range(length):
                out.append(out[start + i])
        else:
            out.append(_H_LIT.decode(s) if lit else s.bits(8))
    return bytes(out)


# ---------------------------------------------------------------- MPQ
FILE_IMPLODE = 0x00000100
FILE_COMPRESS = 0x00000200
FILE_ENCRYPTED = 0x00010000
FILE_FIX_KEY = 0x00020000
FILE_SINGLE_UNIT = 0x01000000
FILE_EXISTS = 0x80000000


def _decompress_multi(data: bytes) -> bytes:
    """FILE_COMPRESS 섹터: 첫 바이트가 압축 방식 비트마스크."""
    mask, body = data[0], data[1:]
    if mask & 0x10:
        body = bz2.decompress(body)
    if mask & 0x08:
        body = explode(body)
    if mask & 0x02:
        body = zlib.decompress(body)
    if mask & 0xC1:
        raise NotImplementedError(f"지원하지 않는 압축 방식 0x{mask:02X} (Huffman/ADPCM은 소리 파일용)")
    return body


class MPQ:
    def __init__(self, path: str):
        with open(path, "rb") as f:
            self.raw = f.read()
        self.base = self._find_header()
        (_magic, _hsize, _asize, _ver, shift, ht_pos, bt_pos, ht_n, bt_n) = struct.unpack(
            "<4sIIHHIIII", self.raw[self.base:self.base + 32])
        self.sector_size = 512 << shift
        ht = self._read_table(ht_pos, ht_n, "(hash table)")
        bt = self._read_table(bt_pos, bt_n, "(block table)")
        self.hashes = [struct.unpack_from("<IIHHI", ht, i * 16) for i in range(ht_n)]
        self.blocks = [struct.unpack_from("<IIII", bt, i * 16) for i in range(bt_n)]

    def _find_header(self) -> int:
        pos = 0
        while pos < len(self.raw):
            if self.raw[pos:pos + 4] == b"MPQ\x1a":
                return pos
            pos += 512
        raise ValueError("MPQ 헤더를 찾지 못했습니다")

    def _read_table(self, pos: int, count: int, name: str) -> bytes:
        start = self.base + pos
        data = self.raw[start:start + count * 16]
        data = data + b"\0" * (count * 16 - len(data))  # 잘린 테이블은 0으로 채움
        return decrypt(data, hash_string(name, HASH_KEY))

    def find(self, name: str):
        n = len(self.hashes)
        a, b = hash_string(name, HASH_A), hash_string(name, HASH_B)
        i = hash_string(name, HASH_OFFSET) % n
        for _ in range(n):
            ha, hb, _locale, _plat, bi = self.hashes[i]
            if bi == 0xFFFFFFFF:
                return None
            if ha == a and hb == b and bi < len(self.blocks):
                return bi
            i = (i + 1) % n
        return None

    def has(self, name: str) -> bool:
        return self.find(name) is not None

    def read(self, name: str) -> bytes:
        bi = self.find(name)
        if bi is None:
            raise FileNotFoundError(name)
        pos, csize, fsize, flags = self.blocks[bi]
        start = self.base + pos
        key = 0
        if flags & FILE_ENCRYPTED:
            key = hash_string(name.replace("/", "\\").split("\\")[-1], HASH_KEY)
            if flags & FILE_FIX_KEY:
                key = ((key + pos) ^ fsize) & 0xFFFFFFFF
        compressed = flags & (FILE_IMPLODE | FILE_COMPRESS)

        if flags & FILE_SINGLE_UNIT or not compressed:
            data = self.raw[start:start + csize]
            if flags & FILE_ENCRYPTED:
                data = decrypt(data, key)
            if compressed and csize < fsize:
                data = explode(data) if flags & FILE_IMPLODE else _decompress_multi(data)
            return data[:fsize]

        n_sec = (fsize + self.sector_size - 1) // self.sector_size
        table = self.raw[start:start + (n_sec + 1) * 4]
        if flags & FILE_ENCRYPTED:
            table = decrypt(table, (key - 1) & 0xFFFFFFFF)
        offs = struct.unpack(f"<{n_sec + 1}I", table)
        out = bytearray()
        for s in range(n_sec):
            chunk = self.raw[start + offs[s]:start + offs[s + 1]]
            if flags & FILE_ENCRYPTED:
                chunk = decrypt(chunk, (key + s) & 0xFFFFFFFF)
            want = min(self.sector_size, fsize - s * self.sector_size)
            if len(chunk) < want:
                chunk = explode(chunk) if flags & FILE_IMPLODE else _decompress_multi(chunk)
            out += chunk[:want]
        return bytes(out[:fsize])
