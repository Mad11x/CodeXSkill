"""Offline checks for filtering DE4 comments and replies."""
from pathlib import Path
import sys
import unittest
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rt-operation" / "scripts"))
import comments as rt


class CommentTests(unittest.TestCase):
    def setUp(self):
        self.item = {"id": str(uuid4()), "project_id": rt.PROJECT_ID,
                     "identifier": "DE4-123", "name": "Membership benefits"}

    def row(self, text, **fields):
        return dict({"id": str(uuid4()), "issue": self.item["id"], "project": rt.PROJECT_ID,
                     "actor": "reviewer", "created_at": "2026-01-05T08:00:00Z",
                     "comment_html": f"<p>{text}</p>", "project_workflow_changed": True,
                     "comment_reactions": [{"text_label": "Todo"}]}, **fields)

    def query(self, *rows):
        item_path = rt.BASE + "work-items/" + self.item["id"] + "/"
        members = [{"id": "reviewer", "display_name": "Reviewer"}]

        def api(path, **params):
            if path == item_path:
                return self.item
            data = {item_path + "comments/": rows, rt.BASE + "members/": members}[path]
            return {"data": list(data), "next": None}

        return rt.comments(api, (None, self.item["id"]))

    def test_workflow_flag_keeps_todo_and_reply_to_filtered_parent(self):
        first = self.row("Show API errors.", created_at="2026-01-04T01:25:14Z")
        parent = self.row("Applied on test.", project_workflow_changed=False, comment_reactions=[])
        reply = self.row("Move Learn More below the list.", parent_id=parent["id"])
        result = self.query(reply, parent, first)
        self.assertEqual(result["count"], 2)
        self.assertEqual([r["content"] for r in result["comments"]], ["Show API errors.", "Move Learn More below the list."])
        self.assertEqual(result["comments"][1]["reply_to"], "原评论未列出")
        self.assertEqual(result["comments"][1]["author"], "Reviewer")

    def test_standalone_api_markers_are_excluded_before_numbering(self):
        marker = self.row("api")
        reply = self.row("API: Show a retry button on timeout.", parent_id=marker["id"])
        result = self.query(marker, self.row("  Api.  ", project_workflow_changed=False),
                            self.row("Writer comment：<br>API。", comment_reactions=[]), reply)
        self.assertEqual(result["count"], 1)
        only = result["comments"][0]
        self.assertEqual(only["number"], 1)
        self.assertEqual(only["reply_to"], "原评论未列出")
        self.assertEqual(only["content"], "API: Show a retry button on timeout.")

    def test_writer_and_encoded_todo_keep_reply_numbers(self):
        parent = self.row("Writer   comment: Keep the Cancel button.", comment_reactions=[])
        reply = self.row("Make the label clearer.", parent_id=parent["id"],
                         comment_reactions=[{"text_label": "", "reaction": "text:VG9kbw=="}])
        result = self.query(parent, reply)
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["comments"][1]["reply_to"], 1)

    def test_workflow_flag_does_not_admit_unrelated_or_excluded_records(self):
        for row in (
            self.row("  "), self.row("QC"), self.row("Writer comment: Cancelled"),
            self.row("Cancel this Comment.<br>Reason: Duplicate."),
            self.row("[AI CS Wiki Check]", comment_reactions=[]),
            self.row("Writer comment: Previously updated", comment_reactions=[{"text_label": "Revised"}]),
            self.row("Old status", comment_reactions=[{"text_label": "Todo", "is_deleted": True}]),
            self.row("Hidden", is_hidden=True), self.row("Deleted", is_deleted=True),
        ):
            with self.subTest(body=row["comment_html"]):
                self.assertEqual(self.query(row)["count"], 0)

    def test_missing_status_is_reported(self):
        row = self.row("A review comment")
        del row["comment_reactions"]
        with self.assertRaises(rt.RTError):
            self.query(row)


if __name__ == "__main__":
    unittest.main()
