"""브라우저 앱:  python -m sc1map.app  [--port 8765] [--no-browser]

이 PC 안에서만 열리는 작은 웹 서버 (표준 라이브러리만 사용).
맵 파일을 끌어다 놓으면 분석하고, 결과를 탭(개요·맵·트리거·유닛·문서·발표 자료)으로 보여 주고,
오른쪽 질문창에서 맵에 대해 물어볼 수 있습니다.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sys
import threading
import time
import traceback
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import query as Q

HERE = Path(__file__).resolve().parent
PAGE = HERE / "app.html"
MAX_UPLOAD = 64 * 1024 * 1024
JOBS: dict[str, dict] = {}
STAGES = ["파일 저장", "맵 파일 열기 · 트리거 해석", "기획서 · 그림 · 발표 자료 쓰기", "완료"]


# ---------------------------------------------------------------- 분석 작업
def _run_job(job: dict, path: Path):
    def stage(n):
        job["stage"] = n
        job["times"].append(round(time.time() - job["t0"], 2))

    try:
        from .analyze import analyze
        from .report import Report
        stage(1)
        m = analyze(str(path))
        job["summary"] = {"name": m["info"]["name"],
                          "triggers": sum(1 for t in m["triggers"] if not t.get("empty")),
                          "units": len(m["placed_units"]), "locations": len(m["locations"])}
        stage(2)
        out = Q.OUT_DIR / Q._slug(path.stem)
        Report(m).write(str(out))
        job["slug"] = out.name
        stage(3)
        job["done"] = True
    except Exception as e:  # 화면에 이유를 보여 준다
        traceback.print_exc()
        job["error"] = f"{type(e).__name__}: {e}"
        job["done"] = True


def start_job(path: Path) -> str:
    jid = uuid.uuid4().hex[:10]
    job = {"id": jid, "file": path.name, "stage": 0, "stages": STAGES, "done": False, "error": None,
           "slug": None, "t0": time.time(), "times": [0]}
    JOBS[jid] = job
    threading.Thread(target=_run_job, args=(job, path), daemon=True).start()
    return jid


def _safe_name(name: str) -> str:
    name = os.path.basename(unquote(name)).strip()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    if not re.search(r"\.sc[mx]$", name, re.I):
        raise Q.QueryError("스타1 맵 파일(.scm / .scx)만 올릴 수 있습니다.")
    return name


def _out_dir(slug: str) -> Path:
    p = (Q.OUT_DIR / slug).resolve()
    if p.parent != Q.OUT_DIR.resolve() or not (p / "data" / "model.json").exists():
        raise Q.QueryError("분석 결과가 없습니다.")
    return p


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "SC1MapToEngine"

    def log_message(self, fmt, *args):  # 조용히
        pass

    # -- 공통
    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost", "[::1]")

    def _send(self, code, body: bytes, ctype="application/json; charset=utf-8", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"))

    def _err(self, msg, code=400):
        self._json({"error": msg}, code)

    # -- GET
    def do_GET(self):
        if not self._host_ok():
            return self._err("forbidden", 403)
        u = urlparse(self.path)
        qs = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/index.html"):
                return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if u.path == "/api/maps":
                _, data = Q.list_maps()
                return self._json(data)
            if u.path.startswith("/api/job/"):
                job = JOBS.get(u.path.rsplit("/", 1)[-1])
                if not job:
                    return self._err("작업이 없습니다.", 404)
                return self._json({k: v for k, v in job.items() if k != "t0"})
            if u.path == "/api/model":
                out = _out_dir(qs.get("map", ""))
                return self._send(200, (out / "data" / "model.json").read_bytes())
            if u.path == "/api/ask":
                out = _out_dir(qs.get("map", ""))
                text, data = Q.ask(out.name, qs.get("q", ""))
                return self._json({"text": text, **data})
            if u.path == "/api/doc":
                out = _out_dir(qs.get("map", ""))
                text, data = Q.read_doc(out.name, qs.get("doc", "00"))
                return self._json({"text": text, **data})
            if u.path.startswith("/out/"):
                rest = unquote(u.path[5:])
                slug, _, rel = rest.partition("/")
                base = _out_dir(slug)
                f = (base / rel).resolve()
                if base not in f.parents or not f.is_file():
                    return self._err("파일이 없습니다.", 404)
                ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
                if ctype.startswith("text/") or ctype in ("image/svg+xml",):
                    ctype += "; charset=utf-8"
                return self._send(200, f.read_bytes(), ctype)
            return self._err("없는 주소입니다.", 404)
        except Q.QueryError as e:
            return self._err(str(e))
        except Exception as e:
            traceback.print_exc()
            return self._err(f"{type(e).__name__}: {e}", 500)

    do_HEAD = do_GET

    # -- POST
    def do_POST(self):
        if not self._host_ok():
            return self._err("forbidden", 403)
        origin = self.headers.get("Origin")
        if origin and urlparse(origin).hostname not in ("127.0.0.1", "localhost", "::1"):
            return self._err("forbidden", 403)
        u = urlparse(self.path)
        qs = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/api/upload":
                name = _safe_name(qs.get("name", ""))
                size = int(self.headers.get("Content-Length") or 0)
                if not 0 < size <= MAX_UPLOAD:
                    raise Q.QueryError("파일 크기가 0이거나 너무 큽니다 (64MB까지).")
                data = self.rfile.read(size)
                Q.MAPS_DIR.mkdir(parents=True, exist_ok=True)
                path = Q.MAPS_DIR / name
                path.write_bytes(data)
                return self._json({"job": start_job(path)})
            if u.path == "/api/analyze":
                name = _safe_name(qs.get("file", ""))
                path = Q.MAPS_DIR / name
                if not path.exists():
                    raise Q.QueryError("maps 폴더에 그 파일이 없습니다.")
                return self._json({"job": start_job(path)})
            if u.path == "/api/open":
                out = _out_dir(qs.get("map", ""))
                target = out / "기획서"
                if hasattr(os, "startfile"):
                    os.startfile(str(target))  # type: ignore[attr-defined]
                return self._json({"ok": True, "path": str(target)})
            return self._err("없는 주소입니다.", 404)
        except Q.QueryError as e:
            return self._err(str(e))
        except Exception as e:
            traceback.print_exc()
            return self._err(f"{type(e).__name__}: {e}", 500)


class Server(ThreadingHTTPServer):
    # Windows에서 SO_REUSEADDR는 이미 쓰는 포트에 겹쳐 붙어 버리므로 끈다
    allow_reuse_address = os.name != "nt"
    daemon_threads = True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="sc1map.app", description="SC1MapToEngine 브라우저 앱")
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args(argv)
    srv = None
    for port in range(args.port, args.port + 20):  # 쓰는 중이면 다음 번호
        try:
            srv = Server(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    if not srv:
        print(f"{args.port}~{args.port + 19} 포트가 모두 쓰는 중입니다. --port로 다른 번호를 주세요.")
        return 1
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"SC1MapToEngine 앱: {url}  (끄려면 Ctrl+C)", flush=True)
    print(f"맵 폴더: {Q.MAPS_DIR}\n결과 폴더: {Q.OUT_DIR}", flush=True)
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
