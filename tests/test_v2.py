"""v2 tests: profiles, template variables, fill server, ALO, update.

    python -m unittest discover -s tests -v
"""
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import alo
from app.fill_server import FillServer, format_fill_report, generate_token
from app.profiles import Profile, ProfileStore, resolve_templates
from app.storage import Store, export_backup, import_backup
from app.update import check_for_update, is_newer, parse_semver


def sample_profile() -> Profile:
    return Profile(name="Personal", first_name="Test", last_name="Person",
                   email="test@example.com", phone="555-0100",
                   linkedin="https://linkedin.com/in/testperson",
                   street_address="1 Main St", address_line2="Apt 4",
                   city="Springfield", state="CA", zip="90001",
                   country="USA", company="Example Co", job_title="Tester")


class TestProfile(unittest.TestCase):
    def test_full_name_and_address_auto(self):
        p = sample_profile()
        self.assertEqual(p.full_name, "Test Person")
        self.assertEqual(p.full_address,
                         "1 Main St, Apt 4, Springfield, CA 90001, USA")

    def test_full_address_partial(self):
        p = Profile(city="Springfield", state="CA")
        self.assertEqual(p.full_address, "Springfield, CA")
        self.assertEqual(Profile().full_address, "")
        self.assertEqual(Profile(first_name="Test").full_name, "Test")

    def test_missing_and_completeness(self):
        p = Profile(first_name="Test")
        self.assertIn("email", p.missing())
        self.assertNotIn("full_address", sample_profile().missing())
        filled, total = sample_profile().completeness()
        self.assertGreater(filled, 8)
        self.assertEqual(total, 19)

    def test_store_round_trip_and_multi_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "profiles.json"
            store = ProfileStore.load(path)
            self.assertEqual(len(store.profiles), 1)  # Personal created
            store.active.first_name = "Test"
            store.save()
            job = store.add("Job hunt")
            self.assertEqual(store.active.name, "Job hunt")
            again = ProfileStore.load(path)
            self.assertEqual([p.name for p in again.profiles],
                             ["Personal", "Job hunt"])
            self.assertEqual(again.active.id, job.id)
            self.assertEqual(again.profiles[0].first_name, "Test")
            # Duplicate + delete; never delete the last one.
            clone = again.duplicate(job.id)
            self.assertEqual(clone.name, "Job hunt copy")
            self.assertTrue(again.delete(clone.id))
            self.assertTrue(again.delete(job.id))
            self.assertFalse(again.delete(again.profiles[0].id))
            self.assertEqual(len(again.profiles), 1)

    def test_values_for_extension(self):
        values = sample_profile().values()
        self.assertEqual(values["full_name"], "Test Person")
        self.assertEqual(values["profile_name"], "Personal")
        self.assertIn("full_address", values)


class TestTemplates(unittest.TestCase):
    def test_resolve(self):
        text, missing = resolve_templates(
            "Call {{profile.phone}} — {{ profile.full_name }}",
            sample_profile())
        self.assertEqual(text, "Call 555-0100 — Test Person")
        self.assertEqual(missing, [])

    def test_missing_blocks_and_reports(self):
        text, missing = resolve_templates("{{profile.phone}}", Profile())
        self.assertEqual(missing, ["phone"])
        self.assertIn("{{profile.phone}}", text)  # left in place; engine blocks

    def test_aliases_and_unknown(self):
        text, missing = resolve_templates(
            "{{profile.name}} {{profile.address}} {{profile.banana}}",
            sample_profile())
        self.assertIn("Test Person", text)
        self.assertIn("1 Main St", text)
        self.assertEqual(missing, ["banana"])

    def test_no_profile(self):
        _text, missing = resolve_templates("{{profile.email}}", None)
        self.assertEqual(missing, ["email"])

    def test_plain_text_untouched(self):
        text, missing = resolve_templates("hello {world}", sample_profile())
        self.assertEqual((text, missing), ("hello {world}", []))


