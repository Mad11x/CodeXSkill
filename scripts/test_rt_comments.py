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

    def query(self, *rows, page_size=100):
        item_path = rt.BASE + "work-items/" + self.item["id"] + "/"
        members = [{"id": "reviewer", "display_name": "Reviewer"}]

        def api(path, **params):
            if path == item_path:
                return self.item
            data = {item_path + "comments/": rows, rt.BASE + "members/": members}[path]
            offset = params["offset"]
            end = offset + page_size
            return {"data": list(data[offset:end]), "next": end if end < len(data) else None}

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
                            self.row("Writer comment：<br>API。"), reply)
        self.assertEqual(result["count"], 1)
        only = result["comments"][0]
        self.assertEqual(only["number"], 1)
        self.assertEqual(only["reply_to"], "原评论未列出")
        self.assertEqual(only["content"], "API: Show a retry button on timeout.")

    def test_writer_comments_and_replies_need_their_own_todo_status(self):
        parent = self.row("Writer comment: Review the title.", comment_reactions=[])
        reply = self.row("Keep the current title.", parent_id=parent["id"])
        unlabelled = self.row("WRITER   COMMENT: Todo", parent_id=reply["id"], comment_reactions=[])
        result = self.query(parent, reply, unlabelled)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["comments"][0]["content"], "Keep the current title.")
        self.assertEqual(result["comments"][0]["reply_to"], "原评论未列出")

    def test_writer_text_cannot_replace_a_valid_todo_reaction(self):
        for reactions in (None, [{"reaction": "👍"}], [{"text_label": "Todo later"}],
                          [{"text_label": "Todo", "is_deleted": True}],
                          [{"text_label": "Revised", "reaction": "text:VG9kbw"}]):
            with self.subTest(reactions=reactions):
                row = self.row("Writer comment: Change this label.", comment_reactions=reactions)
                self.assertEqual(self.query(row)["count"], 0)

    def test_explicit_and_encoded_todo_keep_reply_numbers(self):
        parent = self.row("Writer   comment: Keep the Cancel button.",
                          comment_reactions=[{"text_label": "  tOdO  "}])
        reply = self.row("Make the label clearer.", parent_id=parent["id"],
                         comment_reactions=[{"text_label": "", "reaction": "text:VG9kbw=="}])
        result = self.query(parent, reply)
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["comments"][1]["reply_to"], 1)

    def test_cancel_reply_suppresses_todo_parent_across_pages_in_either_order(self):
        apply = self.row("Applied on test.", comment_reactions=[])
        suggestion = self.row("Add a profile link.", parent_id=apply["id"])
        cancel = self.row("Cancel this Comment.<br>Reason: Duplicate.", parent_id=suggestion["id"])
        for rows in ((cancel, suggestion, apply), (apply, suggestion, cancel)):
            with self.subTest(first=rows[0]["id"]):
                result = self.query(*rows, page_size=1)
                self.assertEqual(result["count"], 0)
                self.assertEqual(result["comments"], [])

    def test_cancel_words_and_embedded_mentions_keep_reply_and_parent(self):
        parent = self.row("Check the message.")
        for body in ("Cancel", "Cancelled", "Canceled", "Please do not cancel this comment.",
                     "Example:<br>Cancel this Comment.", "Writer comment: Cancel this Comment.",
                     "Cancel this commentary."):
            with self.subTest(body=body):
                reply = self.row(body, parent_id=parent["id"])
                result = self.query(parent, reply)
                self.assertEqual([r["reply_to"] for r in result["comments"]], [None, 1])

    def test_cancelled_text_is_distinct_from_cancelled_status(self):
        writer = self.row("Writer comment: Cancelled")
        cancelled = self.row("Writer comment: Add a link.", parent_id=writer["id"],
                             comment_reactions=[{"text_label": "Cancelled"}])
        result = self.query(writer, cancelled)
        self.assertEqual([c["content"] for c in result["comments"]], ["Writer comment: Cancelled"])

    def test_only_direct_parent_is_removed_before_numbering(self):
        root = self.row("Check the message.")
        parent = self.row("Writer comment: Add a link.", parent_id=root["id"])
        cancel = self.row("  <strong>CANCEL</strong>  this<br>Comment.", parent_id=parent["id"], comment_reactions=[])
        sibling = self.row("Review the title.", parent_id=root["id"])
        other_reply = self.row("Keep the current text.", parent_id=parent["id"])
        result = self.query(root, parent, cancel, sibling, other_reply)
        self.assertEqual([(c["number"], c["content"], c["reply_to"]) for c in result["comments"]], [
            (1, "Check the message.", None),
            (2, "Review the title.", 1),
            (3, "Keep the current text.", "原评论未列出"),
        ])

    def test_unlinked_hidden_deleted_and_marker_replies_do_not_cancel(self):
        parent = self.row("Keep the Cancel button.")
        result = self.query(parent, self.row("Cancel this Comment."),
                            self.row("Cancel this Comment.", parent_id=parent["id"], is_hidden=True),
                            self.row("Cancel this Comment.", parent_id=parent["id"], is_deleted=True),
                            self.row("API", parent_id=parent["id"]))
        self.assertEqual([c["content"] for c in result["comments"]], ["Keep the Cancel button."])

    def test_workflow_flag_does_not_admit_unrelated_or_excluded_records(self):
        for row in (
            self.row("  "), self.row("QC"), self.row("Writer comment: QC"),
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
