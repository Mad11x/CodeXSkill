"""Offline tests for DE4 API writes. No Keychain, network or real work items."""
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch, MagicMock
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'rt-operation' / 'scripts'))
import rt_work_item as rt
import todo


class TestRT(unittest.TestCase):
    def setUp(self):
        self.key = "offline-test"
        self.module, self.assignee, self.item = (str(uuid4()) for _ in range(3))
        self.data = dict(title="SeniorMatch-SeniorMatch-Test", suggestion="Content: A < B",
                         reason="Make controls easier to find.", before="https://s.utui.cc/u/original",
                         after="https://s.utui.cc/u/edited?a=1&b=2",
                         mockup="https://s.utui.cc/u/test?a=1&b=2", style="Audi")
        self.payload = dict(rt.render(self.data), module_ids=[self.module], assignee_ids=[self.assignee],
                            custom_fields={"p":["flutter"],"c":"ios","s":["sm"]}, state_id="state", type_id="kind")
        self.saved = dict(self.payload, id=self.item, project_id=rt.PROJECT_ID)
        mock = patch("http.client.HTTPSConnection")
        self.addCleanup(mock.stop)
        self.conn = mock.start().return_value

    def reply(self, status, data):
        response = io.BytesIO(json.dumps(data).encode())
        response.status = status
        return response

    def test_cli_check_uses_existing_key_and_no_writes(self):
        with patch.object(rt, "stored_key", return_value=self.key) as read, \
             patch.object(rt, "resolve", return_value=({}, {})) as resolve, \
             patch.object(sys, "argv", ["rt_work_item.py", "--check"]), patch("sys.stdout", io.StringIO()):
            rt.main()
        read.assert_called_once_with()
        resolve.assert_called_once_with(self.key)
        self.conn.request.assert_not_called()
        self.assertIs(rt.stored_key, todo.stored_key)

    def test_de4_priority_uses_project_or_fallback(self):
        kind = str(uuid4())
        project = {"id": rt.PROJECT_ID, "identifier": rt.PROJECT}
        schema = {"type_id": kind, "custom_fields": {},
                  "fields": {"priority": {"default": "type-default", "required": True}}}
        rows = {
            rt.BASE + "work-item-types/": [{"id": kind, "name": "Improvement", "is_default": True}],
            rt.BASE + "states/": [{"id": str(uuid4()), "name": "Todo", "is_default": True}],
            rt.BASE + "members/": [{"id": self.assignee, "display_name": "MadMa"}],
            rt.BASE + "modules/": [{"id": self.module, "name": "Others"}],
        }
        for label, option in rt.FIELDS:
            prop = str(uuid4())
            schema["custom_fields"][prop] = {"id": prop, "type": "OPTION", "display_name": label,
                                               "is_multi": label != "Category"}
            rows[rt.BASE + "work-item-properties/" + prop + "/options/"] = [
                {"id": str(uuid4()), "name": option}]

        for config, expected, source in (
            ({"default_priority": "project-default"}, "project-default", "project"),
            ({}, "yt_128_1", "DE4 fallback"),
            ({"default_priority": None}, "yt_128_1", "DE4 fallback"),
            ({"default_priority": ""}, "yt_128_1", "DE4 fallback"),
            ({"default_priority": "  "}, "yt_128_1", "DE4 fallback"),
        ):
            with self.subTest(config=config), \
                 patch.object(rt, "get", side_effect=[dict(project, **config), schema]), \
                 patch.object(rt, "pages", side_effect=lambda api, path: rows[path]):
                payload, info = rt.resolve(self.key)
                self.assertEqual(payload["priority"], expected)
                self.assertEqual(info["priority"], expected)
                self.assertEqual(info["priority_source"], source)
        self.conn.request.assert_not_called()

    def test_render(self):
        self.assertEqual(self.payload['name'], "SeniorMatch-Test")
        html = self.payload["description_html"]
        self.assertIn("<p>Content: A &lt; B</p>", html)
        self.assertIn('Before: <a href="https://s.utui.cc/u/original">', html)
        edited = "https://s.utui.cc/u/edited?a=1&amp;b=2"
        self.assertIn(f'</p><p>After: <a href="{edited}">{edited}</a></p><p>Mockup from ChatGPT: ', html)
        self.assertIn('href="https://s.utui.cc/u/test?a=1&amp;b=2"', html)
        for change in (dict(before="javascript:alert(1)"), dict(title="x"*244)):
            with self.assertRaises(rt.RTError):
                rt.render(dict(self.data, **change))

    def test_multiple_after_links_have_separate_lines_in_order(self):
        urls = [self.data["after"], "https://s.utui.cc/u/photos", "https://s.utui.cc/u/video"]
        html = rt.render(dict(self.data, after=urls))["description_html"]
        first = "https://s.utui.cc/u/edited?a=1&amp;b=2"
        links = "".join(f'<br><a href="{u}">{u}</a>' for u in (first, *urls[1:]))
        self.assertEqual(html.count("<p>After:"), 1)
        self.assertIn(f"<p>After:{links}</p><p>Mockup from ChatGPT: ", html)
        self.assertIn("<p>Content: A &lt; B</p>", html)
        self.assertEqual(rt.render(dict(self.data, after=urls[:1])), rt.render(self.data))

    def test_invalid_after_list_rejects_entire_request(self):
        valid = self.data["after"]
        bad_items = ("XXX", "", None, 42, [valid], "http://example.com/photo", "https://user@host/image",
                     valid + "\nhttps://s.utui.cc/u/second", self.data["before"], self.data["mockup"], valid)
        for after in [[], ["XXX"], *([valid, bad] for bad in bad_items)]:
            with self.subTest(after=after), self.assertRaises(rt.RTError):
                rt.render(dict(self.data, after=after))

    def test_long_reason_is_preserved_and_escaped(self):
        reason = ('Users looking for the U.S. Virgin Islands may start by typing "U.S." '
                  'If the United States appears first, they may select the wrong dialing code.')
        html = rt.render(dict(self.data, reason=reason))["description_html"]
        self.assertIn("<p>Reason: " + reason.replace('"', "&quot;") + "</p>", html)

    def test_reason_requires_one_unprefixed_line(self):
        for reason in ("", "   ", "First line\nSecond line", "Reason: Already labeled", "reason : Duplicate"):
            with self.subTest(reason=reason), self.assertRaises(rt.RTError):
                rt.render(dict(self.data, reason=reason))

    def test_text_only_and_opt_out(self):
        data = dict(self.data, before="XXX", after="XXX", mockup="XXX")
        for request in (data, {k:v for k,v in data.items() if k != "after"}):
            self.assertIn("<p>Before: XXX</p><p>After: XXX</p>", rt.render(request)["description_html"])
        self.assertIn("<p>After: XXX</p>", rt.render(dict(self.data, after="XXX"))["description_html"])

    def test_after_must_be_a_separate_image(self):
        for after in (self.data["before"], self.data["mockup"], "/tmp/edited.png", "javascript:alert(1)", ""):
            with self.subTest(after=after), self.assertRaises(rt.RTError):
                rt.render(dict(self.data, after=after))
        with self.assertRaises(rt.RTError):
            rt.render({k:v for k,v in self.data.items() if k != "after"})

    def test_create_and_verify(self):
        verified = dict(self.saved, custom_fields={k: {"value": v} for k,v in self.payload["custom_fields"].items()})
        self.conn.getresponse.side_effect = [self.reply(201, {"id":self.item}), self.reply(200,verified)]
        result = rt.submit(self.key, self.payload)
        self.assertTrue(result["url"].endswith("/issues/"+self.item))
        self.assertNotIn("warning",result)
        create, verify = self.conn.request.call_args_list
        self.assertEqual(create.args, ("POST","/api/v2/"+rt.ITEMS))
        self.assertEqual(verify.args[0], "GET")
        for req in (create, verify):
            self.assertEqual(req.kwargs["headers"]["X-Api-Key"], self.key)
            self.assertNotIn("Cookie",req.kwargs["headers"])
        self.assertEqual(json.loads(create.kwargs["body"]), self.payload)
        self.assertNotIn(self.key, str(result))

    def test_module_link_on_saved_item(self):
        self.conn.getresponse.side_effect = [self.reply(201,self.saved),self.reply(200,dict(self.saved,module_ids=[])),
                                             self.reply(204,None),self.reply(200,self.saved)]
        self.assertNotIn("warning",rt.submit(self.key,self.payload))
        link = self.conn.request.call_args_list[2]
        self.assertEqual(link.args, ("POST", "/api/v2/"+rt.BASE+"modules/"+self.module+"/work-items/"))
        self.assertEqual(json.loads(link.kwargs["body"]),{"add":[self.item]})

    def test_post_failure_no_retry(self):
        for status in (401,403,500,302):
            self.conn.reset_mock()
            self.conn.getresponse.return_value = self.reply(status, {"message":self.key})
            with self.assertRaises(rt.RTError) as err:
                rt.submit(self.key,self.payload)
            self.assertNotIn(self.key, str(err.exception))
            self.conn.request.assert_called_once()
        self.conn.reset_mock()
        self.conn.getresponse.side_effect = TimeoutError
        with self.assertRaisesRegex(rt.RTError, "unconfirmed"):
            rt.submit(self.key,self.payload)
        self.conn.request.assert_called_once()

    def test_created_but_unverified(self):
        self.conn.getresponse.side_effect = [self.reply(201,self.saved), self.reply(403,{})]
        result = rt.submit(self.key,self.payload)
        self.assertIn(self.item,result["url"])
        self.assertIn("403",result["warning"])
        self.assertEqual([r.args[0] for r in self.conn.request.call_args_list],["POST","GET"])

    def test_invalid_write_and_ambiguous_user(self):
        for path in ("https://outside.invalid/",rt.BASE+"members/",rt.BASE+"modules/../work-items/"):
            with self.assertRaises(rt.RTError):
                rt.post(self.key,path,{})
        with self.assertRaises(rt.RTError):
            rt.named([dict(id=str(uuid4()), display_name="MadMa") for _ in range(2)],"display_name","MadMa")
        self.conn.request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
