import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import zero_client_update as updates
from test_zero_client_service import ServiceTestCase

NEW = b"the new program" * 1000


def asset(name, data=NEW):
    return {"name": name, "size": len(data), "browser_download_url": updates.DOWNLOADS + "v0.1.9/" + name,
            "digest": "sha256:" + hashlib.sha256(data).hexdigest()}


def release(tag, **extra):
    return {"tag_name": tag, "html_url": "page", "assets": [
        asset("ZeroClient-Setup-0.1.9.exe"), asset("ZeroClient.exe")], **extra}


def serve(data):
    return mock.patch.object(updates, "_open", lambda url, timeout: io.BytesIO(data))


class UpdateTests(unittest.TestCase):
    def look(self, releases, current="0.1.5", how="installed"):
        with serve(json.dumps(releases).encode()):
            return updates.latest_release(current, how)

    def test_picks_the_highest_number_and_the_right_file(self):
        found = self.look([release("v0.1.9"), release("v0.1.10"), release("v0.2.0", draft=True),
                           release("nightly")])
        self.assertEqual((found["tag"], found["latest"]), ("v0.1.10", False))
        self.assertTrue(found["asset"]["name"].startswith("ZeroClient-Setup-"))
        self.assertEqual(self.look([release("v0.1.9")], how="portable")["asset"]["name"], "ZeroClient.exe")

    def test_never_offers_the_same_or_an_older_build(self):
        self.assertTrue(self.look([release("v0.1.9")], current="0.1.9")["latest"])
        self.assertTrue(self.look([release("v0.1.9")], current="0.1.12")["latest"])
        self.assertEqual(self.look([])["tag"], "")

    def download(self, item, data=NEW):
        folder = Path(tempfile.mkdtemp())
        wanted = {"name": item["name"], "size": item["size"], "digest": item["digest"],
                  "url": item["browser_download_url"]}
        with serve(data):
            return folder, updates.download(wanted, folder)

    def test_only_the_published_bytes_from_this_repository_are_kept(self):
        _, path = self.download(asset("ZeroClient.exe"))
        self.assertEqual(path.read_bytes(), NEW)
        for bad in ({"browser_download_url": "https://example.com/ZeroClient.exe"}, {"digest": ""}):
            with self.assertRaises(ValueError):
                self.download({**asset("ZeroClient.exe"), **bad})
        for data in (NEW[:-1], NEW + b"x", b"x" * len(NEW)):
            with self.assertRaisesRegex(ValueError, "damaged"):
                self.download(asset("ZeroClient.exe"), data)

    def test_the_portable_program_is_swapped_and_the_old_one_kept_aside(self):
        folder = Path(tempfile.mkdtemp())
        current, new = folder / "ZeroClient.exe", folder / "ZeroClient.new.exe"
        current.write_text("old")
        new.write_text("new")
        updates.swap_executable(new, current)
        self.assertEqual(current.read_text(), "new")
        self.assertEqual((folder / "ZeroClient.old.exe").read_text(), "old")
        with self.assertRaises(OSError):  # a missing download leaves the program in place
            updates.swap_executable(folder / "missing.exe", current)
        self.assertEqual(current.read_text(), "new")

    def test_source_copies_do_not_update_themselves(self):
        self.assertEqual(updates.kind(), "source")
        with self.assertRaisesRegex(RuntimeError, "source"):
            updates.install({}, "source")


class UpdateButtonTests(ServiceTestCase):
    def test_the_bridge_only_installs_a_newer_build_while_not_fishing(self):
        from zero_client_webview import ZeroClientBridge
        bridge = ZeroClientBridge(self.make())
        self.assertFalse(bridge.install_update()["ok"])
        found = {"tag": "v9.0.0", "latest": False, "url": "page", "asset": {"name": "x"}}
        with mock.patch.object(updates, "latest_release", return_value=found), \
                mock.patch.object(updates, "kind", return_value="installed"), \
                mock.patch.object(updates, "install") as install, \
                mock.patch("threading.Timer"):
            self.assertTrue(bridge.check_updates()["value"]["canInstall"])
            self.assertTrue(bridge.install_update()["ok"])
            install.assert_called_once_with({"name": "x"}, "installed")
            self.assertFalse(bridge._service.updating)  # saying No must not lock fishing
            install.side_effect = lambda *a: self.assertFalse(bridge.install_update()["ok"])
            self.assertTrue(bridge.install_update()["ok"])
            bridge._service.updating = True
            bridge._service.start_fishing()
            self.assertIn("updating", bridge._service.status_text)
            self.assertFalse(bridge._service.fishing)
            bridge._service.updating = False
        bridge._service.settings.check_updates_on_start = False
        self.assertIsNone(bridge.check_updates(True)["value"])


if __name__ == "__main__":
    unittest.main()
