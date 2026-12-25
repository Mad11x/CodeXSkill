#!/usr/bin/env python3
"""Read visible Todo comments and replies on one MS / DE4 work item."""
import argparse
from base64 import b64decode
from binascii import Error as Base64Error
from http.client import HTTPException
import json
import re
import sys

from detail import item_heading, reference, visible_text, work_item
from todo import BASE, PROJECT_ID, RTError, get, local_time, pages, resolve_creators, stored_key


def has_todo_status(row):
    """Check the comment's own active text reactions for Todo."""
    if "comment_reactions" not in row:
        raise RTError("RT 未返回评论状态字段，无法确认哪些评论是 Todo。")
    for reaction in row["comment_reactions"] or []:
        if reaction.get("deleted_at") or reaction.get("is_deleted"):
            continue
        text_label = (reaction.get("text_label") or "").strip()
        if text_label:
            if text_label.casefold() == "todo":
                return True
            continue
        value = reaction.get("reaction") or ""
        if not value.startswith("text:"):
            continue
        encoded = value[5:]
        try:
            label = b64decode(encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True)
        except (Base64Error, ValueError):
            continue
        if label.strip().lower() == b"todo":
            return True
    return False


def is_marker(content):
    text = " ".join(content.casefold().split())
    text = re.sub(r"^writer comment\s*[:：]\s*", "", text)
    return bool(re.fullmatch(r"(?:api|qc)\s*[.!。！]?", text))


def comments(api, ref):
    item = work_item(api, ref)
    path = BASE + "work-items/" + item["id"] + "/comments/"
    unique = {}
    cancelled_parents = set()
    for row in pages(api, path):
        # RT uses issue/project/actor, upstream v2 uses *_id.
        if ((row.get("issue") or row.get("work_item_id")) != item["id"]
                or row.get("project", PROJECT_ID) != PROJECT_ID
                or row.get("project_id", PROJECT_ID) != PROJECT_ID):
            raise RTError("评论与所选 DE4 工单不匹配。")
        if row.get("deleted_at") or row.get("hidden_at") or row.get("is_hidden") or row.get("is_deleted"):
            continue
        # A real review or reply can also trigger a workflow change.
        content = visible_text(row.get("comment_html"), row.get("comment_stripped"))
        if re.match(r"cancel\s+this\s+comment\b", content, re.IGNORECASE):
            if row.get("parent_id"):
                cancelled_parents.add(row["parent_id"])
            continue
        if not content or is_marker(content) or not has_todo_status(row):
            continue
        actor = row.get("actor_id") or row.get("actor")
        if isinstance(actor, dict):
            actor = actor.get("id")
        unique[row["id"]] = {
            "creator_id": actor or row.get("created_by_id") or row.get("created_by"),
            "time": local_time(row["created_at"]),
            "content": content,
            "parent": row.get("parent_id"),
        }

    # A cancelled parent can still carry Todo and appear on either side of a page boundary.
    for parent_id in cancelled_parents:
        unique.pop(parent_id, None)
    ordered = sorted(unique, key=lambda key: unique[key]["time"])
    numbers = {key: n for n, key in enumerate(ordered, 1)}
    warning = None
    try:
        authors = resolve_creators(api, unique.values())
    except (RTError, OSError, ValueError, KeyError, TypeError, HTTPException):
        authors = {}
        warning = "DE4 成员目录查询失败，评论人姓名无法核实。"
    results = []
    for key in ordered:
        entry = unique[key]
        parent = entry.pop("parent")
        entry["number"] = numbers[key]
        entry["reply_to"] = numbers.get(parent, "原评论未列出") if parent else None
        entry["author"] = (authors.get(entry.pop("creator_id")) or "").strip() or "System"
        results.append(entry)
    return {**item_heading(item), "count": len(results), "comments": results, "warning": warning}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference")
    ref = reference(parser.parse_args().reference)
    key = stored_key()
    result = comments(lambda path, **params: get(key, path, **params), ref)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (RTError, OSError, ValueError, KeyError, TypeError, HTTPException) as exc:
        sys.exit(str(exc) if isinstance(exc, RTError) else "无法读取工单评论：" + type(exc).__name__)
