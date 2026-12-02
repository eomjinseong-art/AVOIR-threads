"""Weekly Threads token health for this repo's secrets. Never print token values."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
WARN_DAYS = 14
DEBUG_URL = "https://graph.threads.net/debug_token"
ISSUE_TITLE = "[token-health] Threads token needs attention"


def _mask(value: str) -> None:
    if value and os.environ.get("GITHUB_ACTIONS"):
        esc = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::add-mask::{esc}")


def _http_json(url: str):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="GET"), timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode() or "null")
    except urllib.error.HTTPError as e:
        raw = e.read() if e.fp else b""
        try:
            return e.code, json.loads(raw.decode() or "null")
        except Exception:
            return e.code, None
    except Exception as e:
        return 0, {"_client_error": type(e).__name__}


def check_threads(token: str, now: datetime, warn_days: int = WARN_DAYS) -> str | None:
    q = urllib.parse.urlencode({"input_token": token, "access_token": token})
    status, payload = _http_json(f"{DEBUG_URL}?{q}")
    if not isinstance(payload, dict):
        return f"debug_token failed (HTTP {status})."
    err = payload.get("error")
    if isinstance(err, dict):
        typ = err.get("type") or "error"
        code = err.get("code")
        return f"debug_token error type={typ} code={code} (HTTP {status})."
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    if not isinstance(data, dict):
        return f"debug_token returned no data (HTTP {status})."
    if data.get("is_valid") is False:
        return "Threads token is not valid."
    exp = data.get("expires_at")
    if not isinstance(exp, (int, float)) or exp <= 0:
        print("ok: Threads token valid (expiry not reported)")
        return None
    expires = datetime.fromtimestamp(int(exp), KST)
    days = (expires - now).total_seconds() / 86400
    print(f"ok: Threads expires {expires:%Y-%m-%d %H:%M} KST ({days:.1f} days)")
    if days < 0:
        return f"Threads token expired at {expires:%Y-%m-%d %H:%M} KST."
    if days < warn_days:
        return (
            f"Threads token expires {expires:%Y-%m-%d %H:%M} KST "
            f"({days:.1f} days left, threshold {warn_days})."
        )
    return None


def _sync_issue(body: str | None) -> None:
    if os.environ.get("DRY") or not os.environ.get("GITHUB_REPOSITORY"):
        return
    try:
        out = subprocess.run(
            ["gh", "issue", "list", "--label", "token-health", "--state", "open",
             "--limit", "20", "--json", "number,title"],
            check=True, capture_output=True, text=True,
        ).stdout
        open_issues = {i["title"]: i["number"] for i in json.loads(out)}
    except Exception as e:
        print(f"warn: could not list issues ({type(e).__name__})")
        return
    num = open_issues.get(ISSUE_TITLE)
    if body:
        subprocess.run(["gh", "label", "create", "token-health", "--force", "--color", "d73a4a"],
                       capture_output=True)
        if num:
            subprocess.run(["gh", "issue", "comment", str(num), "--body", body], check=False)
        else:
            subprocess.run(["gh", "issue", "create", "--label", "token-health",
                            "--title", ISSUE_TITLE, "--body", body], check=False)
    elif num:
        subprocess.run(["gh", "issue", "close", str(num), "--comment",
                        "Resolved (token health check passed)."], check=False)


def main() -> int:
    token = (os.environ.get("THREADS_ACCESS_TOKEN") or "").strip()
    _mask(token)
    now = datetime.now(KST)
    if not token:
        msg = "THREADS_ACCESS_TOKEN secret is empty."
        print(f"::error::{msg}")
        _sync_issue(msg)
        return 1
    problem = check_threads(token, now)
    if problem:
        print(f"::error::{problem}")
        _sync_issue(problem)
        return 1
    _sync_issue(None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