class TestFillServer(unittest.TestCase):
    def setUp(self):
        self.results = []
        self.token = generate_token()
        self.server = FillServer(
            token=self.token, port=0,
            profile_provider=lambda: (sample_profile().values(), False),
            on_result=self.results.append)
        self.assertTrue(self.server.start())
        self.base = f"http://127.0.0.1:{self.server.port}"

    def tearDown(self):
        self.server.stop()

    def request(self, path, token="__default__", data=None, origin=None):
        headers = {"Content-Type": "application/json"}
        if token == "__default__":
            headers["X-SnipKeys-Token"] = self.token
        elif token:
            headers["X-SnipKeys-Token"] = token
        if origin:
            headers["Origin"] = origin
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(data).encode() if data is not None else None,
            headers=headers, method="POST" if data is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read()), resp.headers
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read()), exc.headers

    def test_health_requires_token(self):
        self.assertEqual(self.request("/health", token=None)[0], 401)
        self.assertEqual(self.request("/health", token="wrong")[0], 401)
        status, body, _ = self.request("/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["app"], "TNet SnipKeys")

    def test_profile_requires_token(self):
        # The critical one: a random website must not read the profile.
        self.assertEqual(self.request("/profile", token=None,
                                      origin="https://evil.example")[0], 401)
        status, body, _ = self.request("/profile")
        self.assertEqual(status, 200)
        self.assertEqual(body["profile"]["email"], "test@example.com")

    def test_cors_only_for_extension_origins(self):
        _s, _b, headers = self.request(
            "/health", origin="chrome-extension://abc123")
        self.assertEqual(headers.get("Access-Control-Allow-Origin"),
                         "chrome-extension://abc123")
        _s, _b, headers = self.request("/health", origin="https://evil.example")
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))

    def test_command_queue_and_result_round_trip(self):
        # Poll in a thread (long-poll), then queue from the "app" side.
        got = {}

        def poll():
            got["resp"] = self.request("/command?wait=5")

        thread = threading.Thread(target=poll)
        thread.start()
        # Give the poll a moment to register, then queue.
        for _ in range(100):
            if self.server.extension_connected():
                break
            threading.Event().wait(0.02)
        self.assertTrue(self.server.extension_connected())
        command_id = self.server.queue_fill(sample_profile().values())
        thread.join(timeout=5)
        status, body, _ = got["resp"]
        self.assertEqual(status, 200)
        self.assertEqual(body["command"]["id"], command_id)
        self.assertEqual(body["command"]["type"], "fill")
        self.assertEqual(body["command"]["profile"]["first_name"], "Test")
        # Extension posts the result back.
        status, _b, _h = self.request("/result", data={
            "id": command_id,
            "report": {"filled": [{"label": "Email", "key": "email"}],
                       "skipped": [], "noValue": []}})
        self.assertEqual(status, 200)
        self.assertEqual(len(self.results), 1)
        self.assertEqual(self.results[0]["id"], command_id)

    def test_command_timeout_returns_null(self):
        status, body, _ = self.request("/command?wait=0.1")
        self.assertEqual((status, body), (200, {"command": None}))

    def test_result_requires_token(self):
        self.assertEqual(self.request("/result", token=None,
                                      data={"id": "x"})[0], 401)
        self.assertEqual(self.results, [])


class TestFormatReport(unittest.TestCase):
    def test_summary(self):
        text = format_fill_report({
            "filled": [{"label": "First name", "key": "first_name"},
                       {"label": "Email", "key": "email"}],
            "skipped": [{"label": "Phone", "key": "phone",
                         "reason": "already-filled"}],
            "noValue": [{"label": "GitHub", "key": "github"}]})
        self.assertIn("Filled 2 fields", text)
        self.assertIn("skipped 1 already filled", text)
        self.assertIn("GitHub", text)

    def test_error_report(self):
        self.assertIn("Couldn't fill",
                      format_fill_report({"error": "chrome:// page"}))


