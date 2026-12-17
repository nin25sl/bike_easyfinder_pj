"""Ephemeral, loopback-only route inspection; never write provider geometry to disk."""
from __future__ import annotations

import html
import math
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import RLock, Timer
from urllib.parse import urlsplit

TTL_SECONDS = 15 * 60


class ExpiringViews(dict):
    """Expire geometry even while subsequent API calls/benchmarks are running."""

    def __init__(self):
        super().__init__()
        self._timers = {}
        self._lock = RLock()

    def __setitem__(self, key, value):
        with self._lock:
            if key in self._timers:
                self._timers.pop(key).cancel()
            super().__setitem__(key, value)
            timer = Timer(max(0, value["expires_at"] - time.monotonic()), self._expire, (key,))
            timer.daemon = True
            self._timers[key] = timer
            timer.start()

    def _expire(self, key):
        with self._lock:
            self.pop(key, None)
            self._timers.pop(key, None)

    def clear(self):
        with self._lock:
            for timer in self._timers.values():
                timer.cancel()
            self._timers.clear()
            super().clear()


def extract_view(body: dict, metadata: dict, *, clock=time.monotonic) -> dict:
    route = body["routes"][0]
    points, instructions = [], []
    for index in route["stepIndexes"]:
        if type(index) is not int or index < 0:
            raise ValueError("invalid step reference")
        step = body["steps"][index]
        path_index = step["stepPathIndex"]
        if type(path_index) is not int or path_index < 0:
            raise ValueError("invalid path reference")
        path = body["stepPaths"][path_index]
        if not isinstance(path, list):
            raise ValueError("invalid path")
        for point in path:
            lat, lng = point["latitude"], point["longitude"]
            if (type(lat) not in (int, float) or type(lng) not in (int, float)
                or not math.isfinite(lat) or not math.isfinite(lng)
                or not -90 <= lat <= 90 or not -180 <= lng <= 180):
                raise ValueError("invalid path location")
            if not points or points[-1] != (lat, lng):
                points.append((lat, lng))
        instruction = step.get("instructions", "")
        if not isinstance(instruction, str):
            raise ValueError("invalid instruction")
        if instruction:
            instructions.append(instruction)
    if len(points) < 2 or not isinstance(route.get("name", ""), str):
        raise ValueError("insufficient geometry")
    return {"metadata": dict(metadata), "name": route.get("name", ""),
            "seconds": route["durationSeconds"], "meters": route["distanceMeters"],
            "has_tolls": route.get("hasTolls"), "points": points, "instructions": instructions,
            "expires_at": clock() + TTL_SECONDS}


def prune_views(views: dict, now: float) -> None:
    for key, value in list(views.items()):
        if value["expires_at"] <= now:
            views.pop(key, None)


def render_view(view: dict) -> str:
    esc = lambda value: html.escape(str(value), quote=True)
    points = view["points"]
    latitude = sum(p[0] for p in points) / len(points)
    xy = [(lng * math.cos(math.radians(latitude)), -lat) for lat, lng in points]
    xmin, xmax = min(p[0] for p in xy), max(p[0] for p in xy)
    ymin, ymax = min(p[1] for p in xy), max(p[1] for p in xy)
    scale = min(700 / max(xmax - xmin, 1e-9), 440 / max(ymax - ymin, 1e-9))
    projected = [(30 + (x - xmin) * scale, 30 + (y - ymin) * scale) for x, y in xy]
    line = " ".join(f"{x:.2f},{y:.2f}" for x, y in projected)
    metadata = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in view["metadata"].items())
    instructions = "".join(f"<li>{esc(s)}</li>" for s in view["instructions"])
    start, end = projected[0], projected[-1]
    return f'''<article><h2>{esc(view['metadata']['route_id'])}: {esc(view['name'])}</h2>
<p>{esc(view['seconds'])} 秒 / {esc(view['meters'])} m / hasTolls: {esc(view['has_tolls'])}</p>
<dl>{metadata}</dl><svg viewBox="0 0 760 500" role="img" aria-label="APIが返した経路線。背景地図なし">
<polyline points="{line}" fill="none" stroke="#2255aa" stroke-width="3"/>
<circle cx="{start[0]:.2f}" cy="{start[1]:.2f}" r="6" fill="green"/>
<circle cx="{end[0]:.2f}" cy="{end[1]:.2f}" r="6" fill="red"/></svg>
<p>緑: 出発 / 赤: 到着。北が上。背景地図はありません。</p><ol>{instructions}</ol></article>'''


def render_page(views: dict) -> bytes:
    body = "".join(render_view(v) for v in list(views.values()))
    return ('''<!doctype html><html lang="ja"><meta charset="utf-8"><title>Apple Maps PoC 経路確認</title>
<style>body{font-family:system-ui;max-width:960px;margin:2em auto;padding:1em}svg{width:100%;max-height:500px;background:#f5f7fa}article{border-top:1px solid #ccc;margin:2em 0}dd{overflow-wrap:anywhere}dt{font-weight:bold}</style>
<h1>Apple Maps API経路の目視確認</h1><p>出典: Apple Maps。取得後15分で表示を終了します。
比較に使用したWeb版またはアプリを同じ出発日時に設定して照合してください。
Server APIのTolls指定は有料道路回避であり、Web版・アプリの高速道路回避とは異なります。
アプリの再検索は、このAPI応答の証跡を置き換えません。
確認記録にはrun_idとobservation_idを使用してください。</p>''' + body + '</html>').encode()


def make_server(views: dict, *, clock=time.monotonic, access_key: str | None = None) -> tuple[ThreadingHTTPServer, str]:
    key = access_key or secrets.token_urlsafe(24)
    path = "/" + key

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            # Browsers may open an idle speculative connection before sending a GET.
            self.connection.settimeout(5)

        def log_message(self, *_args):
            pass

        def do_GET(self):
            prune_views(views, clock())
            current = dict(views)
            expected_host = f"127.0.0.1:{self.server.server_port}"
            if self.headers.get("Host") != expected_host or urlsplit(self.path).path != path:
                status, content = 404, b"Not found"
            elif not current:
                status, content = 410, b"Observation expired"
            else:
                status, content = 200, render_page(current)
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store, max-age=0")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            # Refresh discards the displayed geometry when its last observation expires.
            if status == 200:
                remaining = max(1, math.ceil(min(v["expires_at"] for v in current.values()) - clock()))
                self.send_header("Refresh", str(remaining))
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.timeout = 1
    return server, f"http://127.0.0.1:{server.server_port}{path}"


def serve_views(views: dict) -> None:
    prune_views(views, time.monotonic())
    if not views:
        print("Review observations expired; obtain a new observation.")
        return
    server, url = make_server(views)
    print(f"Route review: {url}\nCtrl-C closes the viewer. Geometry remains in memory only.", flush=True)
    webbrowser.open(url)
    try:
        while views:
            prune_views(views, time.monotonic())
            server.handle_request()
    except KeyboardInterrupt:
        pass
    finally:
        views.clear()
        server.server_close()
