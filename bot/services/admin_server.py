from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from aiohttp import web

from bot.config import Config
from bot.db import Database


class AdminServer:
    def __init__(self, config: Config, db: Database) -> None:
        self.config = config
        self.db = db
        self.started_at = datetime.now(timezone.utc)
        self._runner: web.AppRunner | None = None
        self._site: web.TCPSite | None = None

    async def start(self) -> None:
        if self.config.admin_http_port <= 0:
            return

        app = web.Application()
        app["db"] = self.db
        app["config"] = self.config
        app["started_at"] = self.started_at

        app.add_routes(
            [
                web.get("/", self._index),
                web.get("/health", self._health),
                web.get("/errors", self._errors),
            ]
        )

        self._runner = web.AppRunner(app)
        await self._runner.setup()
        self._site = web.TCPSite(
            self._runner, self.config.admin_http_host, self.config.admin_http_port
        )
        await self._site.start()

    async def stop(self) -> None:
        if self._runner is not None:
            await self._runner.cleanup()

    async def _index(self, request: web.Request) -> web.Response:
        auth = _require_token(request)
        if auth is not None:
            return auth
        db: Database = request.app["db"]
        config: Config = request.app["config"]
        started_at: datetime = request.app["started_at"]

        waiting = await db.count_waiting()
        operators = await db.count_operators()
        last_error = await db.last_error()
        recent_errors = await db.recent_errors(limit=5)
        operator_only = (await db.get_setting("operator_only")) == "1"
        total_comments = await db.get_metric("total_comments")
        llm_answered = await db.get_metric("llm_answered")
        operator_routed = await db.get_metric("operator_routed")
        operator_answered = await db.get_metric("operator_answered")
        avg_resp = await db.avg_operator_response_sec()
        avg_text = f"{avg_resp:.1f}s" if avg_resp is not None else "n/a"

        uptime = _fmt_timedelta(datetime.now(timezone.utc) - started_at)
        last_error_text = (
            f"{last_error[0]} | {last_error[1]}" if last_error is not None else "none"
        )

        errors_html = "".join(
            [f"<li><code>{ts}</code> {err}</li>" for ts, err in recent_errors]
        )
        if not errors_html:
            errors_html = "<li>none</li>"

        html = f"""<!doctype html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>Bot Admin</title>
  <style>
    :root {{ color-scheme: light; }}
    body {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; margin: 24px; }}
    h1 {{ margin: 0 0 12px 0; }}
    .card {{ border: 1px solid #ddd; padding: 16px; border-radius: 8px; margin-bottom: 16px; }}
    .row {{ display: flex; gap: 16px; flex-wrap: wrap; }}
    .stat {{ flex: 1 1 220px; }}
    code {{ background: #f5f5f5; padding: 2px 4px; border-radius: 4px; }}
    ul {{ padding-left: 20px; }}
  </style>
</head>
<body>
  <h1>Bot Admin</h1>
  <div class=\"card\">
    <div class=\"row\">
      <div class=\"stat\">Uptime: <code>{uptime}</code></div>
      <div class=\"stat\">Waiting: <code>{waiting}</code></div>
      <div class=\"stat\">Operators: <code>{operators}</code></div>
      <div class=\"stat\">Operator-only: <code>{operator_only}</code></div>
      <div class=\"stat\">LLM URL: <code>{config.llm_url}</code></div>
    </div>
  </div>
  <div class=\"card\">
    <div>Total comments: <code>{total_comments}</code></div>
    <div>LLM answered: <code>{llm_answered}</code></div>
    <div>Operator routed: <code>{operator_routed}</code></div>
    <div>Operator answered: <code>{operator_answered}</code></div>
    <div>Avg operator response: <code>{avg_text}</code></div>
  </div>
  <div class=\"card\">
    <div>Last error: <code>{last_error_text}</code></div>
  </div>
  <div class=\"card\">
    <div>Recent errors:</div>
    <ul>{errors_html}</ul>
  </div>
</body>
</html>"""

        return web.Response(text=html, content_type="text/html")

    async def _health(self, request: web.Request) -> web.Response:
        auth = _require_token(request)
        if auth is not None:
            return auth
        db: Database = request.app["db"]
        waiting = await db.count_waiting()
        last_error = await db.last_error()
        operator_only = (await db.get_setting("operator_only")) == "1"
        total_comments = await db.get_metric("total_comments")
        llm_answered = await db.get_metric("llm_answered")
        operator_routed = await db.get_metric("operator_routed")
        operator_answered = await db.get_metric("operator_answered")
        avg_resp = await db.avg_operator_response_sec()
        payload: dict[str, Any] = {
            "ok": True,
            "waiting": waiting,
            "last_error": last_error,
            "operator_only": operator_only,
            "total_comments": total_comments,
            "llm_answered": llm_answered,
            "operator_routed": operator_routed,
            "operator_answered": operator_answered,
            "avg_operator_response_sec": avg_resp,
        }
        return web.json_response(payload)

    async def _errors(self, request: web.Request) -> web.Response:
        auth = _require_token(request)
        if auth is not None:
            return auth
        db: Database = request.app["db"]
        recent_errors = await db.recent_errors(limit=20)
        return web.json_response({"errors": recent_errors})


def _fmt_timedelta(delta) -> str:
    seconds = int(delta.total_seconds())
    mins, sec = divmod(seconds, 60)
    hours, mins = divmod(mins, 60)
    days, hours = divmod(hours, 24)
    if days > 0:
        return f"{days}d {hours}h {mins}m"
    if hours > 0:
        return f"{hours}h {mins}m"
    return f"{mins}m {sec}s"


def _require_token(request: web.Request) -> web.Response | None:
    config: Config = request.app["config"]
    token = config.admin_http_token
    if not token:
        return None

    header_token = request.headers.get("X-Admin-Token")
    auth_header = request.headers.get("Authorization", "")
    bearer_token = auth_header.replace("Bearer ", "", 1) if auth_header.startswith("Bearer ") else None
    query_token = request.query.get("token")

    if token in (header_token, bearer_token, query_token):
        return None
    return web.Response(status=401, text="Unauthorized")
