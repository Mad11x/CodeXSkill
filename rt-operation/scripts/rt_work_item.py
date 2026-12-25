#!/usr/bin/env python3
"""Check MS / DE4 configuration or create exactly one RT using the query API key."""
import argparse
from html import escape
import http.client
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from uuid import uuid4

from todo import (BASE, HOST, PROJECT, PROJECT_ID, WORKSPACE, UUID_PATTERN, RTError,
                  active, get, pages, stored_key)

ITEMS = BASE + "work-items/"
DE4_FALLBACK_PRIORITY = "yt_128_1"
FIELDS = (("Platforms", "Flutter"), ("Category", "SM iOS"), ("Sites", "sm"))
ERRORS = (RTError, OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError)


def checked_id(value):
    if not isinstance(value, str) or not re.fullmatch(UUID_PATTERN, value):
        raise RTError("Invalid DE4 identifier")
    return value


def one(rows, label):
    matches = [r for r in rows if active(r)]
    if len(matches) != 1:
        raise RTError(f"DE4 {label}: expected one active match, found {len(matches)}")
    checked_id(matches[0]["id"])
    return matches[0]


def named(rows, field, expected):
    return one((r for r in rows if (r.get(field) or "").strip().casefold() == expected.casefold()), expected)


def resolve(key):
    def api(path, **params):
        return get(key, path, **params)

    project = api(BASE)
    if project.get("id") != PROJECT_ID or project.get("identifier") != PROJECT or not active(project):
        raise RTError("Expected active MS / DE4 project")
    types = [t for t in pages(api, BASE + "work-item-types/") if active(t)]
    defaults = [t for t in types if t.get("is_default_in_project")]
    kind = one(defaults or [t for t in types if t.get("is_default")], "default type")
    schema = api(BASE + "work-item-types/" + kind["id"] + "/schema/")
    if schema.get("incomplete") or schema.get("type_id") != kind["id"]:
        raise RTError("Incomplete or mismatched DE4 type schema")
    fields = schema["fields"]
    props = schema["custom_fields"]
    custom = {}
    for label, value in FIELDS:
        prop = named(props.values(), "display_name", label)
        if prop["type"].upper() != "OPTION":
            raise RTError("Unexpected property type for " + label)
        options = pages(api, BASE + "work-item-properties/" + prop["id"] + "/options/")
        option = named(options, "name", value)
        # Use the write keys declared by this RT installation, not translated labels.
        name = next(k for k, v in props.items() if v is prop)
        custom[name] = [option["id"]] if prop["is_multi"] else option["id"]
    state = one((s for s in pages(api, BASE + "states/") if s.get("is_default") or s.get("default")),
                "default state")
    members = (m for m in pages(api, BASE + "members/") if m.get("account_active") is not False
               and not m.get("suspended_at"))
    assignee = named(members, "display_name", "MadMa")
    module = named(pages(api, BASE + "modules/"), "name", "Others")
    payload = {"assignee_ids": [assignee["id"]], "module_ids": [module["id"]],
               "state_id": state["id"], "type_id": kind["id"], "custom_fields": custom}
    priority = project.get("default_priority")
    if isinstance(priority, str):
        priority = priority.strip()
    payload["priority"] = priority or DE4_FALLBACK_PRIORITY
    missing = [k for k, v in fields.items() if v.get("required") and k not in payload
               and k not in ("name", "description_html") and v.get("default") is None]
    missing.extend(v["display_name"] for k, v in props.items()
                   if v.get("required") and k not in custom and v.get("default") is None)
    if missing:
        raise RTError("Missing required fields: " + ", ".join(missing))
    info = {"project": PROJECT, "assignee": assignee["display_name"], "module": module["name"],
            "state": state["name"], "type": kind["name"], "priority": payload["priority"],
            "priority_source": "project" if priority else "DE4 fallback",
            **dict(FIELDS)}
    return payload, info


