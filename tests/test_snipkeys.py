"""Logic tests — run anywhere (no Windows needed):

    python -m unittest discover -s tests -v      (or: pytest tests)
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.clipboard_html import build_cf_html, html_to_plain_text, parse_cf_html
from app.snippets import Snippet, starter_snippets
from app.storage import Store
from app.triggers import (AbbreviationBuffer, key_name_to_char,
                          validate_abbreviation, validate_hotkey)


def feed_all(buf, text):
    result = None
    for ch in text:
        result = buf.feed(ch) or result
    return result


class TestCfHtml(unittest.TestCase):
    def test_offsets_ascii(self):
        frag = "<b>Hello</b> world"
        payload = build_cf_html(frag)
        self.assertEqual(parse_cf_html(payload), frag)
        header = payload.split(b"<html>")[0].decode()
        vals = dict(line.split(":", 1) for line in header.strip().split("\r\n"))
        self.assertEqual(int(vals["StartHTML"]), payload.index(b"<html>"))
        self.assertEqual(int(vals["EndHTML"]), len(payload))
        self.assertEqual(payload[int(vals["StartFragment"]):int(vals["EndFragment"])],
                         frag.encode())

    def test_offsets_non_ascii_byte_offsets(self):
        # é = 2 bytes, — = 3 bytes, emoji = 4 bytes in UTF-8: offsets must be bytes.
        frag = "<p>Café — שלום 🎉 <a href='https://transformaiton.com'>site</a></p>"
        payload = build_cf_html(frag)
        self.assertEqual(parse_cf_html(payload), frag)
        header = payload.split(b"<html>")[0].decode()
        vals = dict(line.split(":", 1) for line in header.strip().split("\r\n"))
        start, end = int(vals["StartFragment"]), int(vals["EndFragment"])
        self.assertEqual(end - start, len(frag.encode("utf-8")))
        self.assertGreater(end - start, len(frag))  # proves byte, not char, offsets

    def test_parse_real_world_shape(self):
        # Shape Outlook/Chrome produce: extra SourceURL line, markers present.
        frag = '<span style="color:red">Hi</span>'
        payload = build_cf_html(frag).replace(
            b"Version:0.9\r\n", b"Version:0.9\r\nSourceURL:https://example.com\r\n")
        # Offsets are now stale by the inserted line; marker fallback must save us.
        self.assertEqual(parse_cf_html(payload), frag)

    def test_parse_empty_and_garbage(self):
        self.assertEqual(parse_cf_html(b""), "")
        self.assertEqual(parse_cf_html(""), "")

    def test_html_to_plain(self):
        html = ('<div>Best regards,<br><b>Royal Dean</b><br>'
                '<a href="https://transformaiton.com">transformaiton.com</a></div>'
                '<p>Second&nbsp;para</p><ul><li>One</li><li>Two</li></ul>')
        text = html_to_plain_text(html)
        self.assertIn("Royal Dean", text)
        self.assertIn("https://transformaiton.com", text)
        self.assertIn("- One", text)
        self.assertNotIn("<", text)


class TestAbbreviationBuffer(unittest.TestCase):
    def test_simple_match(self):
        buf = AbbreviationBuffer(["111", ";;sig"])
        self.assertEqual(feed_all(buf, "call 111"), "111")

    def test_no_partial_match(self):
        buf = AbbreviationBuffer(["111"])
        self.assertIsNone(feed_all(buf, "11"))
        self.assertIsNone(feed_all(buf, "2"))

    def test_longest_match_wins(self):
        buf = AbbreviationBuffer(["sig", ";;sig", "g"])
        self.assertEqual(feed_all(buf, ";;sig"), ";;sig")

    def test_backspace_edits_buffer(self):
        buf = AbbreviationBuffer([";;sig"])
        feed_all(buf, ";;sif")
        buf.backspace()
        self.assertEqual(buf.feed("g"), ";;sig")

    def test_backspace_past_start_is_safe(self):
        buf = AbbreviationBuffer(["111"])
        buf.backspace(); buf.backspace()
        self.assertEqual(feed_all(buf, "111"), "111")

    def test_reset(self):
        buf = AbbreviationBuffer(["111"])
        feed_all(buf, "11")
        buf.reset()
        self.assertIsNone(buf.feed("1"))

    def test_buffer_cleared_after_match_no_double_fire(self):
        buf = AbbreviationBuffer(["111"])
        self.assertEqual(feed_all(buf, "111"), "111")
        self.assertIsNone(buf.feed("1"))  # pasted output must not re-trigger

    def test_timeout_expires_stale_buffer(self):
        now = [1000.0]
        buf = AbbreviationBuffer(["111"], timeout=8.0, clock=lambda: now[0])
        feed_all(buf, "11")
        now[0] += 60  # clicked elsewhere, came back later
        self.assertIsNone(buf.feed("1"))

    def test_validate(self):
        self.assertTrue(validate_abbreviation(";;name")[0])
        ok, warn = validate_abbreviation("111")
        self.assertTrue(ok)
        self.assertIn("9111", warn)          # short/numeric warning present
        self.assertFalse(validate_abbreviation("x")[0])
        self.assertFalse(validate_abbreviation("has space")[0])


class TestHotkeys(unittest.TestCase):
    def test_valid(self):
        for raw, norm in [("ctrl+f1", "ctrl+f1"), ("Alt+1", "alt+1"),
                          ("ctrl+shift+L", "ctrl+shift+l"),
                          ("shift+ctrl+l", "ctrl+shift+l"),
                          ("control+alt+s", "ctrl+alt+s"), ("win+shift+9", "shift+win+9")]:
            ok, normalized, _ = validate_hotkey(raw)
            self.assertTrue(ok, raw)
            self.assertEqual(normalized, norm)

    def test_reserved_blocked(self):
        for raw in ["ctrl+c", "ctrl+v", "ctrl+x", "ctrl+z", "ctrl+a", "ctrl+s",
                    "alt+f4", "ctrl+alt+delete", "win+l"]:
            ok, _, msg = validate_hotkey(raw)
            self.assertFalse(ok, raw)
            self.assertIn("reserved", msg)

    def test_invalid(self):
        for raw in ["", "l", "1", "ctrl+", "ctrl+banana", "ctrl+a+b"]:
            self.assertFalse(validate_hotkey(raw)[0], raw)

    def test_key_name_to_char(self):
        self.assertEqual(key_name_to_char("a"), "a")
        self.assertEqual(key_name_to_char("a", shift=True), "A")
        self.assertEqual(key_name_to_char(";"), ";")
        self.assertEqual(key_name_to_char("1", shift=True), "!")
        self.assertEqual(key_name_to_char("space"), " ")
        self.assertIsNone(key_name_to_char("enter"))


class TestStorage(unittest.TestCase):
    def test_first_run_starters_and_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snippets.json"
            store = Store.load(path)
            triggers = {s.trigger for s in store.snippets}
            self.assertTrue({"111", "222", ";;name", ";;site", ";;net", ";;book",
                             ";;linkedin", ";;sig", ";;lead", ";;job", "ctrl+f1"} <= triggers)
            phone = next(s for s in store.snippets if s.trigger == "111")
            # Personal data is NOT in code — it comes from the local profile.
            self.assertEqual(phone.content, "{{profile.phone}}")
            # Round-trip through disk.
            store.snippets.append(Snippet(name="Test", trigger=";;t", content="héllo 🎉"))
            store.settings["paused"] = True
            store.save()
            again = Store.load(path)
            self.assertEqual(len(again.snippets), len(store.snippets))
            self.assertTrue(again.settings["paused"])
            self.assertEqual(again.snippets[-1].content, "héllo 🎉")
            # No temp files left behind by atomic write.
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["snippets.json"])

    def test_export_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store.load(Path(tmp) / "a.json")
            backup = Path(tmp) / "backup.json"
            store.export_to(backup)
            restored = Store.import_from(backup, target=Path(tmp) / "b.json")
            self.assertEqual([s.trigger for s in restored.snippets],
                             [s.trigger for s in store.snippets])
            with self.assertRaises(ValueError):
                bad = Path(tmp) / "bad.json"
                bad.write_text(json.dumps({"nope": 1}))
                Store.import_from(bad, target=Path(tmp) / "c.json")

    def test_duplicate_and_prefix_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store.load(Path(tmp) / "s.json")
            dupe = Snippet(name="Copy", trigger="111", content="x")
            self.assertIsNotNone(store.duplicate_trigger(dupe))
            prefix = Snippet(name="Longer", trigger="1111", content="x")
            self.assertEqual([s.trigger for s in store.prefix_conflicts(prefix)], ["111"])

    def test_starters_use_profile_variables_not_personal_data(self):
        by_trigger = {s.trigger: s for s in starter_snippets()}
        self.assertEqual(by_trigger["222"].content, "{{profile.full_address}}")
        self.assertEqual(by_trigger[";;linkedin"].content, "{{profile.linkedin}}")
        self.assertEqual(by_trigger[";;name"].content, "{{profile.full_name}}")
        self.assertEqual(by_trigger[";;cta"].content, "310-894-6460")  # public CTA
        self.assertEqual(by_trigger[";;sig"].content_type, "html")
        self.assertIn("{{profile.full_name}}",
                      by_trigger[";;sig"].effective_plain_text())


if __name__ == "__main__":
    unittest.main()
