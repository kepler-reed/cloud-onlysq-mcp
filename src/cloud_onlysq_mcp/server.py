"""OnlySq Cloud API MCP server.

Auto-acquires `user_token` cookie on first request — no credentials needed.
Persists token to ~/.config/cloud-onlysq-mcp/cookies.json for reuse.

Tools exposed:
- get_me                  : current account info (username, ip, migrated)
- list_files              : all uploaded files
- upload_file             : upload a local file to cloud
- upload_url              : upload from URL (proxy a remote file)
- get_file_url            : public URL for a file id
- delete_file             : delete a file by id (requires owner_key)
- rename_file             : rename a file by id
- set_username            : change disk nickname
- get_quota               : usage stats
"""
import json
import os
from pathlib import Path
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://cloud.onlysq.me"
COOKIE_FILE = Path(os.environ.get(
    "CLOUD_ONLYSQ_COOKIES",
    Path.home() / ".config" / "cloud-onlysq-mcp" / "cookies.json",
))
COOKIE_FILE.parent.mkdir(parents=True, exist_ok=True)

mcp = FastMCP(
    "cloud-onlysq",
    instructions=(
        "OnlySq Cloud file storage. No login needed — the first request "
        "auto-creates an anonymous account and persists the token for a year. "
        "Use get_me to confirm identity, list_files to see uploads, "
        "upload_file / upload_url to add new files, get_file_url to share."
    ),
)


def _load_cookie() -> str | None:
    try:
        return json.loads(COOKIE_FILE.read_text()).get("user_token")
    except Exception:
        return None


def _save_cookie(token: str) -> None:
    COOKIE_FILE.write_text(json.dumps({"user_token": token}))


def _cookies() -> dict[str, str]:
    tok = _load_cookie()
    if tok:
        return {"user_token": tok}
    return {}


async def _request(method: str, path: str, **kw) -> dict[str, Any]:
    """HTTP request with auto-acquire of user_token cookie on 401."""
    async with httpx.AsyncClient(timeout=60, follow_redirects=True) as c:
        cookies = _cookies()
        r = await c.request(method, f"{BASE}{path}", cookies=cookies, **kw)
        # First-time auto-acquire: hit / to get a fresh user_token
        if r.status_code == 401 and not cookies:
            r0 = await c.get(BASE + "/")
            for k, v in r0.cookies.items():
                if k == "user_token":
                    _save_cookie(v)
                    cookies = {"user_token": v}
                    r = await c.request(method, f"{BASE}{path}", cookies=cookies, **kw)
                    break
        try:
            data = r.json()
        except Exception:
            return {"ok": False, "status": r.status_code, "error": r.text[:300]}
        if not isinstance(data, dict):
            return {"ok": True, "data": data}
        # Unwrap {"data": ...} wrapper for cleaner MCP responses.
        # Only when the wrapper holds the primary payload (not meta fields).
        if "data" in data and isinstance(data["data"], (list, dict, str, int, float)):
            inner = data["data"]
            merged = dict(data)
            merged.pop("data", None)
            if not merged:
                return inner
            return inner if isinstance(inner, (list, dict)) else data
        return data


@mcp.tool()
async def get_me() -> dict:
    """Get current account info: username, ip, migrated status."""
    return await _request("GET", "/api/me")


@mcp.tool()
async def list_files() -> list:
    """List all uploaded files with id, name, owner_key, size, views."""
    r = await _request("GET", "/api/files")
    if isinstance(r, dict) and "data" in r and isinstance(r["data"], list):
        return r["data"]
    return r if isinstance(r, list) else []


@mcp.tool()
async def upload_file(path: str, name: str | None = None) -> dict:
    """Upload a local file. `path` = absolute file path. Optional `name` override."""
    p = Path(path).expanduser()
    if not p.is_file():
        return {"ok": False, "error": f"file not found: {path}"}
    fname = name or p.name
    with p.open("rb") as f:
        files = {"file": (fname, f)}
        return await _request("POST", "/upload", files=files)


@mcp.tool()
async def upload_url(url: str, name: str | None = None) -> dict:
    """Download from URL and upload to cloud. `name` defaults to URL basename."""
    async with httpx.AsyncClient(timeout=120, follow_redirects=True) as c:
        r = await c.get(url)
        if r.status_code != 200:
            return {"ok": False, "error": f"remote HTTP {r.status_code}"}
        data = r.content
    fname = name or url.rstrip("/").rsplit("/", 1)[-1].split("?")[0] or "file.bin"
    files = {"file": (fname, data)}
    return await _request("POST", "/upload", files=files)


@mcp.tool()
def get_file_url(file_id: str) -> dict:
    """Get public shareable URL for a file id (open in browser)."""
    return {"file_id": file_id, "url": f"https://cloud.onlysq.me/file/{file_id}"}


@mcp.tool()
async def delete_file(file_id: str, owner_key: str) -> dict:
    """Delete a file. Requires both id and owner_key (from list_files)."""
    return await _request(
        "GET",
        f"/delete/{file_id}",
        headers={"Authorization": f"Bearer {owner_key}"},
    )


@mcp.tool()
async def rename_file(file_id: str, new_name: str) -> dict:
    """Rename a file (new_name without path)."""
    return await _request(
        "POST", "/api/rename", data={"id": file_id, "name": new_name},
    )


@mcp.tool()
async def set_username(username: str) -> dict:
    """Set the disk nickname. 4-32 chars, alphanumeric + underscore."""
    if not (4 <= len(username) <= 32):
        return {"ok": False, "error": "username must be 4-32 chars"}
    return await _request(
        "POST", "/api/setme/username", data={"username": username},
    )


@mcp.tool()
async def get_quota() -> dict:
    """Total files count + total bytes used."""
    files = await list_files()
    if not isinstance(files, list):
        return {"ok": False, "error": files}
    total_bytes = 0
    for f in files:
        size = f.get("size", "0 B")
        try:
            num, unit = size.split()
            mult = {"B": 1, "KB": 1024, "MB": 1024**2, "GB": 1024**3}
            total_bytes += float(num) * mult.get(unit, 1)
        except Exception:
            pass
    return {"ok": True, "count": len(files), "total_bytes": int(total_bytes)}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