def render(data):
    def field(key):
        text = data.get(key)
        if not isinstance(text, str) or not text.strip() or len(text.strip().splitlines()) != 1:
            raise RTError("Missing or invalid " + key)
        return text.strip()

    def link(key, value):
        if not isinstance(value, str):
            raise RTError("Missing or invalid " + key)
        value = value.strip()
        if value == "XXX":
            return value
        url = urlsplit(value)
        if url.scheme != "https" or not url.hostname or url.username is not None or any(c.isspace() for c in value):
            raise RTError("Invalid " + key + " URL")
        return '<a href="{0}">{0}</a>'.format(escape(value))

    title = re.sub(r"^(?:SeniorMatch\s*-\s*)+", "", field("title"), flags=re.I)
    suggestion = re.sub(r"^(?:Content:\s*)+", "", field("suggestion"), flags=re.I)
    reason = field("reason")
    if not title or len("SeniorMatch-" + title) > 255 or not suggestion:
        raise RTError("Invalid RT title or suggestion")
    if re.match(r"Reason\s*:", reason, re.I):
        raise RTError("Provide the reason without the Reason: prefix")
    prompt = field("prompt") if "prompt" in data else (
        "Generate 10 distinctly different artistic high-end " + field("style") +
        "-style mockups with a white background and present them together in a single image.")
    before = link("before", data.get("before"))
    mockup = link("mockup", data.get("mockup"))
    # Older text-only requests have no image fields beyond the two placeholders.
    after = data.get("after", "XXX" if before == mockup == "XXX" else None)
    if isinstance(after, list):
        links = [link(f"after[{i}]", value) for i, value in enumerate(after)]
        if not links or "XXX" in links or len(set(links)) != len(links):
            raise RTError("After must contain distinct edited screenshot URLs")
    else:
        links = [link("after", after)]
    if any(item != "XXX" and item in (before, mockup) for item in links):
        raise RTError("After must link to the edited screenshot")
    after_line = "After: " + links[0] if len(links) == 1 else "After:<br>" + "<br>".join(links)
    lines = ["Content: " + escape(suggestion), "Reason: " + escape(reason), "Before: " + before,
             after_line, "Mockup from ChatGPT: " + mockup + "<br>Prompts: " + escape(prompt)]
    return {"name": "SeniorMatch-" + title, "description_html": "".join("<p>" + s + "</p>" for s in lines)}


class Rejected(RTError):
    """A definitive client error, distinct from a lost creation response."""


def post(key, path, payload):
    if path != ITEMS and not re.fullmatch(re.escape(BASE) + rf"modules/{UUID_PATTERN}/work-items/", path):
        raise RTError("Invalid RT write path")
    conn = http.client.HTTPSConnection(HOST, timeout=35)
    try:
        headers = {"X-Api-Key": key, "Accept": "application/json", "Content-Type": "application/json",
                   "X-Work-Item-Source": str(uuid4()), "X-Work-Item-Request": str(uuid4())}
        conn.request("POST", "/api/v2/" + path, body=json.dumps(payload).encode(), headers=headers)
        response = conn.getresponse()
        if 400 <= response.status < 500 and response.status != 408:
            raise Rejected(f"RT API HTTP {response.status}")
        if response.status not in (200, 201, 204):
            raise RTError(f"RT API HTTP {response.status}")
        if path == ITEMS:
            return json.load(response)
    finally:
        conn.close()


def describe(exc):
    if not isinstance(exc, RTError):
        return type(exc).__name__
    msg = str(exc)
    if "HTTP 401" in msg:
        return "RT API HTTP 401，请通过 todo.py --configure 检查或更换钥匙串令牌。"
    if "HTTP 403" in msg:
        return "RT API HTTP 403，请检查令牌及 DE4 权限。"
    return msg


def submit(key, payload):
    # Never retry a write, including a timeout or an undecodable success response.
    try:
        result = post(key, ITEMS, payload)
        item_id = checked_id(result["id"])
        if result.get("project_id", PROJECT_ID) != PROJECT_ID:
            raise RTError("Unexpected project")
    except Rejected:
        raise
    except ERRORS as exc:
        raise RTError("Creation unconfirmed. Check DE4 before retrying. " + describe(exc)) from None

    saved = {"project": PROJECT, "id": item_id,
             "url": f"https://{HOST}/{WORKSPACE}/projects/{PROJECT_ID}/issues/{item_id}"}
    try:
        def read_back():
            item = get(key, ITEMS + item_id + "/",
                       fields="id,project_id,name,state_id,type_id,assignee_ids,module_ids,custom_fields")
            if item.get("project_id") != PROJECT_ID or item.get("id") != item_id:
                raise RTError("Cannot verify created DE4 item")
            return item

        item = read_back()
        module_id = payload["module_ids"][0]
        if "module_ids" in item and module_id not in item["module_ids"]:
            post(key, BASE + "modules/" + checked_id(module_id) + "/work-items/", {"add": [item_id]})
            item = read_back()
        mismatch = [k for k in ("assignee_ids", "state_id", "type_id", "name") if item.get(k) != payload[k]]
        if module_id not in (item.get("module_ids") or []):
            mismatch.append("Modules / Others")
        for (label, _), (prop, expected) in zip(FIELDS, payload["custom_fields"].items()):
            actual = (item.get("custom_fields") or {}).get(prop)
            if isinstance(actual, dict):
                actual = actual.get("value")
            if actual != expected:
                mismatch.append(label)
        if mismatch:
            saved["warning"] = "Verify " + ", ".join(mismatch)
    except ERRORS as exc:
        saved["warning"] = "Created, verification incomplete. " + describe(exc)
    return saved


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="GET only, does not test write permission")
    mode.add_argument("--create", type=Path, metavar="REQUEST_JSON")
    args = parser.parse_args()
    content = render(json.loads(args.create.read_text(encoding="utf-8"))) if args.create else None
    key = stored_key()
    if not key:
        raise RTError("Missing API key. Configure via todo.py --configure.")
    config, info = resolve(key)
    result = {"check": True, **info} if args.check else submit(key, {**config, **content})
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except ERRORS as error:
        sys.exit(describe(error))
