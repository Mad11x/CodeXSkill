#!/usr/bin/env python3
"""Read my Todo work items in MS / DE4. Python 3.9+, macOS Keychain."""
import argparse
from datetime import datetime, timedelta, timezone
import getpass
import http.client
import json
import re
import subprocess
import sys
from urllib.parse import quote, urlencode

HOST = "rt.utui.cc"
WORKSPACE = "MS"
PROJECT = "DE4"
PROJECT_ID = "7229e05c-e4e2-5e0b-bb2f-77fc426e1e12"
BASE = f"workspaces/{WORKSPACE}/projects/{PROJECT_ID}/"
READ_PATHS = {"users/me/", BASE, BASE + "states/", BASE + "work-items/", BASE + "members/",
              BASE + "work-item-properties/", BASE + "modules/", BASE + "work-item-types/"}
UUID_PATTERN = r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}"
DETAIL_PATH = re.compile(re.escape(BASE) + rf"(?:work-items/{UUID_PATTERN}/(?:comments/)?|work-item-properties/{UUID_PATTERN}/options/|work-item-types/{UUID_PATTERN}/schema/)")
SERVICE = "cc.utui.rt.rt-operation"
ACCOUNT = "api-v2"
SECURITY = "/usr/bin/security"


class RTError(Exception):
    pass


class RateLimited(RTError):
    def __init__(self, delay):
        super().__init__("RT API HTTP 429，请稍后重试")
        self.delay = delay


def stored_key():
    result = subprocess.run([SECURITY, "find-generic-password", "-s", SERVICE,
                             "-a", ACCOUNT, "-w"], capture_output=True)
    if result.returncode:
        raise RTError("无法读取 RT-operation 钥匙串，检查权限或使用 --configure 配置。")
    return result.stdout.decode().strip()


def save_key(key):
    # Pass the credential only over a private pipe, never in argv or a file.
    if not re.fullmatch(r"plane_api_[a-zA-Z0-9_-]+", key):
        raise RTError("令牌格式无效。")
    command = f'add-generic-password -U -s {SERVICE} -a {ACCOUNT} -w "{key}"\n'
    result = subprocess.run([SECURITY, "-i"], input=command.encode(), capture_output=True)
    if result.returncode or stored_key() != key:
        raise RTError("未能保存 RT 钥匙串条目。")


def get(key, path, **params):
    if path not in READ_PATHS and not DETAIL_PATH.fullmatch(path):
        raise RTError("仅支持查询 MS / DE4")
    # Fixed origin. HTTPSConnection does not follow redirects.
    conn = http.client.HTTPSConnection(HOST, timeout=30)
    try:
        url = "/api/v2/" + path + (("?" + urlencode(params)) if params else "")
        conn.request("GET", url, headers={"X-Api-Key": key, "Accept": "application/json"})
        response = conn.getresponse()
        if response.status == 429:
            raise RateLimited(response.getheader("Retry-After"))
        if response.status != 200:
            raise RTError(f"{path} HTTP {response.status}")
        return json.load(response)
    finally:
        conn.close()


def identity(key):
    data = get(key, "users/me/")
    uid = data.get("id") or data.get("user_id")
    if not uid:
        raise RTError("用户响应缺少 ID，字段为 " + ", ".join(data.keys()))
    return uid, data.get("display_name") or data.get("username") or "我"


def configure():
    if not sys.stdin.isatty():
        raise RTError("请使用交互终端。")
    key = getpass.getpass("RT API key: ").strip()
    if not re.fullmatch(r"plane_api_[a-zA-Z0-9_-]+", key):
        raise RTError("令牌格式无效。")
    _, name = identity(key)
    save_key(key)
    print("已验证 RT 账号并保存到钥匙串", name)


