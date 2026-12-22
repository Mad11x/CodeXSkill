#!/usr/bin/env python3
"""Count or list this month's DE4 Flutter work items created by and assigned to me."""
import argparse
import json
from urllib.parse import quote
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import time
from http.client import HTTPException
import sys

from todo import (BASE, DISPLAY_TIMEZONE, HOST, PROJECT, PROJECT_ID, WORKSPACE,
                  RateLimited, RTError, due_order, get, identity, local_time, pages, stored_key)


def month_bounds(now):
    start = now.astimezone(DISPLAY_TIMEZONE).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return start, (start + timedelta(days=32)).replace(day=1)


def named_id(rows, field, names):
    matches = [r["id"] for r in rows if (r.get(field) or "").strip().casefold() in names
               and r.get("is_active") is not False and not r.get("deleted_at")]
    if len(matches) != 1:
        raise RTError("DE4 平台字段或 Flutter 选项缺失或不唯一，无法统计。")
    return matches[0]


def matching_items(api, user_id, now, *, details=False):
    start, end = month_bounds(now)

    def eligible(row):
        created = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
        return (row["project_id"] == PROJECT_ID and row["created_by_id"] == user_id
                and user_id in row["assignee_ids"] and start <= created < end
                and not row.get("is_draft") and not row.get("deleted_at"))

    # The list API supports inclusive time bounds. Recheck with an exclusive
    # upper bound locally to avoid including midnight of the following month.
    fields = "id,project_id,created_at,created_by_id,assignee_ids,is_draft,archived_at"
    if details:
        fields += ",identifier,name,due_at,target_date"
    rows = pages(api, BASE + "work-items/", assignee_id=user_id,
                 created_at__gte=start.astimezone(timezone.utc).isoformat(),
                 created_at__lte=end.astimezone(timezone.utc).isoformat(), fields=fields)
    candidates = {row["id"]: row for row in rows if eligible(row)}
    if not candidates:
        return
    properties = BASE + "work-item-properties/"
    platform = named_id(pages(api, properties), "display_name", {"platform", "platforms"})
    flutter = named_id(pages(api, properties + platform + "/options/"), "name", {"flutter"})

    def matches(item_id):
        row = api(BASE + "work-items/" + item_id + "/")
        if row["id"] != item_id or row["project_id"] != PROJECT_ID:
            raise RTError("工单详情与 DE4 列表不一致。")
        if not eligible(row):
            return False
        fields = row["custom_fields"]
        if not isinstance(fields, dict):
            raise RTError("无法解析 DE4 自定义字段。")
        value = fields.get(platform)
        if isinstance(value, dict):
            value = value["value"]
        if value is None:
            return False
        if isinstance(value, str):
            return value == flutter
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise RTError("无法解析 DE4 平台选项。")
        return flutter in value

    for item_id in sorted(candidates):
        if matches(item_id):
            yield candidates[item_id]


def count_created(api, user_id, now):
    return sum(1 for _ in matching_items(api, user_id, now))


def list_created(api, user_id, name, now):
    rows = matching_items(api, user_id, now, details=True)
    # Every creator ID has already been checked against users/me/.
    creator = name if name and name != "我" else "System"
    items = [{
        "identifier": row["identifier"], "title": row["name"],
        "due": local_time(row.get("due_at") or row.get("target_date")),
        "creator": creator,
        "url": f"https://{HOST}/{WORKSPACE}/projects/{PROJECT_ID}/issues/{quote(row['id'], safe='')}"
    } for row in rows]
    items.sort(key=due_order)
    return {"workspace": WORKSPACE, "project": PROJECT, "timezone": "UTC+08:00",
            "count": len(items), "items": items}


def retry_delay(header):
    if header:
        try:
            return max(1, int(header) + 1)
        except ValueError:
            try:
                return max(1, parsedate_to_datetime(header).timestamp() - time.time() + 1)
            except (ValueError, TypeError, OverflowError):
                pass
    return 61


def read(call, *args, **kwargs):
    for attempt in range(4):
        try:
            return call(*args, **kwargs)
        except RateLimited as exc:
            delay = retry_delay(exc.delay)
            if attempt == 3 or delay > 300:
                raise
            time.sleep(delay)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="Return the matched items and count as JSON")
    args = parser.parse_args()
    key = stored_key()
    now = datetime.now(DISPLAY_TIMEZONE)
    uid, name = read(identity, key)
    previous = time.monotonic()

    def api(path, **params):
        nonlocal previous
        time.sleep(max(0, previous + 1.1 - time.monotonic()))
        previous = time.monotonic()
        return read(get, key, path, **params)

    if args.list:
        print(json.dumps(list_created(api, uid, name, now), ensure_ascii=False))
    else:
        print(count_created(api, uid, now))


if __name__ == "__main__":
    try:
        main()
    except (RTError, OSError, ValueError, KeyError, TypeError, AttributeError, HTTPException) as err:
        sys.exit(str(err) if isinstance(err, RTError) else "未完成统计：" + type(err).__name__)
