#!/usr/bin/env python3
"""Read-only, timestamped USB collector for an ISDT C4 / DNT Smart PRO."""

from __future__ import annotations

import argparse
import datetime as dt
import hmac
import json
import sqlite3
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence
from urllib.parse import parse_qs, urlsplit

import isdttool
from isdttool.charger.representation import parse_packet


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="microseconds").replace(
        "+00:00", "Z"
    )


class SampleStore:
    """Append-only measurements with a cursor that Android can resume after."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS samples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                request_seq INTEGER NOT NULL,
                query TEXT NOT NULL,
                request_utc TEXT NOT NULL,
                response_utc TEXT NOT NULL,
                request_monotonic_ns INTEGER NOT NULL,
                response_monotonic_ns INTEGER NOT NULL,
                rtt_ms REAL NOT NULL,
                requested_channel INTEGER,
                payload_hex TEXT,
                parsed_json TEXT,
                error TEXT
            )
            """
        )
        self._db.commit()

    def append(self, sample: Dict[str, Any]) -> int:
        with self._lock:
            cursor = self._db.execute(
                """
                INSERT INTO samples (
                    session_id, request_seq, query, request_utc, response_utc,
                    request_monotonic_ns, response_monotonic_ns, rtt_ms,
                    requested_channel, payload_hex, parsed_json, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sample["session_id"],
                    sample["request_seq"],
                    sample["query"],
                    sample["request_utc"],
                    sample["response_utc"],
                    sample["request_monotonic_ns"],
                    sample["response_monotonic_ns"],
                    sample["rtt_ms"],
                    sample["requested_channel"],
                    sample["payload_hex"],
                    json.dumps(sample["parsed"], separators=(",", ":"), ensure_ascii=False)
                    if sample["parsed"] is not None
                    else None,
                    sample["error"],
                ),
            )
            self._db.commit()
            return int(cursor.lastrowid)

    def latest_id(self) -> int:
        with self._lock:
            row = self._db.execute("SELECT COALESCE(MAX(id), 0) FROM samples").fetchone()
            return int(row[0])

    def fetch_after(self, after: int, limit: int) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                """
                SELECT id, session_id, request_seq, query, request_utc, response_utc,
                       request_monotonic_ns, response_monotonic_ns, rtt_ms,
                       requested_channel, payload_hex, parsed_json, error
                FROM samples
                WHERE id > ?
                ORDER BY id
                LIMIT ?
                """,
                (after, limit),
            ).fetchall()

        result: List[Dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            parsed_json = item.pop("parsed_json")
            item["parsed"] = json.loads(parsed_json) if parsed_json else None
            result.append(item)
        return result

    def close(self) -> None:
        with self._lock:
            self._db.close()


def query_once(
    charger: Any,
    store: SampleStore,
    state: Dict[str, Any],
    state_lock: threading.Lock,
    session_id: str,
    request_seq: int,
    query: str,
    channel: Optional[int],
) -> int:
    request_ns = time.monotonic_ns()
    request_time = utc_now()
    response_ns = request_ns
    response_time = request_time
    payload_hex: Optional[str] = None
    parsed: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

    try:
        if query == "DE":
            assert channel is not None
            charger.metrics(channel)
        elif query == "F8":
            charger.read_some_sensors()
        else:
            raise ValueError("Unsupported query")

        payload = charger.read_packet()
        response_ns = time.monotonic_ns()
        response_time = utc_now()
        if not payload:
            raise TimeoutError("No complete USB response")
        payload_hex = bytes(payload).hex()
        parsed = parse_packet(payload, charger.model)
    except (OSError, TimeoutError, TypeError, ValueError, IndexError) as exc:
        response_ns = time.monotonic_ns()
        response_time = utc_now()
        error = "{}: {}".format(type(exc).__name__, exc)

    sample_id = store.append(
        {
            "session_id": session_id,
            "request_seq": request_seq,
            "query": query,
            "request_utc": request_time,
            "response_utc": response_time,
            "request_monotonic_ns": request_ns,
            "response_monotonic_ns": response_ns,
            "rtt_ms": (response_ns - request_ns) / 1_000_000,
            "requested_channel": channel,
            "payload_hex": payload_hex,
            "parsed": parsed,
            "error": error,
        }
    )
    with state_lock:
        state["latest_sample_id"] = sample_id
        state["last_response_utc"] = response_time
        state["last_error"] = error
    if error:
        time.sleep(0.25)
    return sample_id


def capture_loop(
    charger: Any,
    store: SampleStore,
    stop: threading.Event,
    state: Dict[str, Any],
    state_lock: threading.Lock,
    session_id: str,
    channels: Sequence[int],
    interval_ms: float,
    sensor_interval: float,
) -> None:
    request_seq = 0
    next_sensor_ns = (
        time.monotonic_ns() + int(sensor_interval * 1_000_000_000)
        if sensor_interval > 0
        else None
    )
    interval_ns = int(interval_ms * 1_000_000)

    try:
        while not stop.is_set():
            for channel in channels:
                if stop.is_set():
                    break
                request_seq += 1
                request_started_ns = time.monotonic_ns()
                query_once(
                    charger, store, state, state_lock, session_id, request_seq, "DE", channel
                )
                if interval_ns:
                    remaining = interval_ns - (time.monotonic_ns() - request_started_ns)
                    if remaining > 0:
                        stop.wait(remaining / 1_000_000_000)

                if next_sensor_ns is not None and time.monotonic_ns() >= next_sensor_ns:
                    request_seq += 1
                    sensor_started_ns = time.monotonic_ns()
                    query_once(
                        charger, store, state, state_lock, session_id, request_seq, "F8", None
                    )
                    next_sensor_ns = time.monotonic_ns() + int(
                        sensor_interval * 1_000_000_000
                    )
                    if interval_ns:
                        remaining = interval_ns - (time.monotonic_ns() - sensor_started_ns)
                        if remaining > 0:
                            stop.wait(remaining / 1_000_000_000)
    finally:
        with state_lock:
            state["running"] = False


def make_handler(
    store: SampleStore,
    state: Dict[str, Any],
    state_lock: threading.Lock,
    session_id: str,
    started_utc: str,
    token: Optional[str],
) -> type:
    class Handler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, value: Dict[str, Any]) -> None:
            data = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            if token is not None:
                supplied = self.headers.get("Authorization", "")
                if not hmac.compare_digest(supplied, "Bearer " + token):
                    self._send_json(401, {"error": "unauthorized"})
                    return

            route = urlsplit(self.path)
            if route.path == "/v1/health":
                with state_lock:
                    current = dict(state)
                current.update(
                    {
                        "service": "c4-pi-collector",
                        "session_id": session_id,
                        "started_utc": started_utc,
                    }
                )
                self._send_json(200, current)
                return

            if route.path != "/v1/samples":
                self._send_json(404, {"error": "not found"})
                return

            query = parse_qs(route.query)
            try:
                after = int(query.get("after", ["0"])[0])
                limit = int(query.get("limit", ["500"])[0])
                if after < 0 or limit < 1:
                    raise ValueError
            except ValueError:
                self._send_json(400, {"error": "after must be >= 0 and limit must be > 0"})
                return

            limit = min(limit, 5000)
            samples = store.fetch_after(after, limit)
            latest_id = store.latest_id()
            next_after = samples[-1]["id"] if samples else after
            self._send_json(
                200,
                {
                    "session_id": session_id,
                    "after": after,
                    "count": len(samples),
                    "latest_id": latest_id,
                    "next_after": next_after,
                    "has_more": next_after < latest_id,
                    "samples": samples,
                },
            )

        def log_message(self, fmt: str, *args: Any) -> None:
            return

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Continuously capture read-only C4 channel and sensor reports."
    )
    parser.add_argument("--db", type=Path, default=Path("c4-capture.sqlite3"))
    parser.add_argument("--channels", type=int, nargs="+", default=[0], metavar="CH",
                        help="0-indexed channels to sample; default: channel 0 only")
    parser.add_argument("--interval-ms", type=float, default=0.0,
                        help="minimum start-to-start spacing; 0 means as fast as responses arrive")
    parser.add_argument("--sensor-interval", type=float, default=1.0,
                        help="seconds between F8 sensor reports; 0 disables F8")
    parser.add_argument("--listen", default="127.0.0.1",
                        help="API bind address; LAN binds require --token-file")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--token-file", type=Path,
                        help="file containing a bearer token for the read-only HTTP API")
    args = parser.parse_args()

    if any(channel < 0 or channel > 3 for channel in args.channels):
        parser.error("C4 channels must be between 0 and 3")
    if len(set(args.channels)) != len(args.channels):
        parser.error("channels must not contain duplicates")
    if args.interval_ms < 0 or args.sensor_interval < 0:
        parser.error("intervals must be non-negative")
    if not 0 < args.port < 65536:
        parser.error("port must be between 1 and 65535")

    is_loopback = args.listen in ("127.0.0.1", "localhost", "::1")
    token: Optional[str] = None
    if args.token_file:
        token = args.token_file.expanduser().read_text(encoding="utf-8").strip()
        if not token:
            parser.error("--token-file is empty")
    elif not is_loopback:
        parser.error("binding beyond loopback requires --token-file")

    charger = isdttool.get_device(model_name="auto", mode="auto")
    if charger.model != "C4" or charger.mode != "app":
        raise RuntimeError(
            "Expected the C4 normal application interface; found {} in {} mode".format(
                charger.model, charger.mode
            )
        )

    db_path = args.db.expanduser().resolve()
    store = SampleStore(db_path)
    session_id = str(uuid.uuid4())
    started_utc = utc_now()
    state: Dict[str, Any] = {
        "running": True,
        "latest_sample_id": store.latest_id(),
        "last_response_utc": None,
        "last_error": None,
    }
    state_lock = threading.Lock()
    stop = threading.Event()
    server = ThreadingHTTPServer(
        (args.listen, args.port),
        make_handler(store, state, state_lock, session_id, started_utc, token),
    )
    server.daemon_threads = True
    worker = threading.Thread(
        target=capture_loop,
        args=(
            charger,
            store,
            stop,
            state,
            state_lock,
            session_id,
            tuple(args.channels),
            args.interval_ms,
            args.sensor_interval,
        ),
        name="c4-capture",
        daemon=True,
    )
    worker.start()
    print(
        "Capturing {} on {}:{}; API: /v1/health and /v1/samples".format(
            ",".join("CH{}".format(channel) for channel in args.channels),
            args.listen,
            args.port,
        ),
        flush=True,
    )
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)
        store.close()


if __name__ == "__main__":
    main()