class TestAloParser(unittest.TestCase):
    def test_core_commands(self):
        self.assertEqual(alo.parse_command("fill this page")["action"], "fill")
        self.assertEqual(alo.parse_command("Fill the form please")["action"],
                         "fill")
        self.assertEqual(alo.parse_command("what's missing in my profile")
                         ["action"], "missing")
        self.assertEqual(alo.parse_command("help")["action"], "help")
        self.assertEqual(alo.parse_command("pause")["action"], "pause")
        self.assertEqual(alo.parse_command("resume")["action"], "resume")
        self.assertEqual(alo.parse_command("list shortcuts")["action"], "list")
        self.assertEqual(alo.parse_command("variables")["action"], "variables")

    def test_set_field(self):
        cmd = alo.parse_command("my linkedin is https://linkedin.com/in/tester")
        self.assertEqual(cmd, {"action": "set_field", "key": "linkedin",
                               "value": "https://linkedin.com/in/tester"})
        cmd = alo.parse_command("set my email to test@example.com")
        self.assertEqual((cmd["key"], cmd["value"]),
                         ("email", "test@example.com"))
        cmd = alo.parse_command("my phone number is 555-0100")
        self.assertEqual(cmd["key"], "phone")
        cmd = alo.parse_command("my city is Springfield")
        self.assertEqual((cmd["key"], cmd["value"]), ("city", "Springfield"))

    def test_add_snippet(self):
        cmd = alo.parse_command("add shortcut ;;thanks = Thank you so much!")
        self.assertEqual(cmd["action"], "add_snippet")
        self.assertEqual(cmd["trigger"], ";;thanks")
        self.assertEqual(cmd["content"], "Thank you so much!")

    def test_unknown_is_honest(self):
        self.assertEqual(alo.parse_command("write me a poem about soup")
                         ["action"], "unknown")
        self.assertIn("fill this page", alo.unknown_reply())


class TestUpdate(unittest.TestCase):
    def test_semver(self):
        self.assertEqual(parse_semver("2.0.0"), (2, 0, 0))
        self.assertTrue(is_newer("2.1.0", "2.0.0"))
        self.assertTrue(is_newer("v3", "2.9.9"))
        self.assertFalse(is_newer("2.0.0", "2.0.0"))
        self.assertFalse(is_newer("1.9.9", "2.0.0"))

    def test_check_newer_latest_unreachable(self):
        newer = check_for_update(
            fetcher=lambda url: b'{"version": "2.1.0"}', local="2.0.0")
        self.assertEqual(newer["status"], "newer")
        self.assertIn("2.1.0", newer["message"])
        latest = check_for_update(
            fetcher=lambda url: b'{"version": "2.0.0"}', local="2.0.0")
        self.assertEqual(latest["status"], "latest")

        def boom(url):
            raise OSError("no internet")

        down = check_for_update(fetcher=boom, local="2.0.0")
        self.assertEqual(down["status"], "unreachable")
        self.assertIn("v2.0.0", down["message"])


class TestBackupWithProfiles(unittest.TestCase):
    def test_round_trip_includes_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            store = Store.load(tmp / "snippets.json")
            profiles = ProfileStore.load(tmp / "profiles.json")
            profiles.active.first_name = "Test"
            profiles.save()
            backup = tmp / "backup.json"
            export_backup(store, profiles, backup)
            restored_store, profiles_data = import_backup(
                backup, target=tmp / "restored.json")
            self.assertEqual(len(restored_store.snippets), len(store.snippets))
            restored_profiles = ProfileStore.from_dict(
                profiles_data, path=tmp / "rp.json")
            self.assertEqual(restored_profiles.active.first_name, "Test")

    def test_old_v1_backup_still_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            store = Store.load(tmp / "snippets.json")
            old = tmp / "old-backup.json"
            store.export_to(old)  # v1 shape: snippets only
            _store, profiles_data = import_backup(old, target=tmp / "r.json")
            self.assertIsNone(profiles_data)


if __name__ == "__main__":
    unittest.main()
