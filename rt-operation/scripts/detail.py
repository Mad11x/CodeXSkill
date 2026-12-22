#!/usr/bin/env python3
"""Read one MS / DE4 work item by identifier, sequence number or RT link."""
import argparse
from html.parser import HTMLParser
from http.client import HTTPException
import json
import re
import sys
from urllib.parse import urlsplit

from todo import BASE, HOST, PROJECT, PROJECT_ID, RTError, UUID_PATTERN, WORKSPACE, get, pages, stored_key

UI_PATH = f"/{WORKSPACE}/projects/{PROJECT_ID}/issues/"


def reference(value):
    text = value.strip()
    match = re.fullmatch(r"(?:DE4-)?([1-9][0-9]*)", text, re.I)
    if match:
        return int(match[1]), None
    url = urlsplit(text)
    if url.scheme == "https" and url.netloc.lower() == HOST:
        match = re.fullmatch(re.escape(UI_PATH) + f"({UUID_PATTERN})/?", url.path)
        if match:
            return None, match[1]
    raise RTError("请提供 DE4 工单编号或对应的 RT 详情链接。")


class BodyText(HTMLParser):
    """Preserve visible text and links, without loading resources."""
    blocks = {"div", "p", "li", "blockquote", "pre", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0
        self.anchor = None

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "template"}:
            self.hidden += 1
        if self.hidden:
            return
        attrs = dict(attrs)
        if tag in self.blocks or tag == "br":
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("• ")
        if tag in {"td", "th"}:
            self.parts.append("\t")
        if tag == "a":
            self.anchor = (attrs.get("href") or "", len(self.parts))
        if tag == "img":
            src = attrs.get("src") or ""
            self.parts.append("[图片] " + (attrs.get("alt") or ""))
            if src.startswith(("https://", "http://")):
                self.parts.append(" " + src)

    def handle_endtag(self, tag):
        if tag in {"script", "style", "template"}:
            self.hidden = max(0, self.hidden - 1)
        if self.hidden:
            return
        if tag in self.blocks:
            self.parts.append("\n")
        if tag == "a" and self.anchor:
            href, offset = self.anchor
            if href.startswith(("https://", "http://")) and href != "".join(self.parts[offset:]).strip():
                self.parts.append(" (" + href + ")")
            self.anchor = None

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def visible_text(html, fallback=""):
    parser = BodyText()
    parser.feed(html or "")
    parser.close()
    body = "".join(parser.parts)
    if not body.strip():
        body = fallback or ""
    return "\n".join(line.strip() for line in body.splitlines() if line.strip())


def extract_content(row):
    text = visible_text(row.get("description_html"), row.get("description_text") or row.get("content"))
    marker = re.search(r"(?im)^Content[^\S\n]*(?:[:：][^\S\n]*|$)", text)
    if marker:
        text = re.split(r"(?im)^(?:Reason|Before|After|Mockup from ChatGPT|Prompts)[^\S\n]*(?:[:：]|$)",
                        text[marker.end():], maxsplit=1)[0]
    return text.strip()


def work_item(api, ref):
    number, uid = ref
    code = f"{PROJECT}-{number}" if number else None
    if number:
        rows = pages(api, BASE + "work-items/", sequence_id=number, fields="id,project_id,identifier")
        ids = {item["id"] for item in rows
               if item["project_id"] == PROJECT_ID and item["identifier"] == code}
        if len(ids) != 1:
            raise RTError("未能唯一匹配 DE4 工单，请核对编号或提供工单链接。")
        uid = ids.pop()
    if not re.fullmatch(UUID_PATTERN, uid):
        raise RTError("无效的 DE4 工单 ID。")
    row = api(BASE + "work-items/" + uid + "/")
    identifier = row["identifier"]
    if (row["id"] != uid or row["project_id"] != PROJECT_ID
            or not re.fullmatch(r"DE4-[1-9][0-9]*", identifier) or (code and code != identifier)):
        raise RTError("工单与所选 DE4 记录不匹配。")
    return row


def item_heading(row):
    uid = row["id"]
    return {"identifier": row["identifier"], "title": row["name"],
            "url": f"https://{HOST}{UI_PATH}{uid}"}


def detail(api, ref):
    row = work_item(api, ref)
    return {**item_heading(row), "content": extract_content(row)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference")
    ref = reference(parser.parse_args().reference)
    key = stored_key()
    result = detail(lambda path, **params: get(key, path, **params), ref)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (RTError, OSError, ValueError, KeyError, TypeError, HTTPException) as exc:
        sys.exit(str(exc) if isinstance(exc, RTError) else "无法读取工单详情：" + type(exc).__name__)
