"""Ephemeral HTTP server + Headless Chrome 158 CDP harness for E2E browser tests."""

from __future__ import annotations

import functools
import http.server
import json
import re
import shutil
import socketserver
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

from websockets.sync.client import connect as ws_connect

CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")

ALL_PARAM_KEYS = [
    "thetao",
    "so",
    "ph",
    "no3",
    "po4",
    "nppv",
    "sat_pp",
    "orca_npp",
    "en4_temp",
    "en4_sal",
    "cmip6_npp",
]


class _QuietHTTPHandler(http.server.SimpleHTTPRequestHandler):
    """Static file handler rooted at workspace without noisy stderr logs."""

    def log_message(self, format: str, *args: Any) -> None:
        return

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class _ReusableThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class LocalStaticServer:
    """Ephemeral 127.0.0.1 HTTP server serving `root_dir` on a dynamically allocated port."""

    def __init__(self, root_dir: Path):
        self.root_dir = Path(root_dir)
        handler = functools.partial(_QuietHTTPHandler, directory=str(self.root_dir))
        self.httpd = _ReusableThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = int(self.httpd.server_address[1])
        self.base_url = f"http://127.0.0.1:{self.port}"
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def start(self) -> "LocalStaticServer":
        self._thread.start()
        return self

    def stop(self) -> None:
        try:
            self.httpd.shutdown()
        finally:
            self.httpd.server_close()
            self._thread.join(timeout=3.0)


def _robust_rmtree(path: Path, attempts: int = 12, delay: float = 0.2) -> None:
    for i in range(attempts):
        if not path.exists():
            return
        try:
            shutil.rmtree(path, ignore_errors=False)
            return
        except OSError:
            if i == attempts - 1:
                shutil.rmtree(path, ignore_errors=True)
            else:
                time.sleep(delay)