def pages(api, path, **params):
    offset = 0
    while True:
        page = api(path, paginate="offset", offset=offset, per_page=100, **params)
        if not isinstance(page, dict) or not isinstance(page.get("data"), list) or "next" not in page:
            raise RTError("无法确认 v2 分页格式")
        rows = page["data"]
        yield from rows
        following = page["next"]
        if following is None:
            if page.get("total_count") is not None and offset + len(rows) < page["total_count"]:
                raise RTError("返回数量少于接口总数，请重新查询")
            break
        if not rows or following != offset + len(rows):
            raise RTError("分页位置不连续")
        offset = following


def active(row):
    return not (row.get("archived_at") or row.get("deleted_at") or row.get("is_archived")
                or row.get("is_draft") or row.get("is_active") is False)


DISPLAY_TIMEZONE = timezone(timedelta(hours=8))


def local_time(value):
    if not value or re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return value
    instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if instant.tzinfo is None:
        raise RTError("时间戳缺少时区信息")
    return instant.astimezone(DISPLAY_TIMEZONE).strftime("%Y-%m-%d %H:%M:%S")


def due_order(item):
    """Sort normalized local deadlines across pages, date-only last on its day."""
    due = item.get("due") or ""
    sequence = item["identifier"].rsplit("-", 1)[-1]
    return (not due, due[:10], len(due) == 10, due[11:], len(sequence), sequence)


def resolve_creators(api, items):
    needed = {item["creator_id"] for item in items if item["creator_id"]}
    if not needed:
        return {}
    names = {}
    for member in pages(api, BASE + "members/"):
        if member["id"] not in needed:
            continue
        full = " ".join(part for part in (member.get("first_name"), member.get("last_name")) if part)
        names[member["id"]] = (member.get("display_name") or "").strip() or full or None
        if len(names) == len(needed):
            break
    return names


def query(key):
    uid, name = identity(key)

    def api(path, **params):
        return get(key, path, **params)

    states = [v for v in pages(api, BASE + "states/") if active(v)
              and v.get("project_id", PROJECT_ID) == PROJECT_ID
              and v["name"].strip().casefold() == "todo"]
    if not states:
        raise RTError("DE4 未找到可用的 Todo 状态")
    items = {}
    for state in states:
        rows = pages(api, BASE + "work-items/", assignee_id=uid, state_id=state["id"],
                     fields="id,identifier,project_id,name,priority,due_at,target_date,created_by_id,created_at,updated_at,assignee_ids,state_id")
        for row in rows:
            if not active(row) or row["project_id"] != PROJECT_ID or row["state_id"] != state["id"]:
                continue
            if uid not in row["assignee_ids"]:
                continue
            item_id = row["id"]
            items[item_id] = {
                "identifier": row["identifier"], "title": row["name"],
                "creator_id": row.get("created_by_id"), "created": local_time(row.get("created_at")),
                "priority": row.get("priority"), "due": local_time(row.get("due_at") or row.get("target_date")),
                "updated": row.get("updated_at"), "state": state["name"],
                "url": f"https://{HOST}/{WORKSPACE}/projects/{PROJECT_ID}/issues/{quote(item_id, safe='')}"
            }
    results = sorted(items.values(), key=due_order)
    warning = None
    try:
        creators = resolve_creators(api, results)
    except (RTError, OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
        creators = {}
        warning = "DE4 成员目录查询失败，部分创建人无法核实"
    for item in results:
        item["creator"] = (creators.get(item.pop("creator_id")) or "").strip() or "System"
        item["updated"] = local_time(item["updated"])
    return {"workspace": WORKSPACE, "project": PROJECT, "assignee": name,
            "timezone": "UTC+08:00", "warning": warning,
            "count": len(results), "items": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configure", action="store_true", help="Save a validated token locally")
    args = parser.parse_args()
    if args.configure:
        configure()
        return
    print(json.dumps(query(stored_key()), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RTError, OSError, ValueError, KeyError, TypeError, http.client.HTTPException) as error:
        sys.exit(str(error) if isinstance(error, RTError) else type(error).__name__)