class CDPPage:
    """Headless Chrome 158 page driver over Chrome DevTools Protocol WebSocket."""

    def __init__(self, window_size: tuple[int, int] = (1280, 900)):
        if not CHROME_EXE.exists():
            raise FileNotFoundError(f"Chrome executable not found: {CHROME_EXE}")

        self.user_data_dir = Path(tempfile.mkdtemp(prefix="chrome_lookup_e2e_"))
        self.proc: subprocess.Popen[bytes] | None = None
        self.ws: Any = None
        self._msg_id = 0
        self.console_errors: list[str] = []
        self.page_exceptions: list[str] = []
        self.http_errors: list[dict[str, Any]] = []
        self._request_urls: dict[str, str] = {}
        try:
            self._start(window_size)
        except Exception:
            self.close()
            raise

    def _start(self, window_size: tuple[int, int]) -> None:
        cmd = [
            str(CHROME_EXE),
            "--headless=new",
            "--disable-gpu",
            "--remote-debugging-port=0",
            f"--user-data-dir={self.user_data_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            "--disable-background-networking",
            f"--window-size={window_size[0]},{window_size[1]}",
            "about:blank",
        ]
        self.proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        active_port_file = self.user_data_dir / "DevToolsActivePort"
        deadline = time.monotonic() + 15.0
        debug_port: int | None = None
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"Chrome exited prematurely with code {self.proc.returncode}")
            if active_port_file.exists():
                lines = active_port_file.read_text(encoding="utf-8", errors="ignore").splitlines()
                if lines and lines[0].strip().isdigit():
                    debug_port = int(lines[0].strip())
                    break
            time.sleep(0.05)
        if debug_port is None:
            raise TimeoutError("Timed out waiting for Chrome DevToolsActivePort file")

        ws_url: str | None = None
        list_url = f"http://127.0.0.1:{debug_port}/json/list"
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(list_url, timeout=2.0) as resp:
                    targets = json.loads(resp.read().decode("utf-8"))
                for t in targets:
                    if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                        ws_url = t["webSocketDebuggerUrl"]
                        break
                if ws_url:
                    break
            except Exception:
                pass
            time.sleep(0.05)

        if not ws_url:
            raise TimeoutError(f"Timed out obtaining CDP page target from {list_url}")

        self.ws = ws_connect(ws_url, max_size=2**24)
        self.send("Page.enable")
        self.send("Runtime.enable")
        self.send("Network.enable")

    def _record_event(self, msg: dict[str, Any]) -> None:
        method = msg.get("method")
        params = msg.get("params", {})
        if method == "Runtime.consoleAPICalled":
            if params.get("type") == "error":
                args = params.get("args", [])
                parts = []
                for a in args:
                    if "value" in a:
                        parts.append(str(a["value"]))
                    elif "description" in a:
                        parts.append(str(a["description"]))
                    else:
                        parts.append(json.dumps(a))
                self.console_errors.append(" ".join(parts) or "console.error")
        elif method == "Runtime.exceptionThrown":
            details = params.get("exceptionDetails", {})
            exc = details.get("exception", {})
            text = exc.get("description") or details.get("text") or json.dumps(details)
            self.page_exceptions.append(text)
        elif method == "Network.requestWillBeSent":
            rid = str(params.get("requestId", ""))
            req = params.get("request", {})
            url = str(req.get("url", ""))
            if rid and url:
                self._request_urls[rid] = url
        elif method == "Network.loadingFinished":
            rid = str(params.get("requestId", ""))
            self._request_urls.pop(rid, None)
        elif method == "Network.responseReceived":
            resp = params.get("response", {})
            status = int(resp.get("status", 0))
            url = str(resp.get("url", ""))
            if status >= 400 and not url.endswith("/favicon.ico"):
                self.http_errors.append({"url": url, "status": status})
        elif method == "Network.loadingFailed":
            rid = str(params.get("requestId", ""))
            url = self._request_urls.pop(rid, "") or str(params.get("documentURL", ""))
            if not params.get("canceled") and not url.endswith("/favicon.ico"):
                self.http_errors.append(
                    {
                        "url": url,
                        "errorText": str(params.get("errorText", "loadingFailed")),
                    }
                )

    def send(self, method: str, params: dict[str, Any] | None = None, timeout: float = 15.0) -> dict[str, Any]:
        assert self.ws is not None
        self._msg_id += 1
        cid = self._msg_id
        payload = {"id": cid, "method": method, "params": params or {}}
        self.ws.send(json.dumps(payload))
        deadline = time.monotonic() + timeout
        while True:
            rem = max(0.05, deadline - time.monotonic())
            raw = self.ws.recv(timeout=rem)
            msg = json.loads(raw)
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP error on {method}: {msg['error']}")
                return msg.get("result", {})
            if "method" in msg:
                self._record_event(msg)

    def drain_events(self, duration: float = 0.08) -> None:
        """Drain queued CDP events for `duration` seconds without blocking forever."""
        if self.ws is None:
            return
        deadline = time.monotonic() + duration
        while True:
            rem = deadline - time.monotonic()
            if rem <= 0:
                break
            try:
                raw = self.ws.recv(timeout=rem)
            except TimeoutError:
                break
            except Exception:
                break
            msg = json.loads(raw)
            if "method" in msg:
                self._record_event(msg)

    def clear_errors(self) -> None:
        self.drain_events(0.05)
        self.console_errors.clear()
        self.page_exceptions.clear()
        self.http_errors.clear()

    def assert_no_errors(self) -> None:
        self.drain_events(0.08)
        assert not self.console_errors, f"Console errors detected: {self.console_errors}"
        assert not self.page_exceptions, f"Uncaught page exceptions: {self.page_exceptions}"
        assert not self.http_errors, f"HTTP >=400 / failed network assets: {self.http_errors}"

    def eval(self, expression: str, await_promise: bool = True) -> Any:
        res = self.send(
            "Runtime.evaluate",
            {
                "expression": expression,
                "returnByValue": True,
                "awaitPromise": await_promise,
            },
        )
        if "exceptionDetails" in res:
            details = res["exceptionDetails"]
            exc = details.get("exception", {})
            msg = exc.get("description") or details.get("text") or json.dumps(details)
            raise RuntimeError(f"JS Runtime.evaluate exception: {msg}")
        return res.get("result", {}).get("value")

    def open_url(self, url: str, wait_ready: bool = True) -> None:
        self.send("Page.navigate", {"url": url})
        if wait_ready:
            self.wait_for("document.readyState === 'complete'", timeout=15.0)
        self.drain_events(0.1)

    def wait_for(self, js_predicate: str, timeout: float = 12.0, poll: float = 0.05) -> Any:
        deadline = time.monotonic() + timeout
        last_val = None
        while time.monotonic() < deadline:
            last_val = self.eval(f"Boolean({js_predicate})")
            if last_val:
                self.drain_events(0.02)
                return last_val
            time.sleep(poll)
        raise TimeoutError(f"Timed out waiting for JS predicate: {js_predicate} (last={last_val})")

    def set_viewport(self, width: int, height: int) -> None:
        self.send(
            "Emulation.setDeviceMetricsOverride",
            {
                "width": width,
                "height": height,
                "deviceScaleFactor": 1,
                "mobile": width < 600,
            },
        )
        self.eval("window.dispatchEvent(new Event('resize')); true;")
        self.drain_events(0.08)

    def click_tab(self, tab_name: str) -> None:
        ok = self.eval(
            f"""(() => {{
                const btn = document.querySelector('[data-tab="{tab_name}"]')
                    || Array.from(document.querySelectorAll('.tab-btn, button')).find(
                        b => /lookup/i.test(b.textContent || '') && "{tab_name}" === "lookup"
                    );
                if (!btn) return false;
                btn.click();
                return true;
            }})()"""
        )
        assert ok, f"Tab button for '{tab_name}' not found in DOM"
        self.wait_for(
            f"""(() => {{
                const p = document.getElementById('tab-{tab_name}');
                return p && p.classList.contains('active');
            }})()""",
            timeout=5.0,
        )

    def open_lookup_tab(self) -> None:
        self.click_tab("lookup")
        self.wait_for(
            """(() => {
                const latEl = document.querySelector('[data-testid="lookup-lat"]') || document.getElementById('lookupLat');
                const lonEl = document.querySelector('[data-testid="lookup-lon"]') || document.getElementById('lookupLon');
                return Boolean(latEl && lonEl);
            })()""",
            timeout=10.0,
        )

    def toggle_theme(self) -> str:
        theme = self.eval(
            """(() => {
                const btn = document.getElementById('themeBtn');
                if (!btn) throw new Error('#themeBtn missing');
                btn.click();
                return document.documentElement.getAttribute('data-theme') || 'light';
            })()"""
        )
        self.drain_events(0.08)
        return str(theme)

    def set_coords(self, lat: Any, lon: Any) -> None:
        lat_js = json.dumps("" if lat is None else str(lat))
        lon_js = json.dumps("" if lon is None else str(lon))
        ok = self.eval(
            f"""(() => {{
                const findInput = (testid, id, labelRe) => {{
                    let el = document.querySelector(`[data-testid="${{testid}}"]`) || document.getElementById(id);
                    if (el) return el;
                    for (const inp of document.querySelectorAll('input')) {{
                        const aria = inp.getAttribute('aria-label') || '';
                        const ph = inp.getAttribute('placeholder') || '';
                        if (labelRe.test(aria) || labelRe.test(ph)) return inp;
                    }}
                    return null;
                }};
                const latEl = findInput('lookup-lat', 'lookupLat', /lat/i);
                const lonEl = findInput('lookup-lon', 'lookupLon', /lon/i);
                if (!latEl || !lonEl) return false;
                latEl.value = {lat_js};
                latEl.dispatchEvent(new Event('input', {{ bubbles: true }}));
                latEl.dispatchEvent(new Event('change', {{ bubbles: true }}));
                lonEl.value = {lon_js};
                lonEl.dispatchEvent(new Event('input', {{ bubbles: true }}));
                lonEl.dispatchEvent(new Event('change', {{ bubbles: true }}));
                return true;
            }})()"""
        )
        assert ok, "Lookup latitude/longitude inputs not found"

    def submit_lookup(self) -> None:
        ok = self.eval(
            """(() => {
                const btn = document.querySelector('[data-testid="lookup-submit"]')
                    || document.getElementById('lookupBtn')
                    || Array.from(document.querySelectorAll('#tab-lookup button')).find(
                        b => /lookup|query|search|go/i.test(b.textContent || '')
                    );
                if (!btn) return false;
                btn.click();
                return true;
            })()"""
        )
        assert ok, "Lookup submit button not found"

    def _get_lookup_signature(self) -> dict[str, Any]:
        return self.eval(
            """(() => {
                const ec = document.querySelector('[data-testid="lookup-entered-coords"]');
                const res = document.querySelector('[data-testid="lookup-results"]');
                const err = document.querySelector('[data-testid="lookup-error"]');
                const rows = document.querySelectorAll('[data-testid="lookup-results"] [data-param]');
                const busy = Boolean(
                    document.querySelector('#tab-lookup [aria-busy="true"], [data-testid="lookup-results"][data-loading="true"]')
                );
                return {
                    entered: ec ? (ec.textContent || '').trim() : '',
                    results: res ? (res.textContent || '').trim() : '',
                    error: (err && getComputedStyle(err).display !== 'none') ? (err.textContent || '').trim() : '',
                    row_count: rows.length,
                    busy: busy
                };
            })()"""
        )

    def _wait_for_action_update(self, before: dict[str, Any], fallback_wait: float = 0.6) -> None:
        deadline = time.monotonic() + fallback_wait
        saw_busy = bool(before.get("busy"))
        while time.monotonic() < deadline:
            cur = self._get_lookup_signature()
            if cur.get("busy"):
                saw_busy = True
            elif saw_busy:
                break
            elif (
                cur.get("results") != before.get("results")
                or cur.get("error") != before.get("error")
            ):
                break
            time.sleep(0.03)
        self.wait_for_lookup_settled()

    def set_mode(self, mode: str) -> None:
        assert mode in ("single", "mean")
        before = self._get_lookup_signature()
        res = self.eval(
            f"""(() => {{
                const testid = "{mode}" === "single" ? "lookup-mode-single" : "lookup-mode-mean";
                const btn = document.querySelector(`[data-testid="${{testid}}"]`)
                    || document.querySelector(`[data-mode="{mode}"]`)
                    || document.querySelector(`input[name*="mode"][value="{mode}"]`);
                if (btn) {{
                    const wasActive = Boolean(
                        (btn.tagName === 'INPUT' && btn.type === 'radio' && btn.checked)
                        || btn.classList.contains('active')
                        || btn.getAttribute('aria-pressed') === 'true'
                    );
                    if (btn.tagName === 'INPUT' && btn.type === 'radio') {{
                        btn.checked = true;
                        btn.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}
                    btn.click();
                    return {{ found: true, changed: !wasActive }};
                }}
                const sel = document.querySelector('[data-testid="lookup-mode"]') || document.getElementById('lookupMode');
                if (sel) {{
                    const changed = sel.value !== "{mode}";
                    sel.value = "{mode}";
                    sel.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    return {{ found: true, changed }};
                }}
                return {{ found: false, changed: false }};
            }})()"""
        )
        assert res and res.get("found"), f"Lookup mode control for '{mode}' not found"
        if before.get("row_count", 0) >= 11:
            self._wait_for_action_update(before, fallback_wait=0.6 if res.get("changed") else 0.12)
        else:
            self.eval("new Promise(r => setTimeout(r, 80))")
            self.drain_events(0.05)

    def set_year(self, year: int) -> None:
        before = self._get_lookup_signature()
        res = self.eval(
            f"""(() => {{
                const sel = document.querySelector('[data-testid="lookup-year"]') || document.getElementById('lookupYear');
                if (!sel) return {{ found: false, changed: false }};
                const val = String({int(year)});
                const hasOpt = Array.from(sel.options).some(o => o.value === val);
                if (!hasOpt) return {{ found: false, changed: false }};
                const changed = sel.value !== val;
                sel.value = val;
                sel.dispatchEvent(new Event('input', {{ bubbles: true }}));
                sel.dispatchEvent(new Event('change', {{ bubbles: true }}));
                return {{ found: true, changed }};
            }})()"""
        )
        assert res and res.get("found"), f"Year selector missing or lacks option {year}"
        if before.get("row_count", 0) >= 11:
            self._wait_for_action_update(before, fallback_wait=0.6 if res.get("changed") else 0.12)
        else:
            self.eval("new Promise(r => setTimeout(r, 80))")
            self.drain_events(0.05)

    def get_year_options(self) -> list[int]:
        vals = self.eval(
            """(() => {
                const sel = document.querySelector('[data-testid="lookup-year"]') || document.getElementById('lookupYear');
                if (!sel) return null;
                return Array.from(sel.options).map(o => parseInt(o.value, 10)).filter(n => !Number.isNaN(n));
            })()"""
        )
        assert vals is not None, "Year selector [data-testid='lookup-year'] / #lookupYear not found"
        return [int(x) for x in vals]

    def select_preset(
        self, name_substr: str | tuple[str, ...] | list[str] | None = None, index: int = 0
    ) -> dict[str, Any]:
        if isinstance(name_substr, str):
            candidates = [name_substr]
        elif name_substr is not None:
            candidates = list(name_substr)
        else:
            candidates = []
        arg_names = json.dumps(candidates)
        res = self.eval(
            f"""(() => {{
                const nameSubs = {arg_names}.map(s => String(s).toLowerCase());
                const matchesName = text => {{
                    if (nameSubs.length === 0) return false;
                    const low = (text || '').toLowerCase();
                    return nameSubs.some(sub => low.includes(sub));
                }};
                const chips = Array.from(document.querySelectorAll('[data-testid="lookup-preset"]'));
                if (chips.length > 0 && chips[0].tagName !== 'SELECT') {{
                    let target = chips[{int(index)}];
                    if (nameSubs.length > 0) {{
                        target = chips.find(c => matchesName(c.textContent));
                    }}
                    if (!target) return null;
                    target.click();
                    return {{
                        name: (target.textContent || '').trim(),
                        lat: target.dataset.lat || null,
                        lon: target.dataset.lon || null
                    }};
                }}
                const sel = document.querySelector('select[data-testid="lookup-preset"]')
                    || document.getElementById('lookupPreset');
                if (sel) {{
                    const opts = Array.from(sel.options).filter(o => o.value !== '');
                    let opt = opts[{int(index)}];
                    if (nameSubs.length > 0) {{
                        opt = opts.find(o => matchesName(o.textContent));
                    }}
                    if (!opt) return null;
                    sel.value = opt.value;
                    sel.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    return {{ name: (opt.textContent || '').trim(), value: opt.value }};
                }}
                return null;
            }})()"""
        )
        assert res is not None, f"Preset control matching {name_substr or index} not found"
        self.eval("new Promise(r => setTimeout(r, 150))")
        self.wait_for_lookup_settled()
        return res

    def wait_for_lookup_settled(self, timeout: float = 12.0) -> None:
        self.wait_for(
            """(() => {
                const err = document.querySelector('[data-testid="lookup-error"]');
                const errTxt = err ? (err.textContent || '').trim() : '';
                if (errTxt.length > 0 && getComputedStyle(err).display !== 'none') return true;
                const busy = document.querySelector('#tab-lookup [aria-busy="true"], [data-testid="lookup-results"][data-loading="true"]');
                if (busy) return false;
                const rows = document.querySelectorAll('[data-testid="lookup-results"] [data-param]');
                if (rows.length < 11) return false;
                const allReady = Array.from(rows).every(r => {
                    const vf = r.querySelector('[data-field="value"]') || r;
                    const t = (vf.textContent || '').trim();
                    return t.length > 0 && t !== '...' && !/loading/i.test(t);
                });
                return allReady;
            })()""",
            timeout=timeout,
        )
        self.drain_events(0.08)

    def query_lookup(
        self,
        lat: Any,
        lon: Any,
        mode: str | None = None,
        year: int | None = None,
        expect_error: bool = False,
    ) -> None:
        if mode is not None:
            self.set_mode(mode)
        if year is not None:
            self.set_year(year)
        self.set_coords(lat, lon)
        self.submit_lookup()
        self.eval("new Promise(r => setTimeout(r, 120))")
        if expect_error:
            self.wait_for(
                """(() => {
                    const err = document.querySelector('[data-testid="lookup-error"]');
                    return Boolean(err && (err.textContent || '').trim().length > 0 && getComputedStyle(err).display !== 'none');
                })()""",
                timeout=6.0,
            )
        else:
            self.wait_for_lookup_settled()
            # Also ensure entered coords updated if numeric
            try:
                f_lat = float(str(lat).strip())
                f_lon = float(str(lon).strip())
                deadline = time.monotonic() + 8.0
                while time.monotonic() < deadline:
                    info = self.get_snap_info()
                    if (
                        info.get("entered_lat") is not None
                        and abs(info["entered_lat"] - f_lat) < 0.02
                        and info.get("entered_lon") is not None
                        and abs(info["entered_lon"] - f_lon) < 0.02
                    ):
                        break
                    time.sleep(0.05)
            except (TypeError, ValueError):
                pass
            self.wait_for_lookup_settled()

    def get_error_text(self) -> str:
        txt = self.eval(
            """(() => {
                const err = document.querySelector('[data-testid="lookup-error"]');
                if (!err || getComputedStyle(err).display === 'none') return '';
                return (err.textContent || '').trim();
            })()"""
        )
        return str(txt or "")

    @staticmethod
    def _parse_lat_lon_pair(text: str) -> tuple[float | None, float | None]:
        nums = re.findall(r"([-+]?\d+(?:\.\d+)?)", text or "")
        if len(nums) < 2:
            return None, None
        lat_v = float(nums[0])
        lon_v = float(nums[1])
        if re.search(r"\bS\b|°\s*S", text) and lat_v > 0:
            lat_v = -lat_v
        if re.search(r"\bW\b|°\s*W", text) and lon_v > 0:
            lon_v = -lon_v
        return lat_v, lon_v

    def get_snap_info(self) -> dict[str, Any]:
        info = self.eval(
            """(() => {
                const txt = sel => {
                    const el = document.querySelector(sel);
                    return el ? (el.textContent || '').trim() : '';
                };
                return {
                    entered: txt('[data-testid="lookup-entered-coords"]'),
                    snapped: txt('[data-testid="lookup-snapped-coords"]'),
                    distance: txt('[data-testid="lookup-distance"]'),
                    match_type: txt('[data-testid="lookup-match-type"]')
                };
            })()"""
        )
        dist_m = re.search(r"([-+]?\d+(?:\.\d+)?)", info.get("distance", ""))
        info["distance_km"] = float(dist_m.group(1)) if dist_m else None
        elat, elon = self._parse_lat_lon_pair(info.get("entered", ""))
        slat, slon = self._parse_lat_lon_pair(info.get("snapped", ""))
        info["entered_lat"] = elat
        info["entered_lon"] = elon
        info["snapped_lat"] = slat
        info["snapped_lon"] = slon
        return info

    def get_all_param_rows(self) -> dict[str, dict[str, Any]]:
        rows = self.eval(
            """(() => {
                const out = {};
                const container = document.querySelector('[data-testid="lookup-results"]') || document;
                for (const row of container.querySelectorAll('[data-param]')) {
                    const key = row.getAttribute('data-param');
                    const field = name => {
                        const el = row.querySelector(`[data-field="${name}"]`)
                            || row.querySelector(`[data-testid="param-${name}-${key}"]`);
                        return el ? (el.textContent || '').trim() : '';
                    };
                    out[key] = {
                        value_text: field('value'),
                        unit: field('unit'),
                        span: field('span'),
                        source: field('source'),
                        raw_text: (row.textContent || '').trim()
                    };
                }
                return out;
            })()"""
        )
        assert isinstance(rows, dict) and rows, "No [data-param] rows found in [data-testid='lookup-results']"
        parsed: dict[str, dict[str, Any]] = {}
        for k, v in rows.items():
            vtext = v["value_text"]
            is_na = bool(re.match(r"^(N/?A|—|-|--|null)$", vtext, re.IGNORECASE))
            num = None
            if not is_na:
                m = re.search(r"[-+]?\d+(?:\.\d+)?", vtext.replace(",", ""))
                if m:
                    num = float(m.group(0))
            parsed[k] = {
                **v,
                "is_na": is_na,
                "numeric_value": num,
            }
        return parsed

    def get_param_row(self, key: str) -> dict[str, Any]:
        rows = self.get_all_param_rows()
        assert key in rows, f"Parameter '{key}' missing from rendered lookup results: {list(rows.keys())}"
        return rows[key]

    def get_map_canvas_stats(self) -> dict[str, Any]:
        stats = self.eval(
            """(() => {
                const c = document.querySelector('[data-testid="lookup-map"]')
                    || document.querySelector('#tab-lookup canvas');
                if (!c) return null;
                const rect = c.getBoundingClientRect();
                const ctx = c.getContext('2d');
                if (!ctx || c.width === 0 || c.height === 0) {
                    return { width: c.width, height: c.height, cssWidth: rect.width, cssHeight: rect.height, distinctColors: 0, hash: 0 };
                }
                const w = c.width;
                const h = c.height;
                const img = ctx.getImageData(0, 0, w, h).data;
                const colors = new Set();
                let hash = 2166136261;
                const totalPixels = w * h;
                let pixelStride = totalPixels <= 65000 ? 1 : Math.max(3, Math.ceil(totalPixels / 65000));
                if (pixelStride > 1 && pixelStride % 2 === 0) pixelStride += 1;
                while (pixelStride > 1 && w > pixelStride && (w % pixelStride) === 0) {
                    pixelStride += 2;
                }
                const step = pixelStride * 4;
                for (let i = 0; i < img.length; i += step) {
                    const r = img[i], g = img[i + 1], b = img[i + 2], a = img[i + 3];
                    colors.add((r << 24) | (g << 16) | (b << 8) | a);
                    hash = Math.imul(hash ^ ((r * 7 + g * 13 + b * 29 + a) & 0xff), 16777619) >>> 0;
                }
                return {
                    width: c.width,
                    height: c.height,
                    cssWidth: rect.width,
                    cssHeight: rect.height,
                    distinctColors: colors.size,
                    hash: hash
                };
            })()"""
        )
        assert stats is not None, "Map canvas [data-testid='lookup-map'] not found"
        return stats

    def click_map_relative(self, rx: float = 0.5, ry: float = 0.5) -> None:
        before = self._get_lookup_signature()
        coords = self.eval(
            f"""(() => {{
                const c = document.querySelector('[data-testid="lookup-map"]')
                    || document.querySelector('#tab-lookup canvas');
                if (!c) return null;
                c.scrollIntoView({{ block: 'center', inline: 'center' }});
                const rect = c.getBoundingClientRect();
                return {{
                    x: rect.left + rect.width * {float(rx)},
                    y: rect.top + rect.height * {float(ry)}
                }};
            }})()"""
        )
        assert coords is not None, "Map canvas not found for click"
        for etype in ("mousePressed", "mouseReleased"):
            self.send(
                "Input.dispatchMouseEvent",
                {
                    "type": etype,
                    "x": coords["x"],
                    "y": coords["y"],
                    "button": "left",
                    "clickCount": 1,
                },
            )
        if before.get("row_count", 0) >= 11:
            self._wait_for_action_update(before, fallback_wait=0.8)
        else:
            self.wait_for_lookup_settled()

    def wheel_map(self, delta_y: float = -240.0) -> None:
        coords = self.eval(
            """(() => {
                const c = document.querySelector('[data-testid="lookup-map"]')
                    || document.querySelector('#tab-lookup canvas');
                if (!c) return null;
                c.scrollIntoView({ block: 'center', inline: 'center' });
                const rect = c.getBoundingClientRect();
                return { x: rect.left + rect.width * 0.5, y: rect.top + rect.height * 0.5 };
            })()"""
        )
        assert coords is not None, "Map canvas not found for wheel"
        self.send(
            "Input.dispatchMouseEvent",
            {
                "type": "mouseWheel",
                "x": coords["x"],
                "y": coords["y"],
                "deltaX": 0,
                "deltaY": float(delta_y),
            },
        )
        self.drain_events(0.08)

    def reset_map(self) -> None:
        ok = self.eval(
            """(() => {
                const btn = document.querySelector('[data-testid="lookup-map-reset"]')
                    || document.getElementById('lookupMapReset');
                if (!btn) return false;
                btn.click();
                return true;
            })()"""
        )
        assert ok, "Map reset button [data-testid='lookup-map-reset'] not found"
        self.drain_events(0.08)

    def close(self) -> None:
        try:
            if self.ws is not None:
                try:
                    self.send("Browser.close", timeout=2.0)
                except Exception:
                    pass
                try:
                    self.ws.close()
                except Exception:
                    pass
                self.ws = None
            if self.proc is not None:
                try:
                    self.proc.wait(timeout=3.0)
                except subprocess.TimeoutExpired:
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(self.proc.pid)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    )
                    self.proc.wait(timeout=3.0)
                self.proc = None
        finally:
            _robust_rmtree(self.user_data_dir)
