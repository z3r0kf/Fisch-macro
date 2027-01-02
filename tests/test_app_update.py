import ast
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import zero_client_boot as boot
import zero_client_update as updates
from test_update import UpdateTests, asset, release

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import make_app_update  # noqa: E402


class AppUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        patch = mock.patch.object(boot, "HOME", self.folder / "app")
        patch.start()
        self.addCleanup(patch.stop)
        boot._unconfirmed = False

    def unpack(self, build=9):
        return updates.unpack_app(make_app_update.make(build, self.folder / "zip"), build)

    def test_the_zip_holds_the_app_and_its_page_but_not_the_loader(self):
        target = self.unpack()
        self.assertTrue((target / "web" / "index.html").is_file())
        self.assertTrue((target / "zero_client_service.py").is_file())
        self.assertFalse((target / "zero_client_boot.py").exists())
        self.assertEqual((target / "zero_client_build.py").read_text(), "BUILD = 9\n")

    def test_a_newer_copy_is_used_and_a_newer_installer_beats_it(self):
        target = self.unpack()
        self.assertIsNone(boot.choose(9))
        self.assertIsNone(boot.choose(12))
        self.assertEqual(boot.choose(5), target)
        boot.write_pointer({**boot.read_pointer(), "runtime": boot.RUNTIME + 1})
        self.assertIsNone(boot.choose(5))

    def test_a_copy_that_never_shows_its_window_is_given_up_on(self):
        self.unpack()
        self.assertIsNotNone(boot.choose(5))
        self.assertIsNotNone(boot.choose(5))
        self.assertIsNone(boot.choose(5))

    def test_a_working_copy_is_kept_and_older_ones_removed(self):
        old, new = self.unpack(8), self.unpack(9)
        boot.choose(5)
        boot.confirm()
        self.assertTrue(boot.read_pointer()["confirmed"])
        self.assertFalse(old.exists())
        for _ in range(4):
            self.assertEqual(boot.choose(5), new)

    def test_unsafe_or_incomplete_updates_change_nothing(self):
        for names in (["../evil.py"], ["C:/evil.py"], ["zero_client_webview.py"]):
            archive = self.folder / "bad.zip"
            with zipfile.ZipFile(archive, "w") as packed:
                for name in names:
                    packed.writestr(name, "x")
            with self.assertRaises(ValueError):
                updates.unpack_app(archive, 9)
        self.assertEqual(boot.read_pointer(), {})
        self.assertFalse((self.folder / "evil.py").exists())

    def test_the_small_download_is_preferred_when_the_program_can_run_it(self):
        look = UpdateTests().look
        small = asset(f"ZeroClient-App-r{boot.RUNTIME}-0.1.9.zip")
        found = release("v0.1.9")
        found["assets"].append(small)
        for how in ("installed", "portable"):
            result = look([found], how=how)
            self.assertEqual((result["asset"]["name"], result["appOnly"]), (small["name"], True))
        small["name"] = f"ZeroClient-App-r{boot.RUNTIME + 1}-0.1.9.zip"
        result = look([found])
        self.assertTrue(result["asset"]["name"].endswith(".exe"))
        self.assertFalse(result["appOnly"])

    def test_new_imports_need_a_new_installer(self):
        """An update cannot bring modules the installed program was not built with.
        If this fails, raise zero_client_boot.RUNTIME and add the module here."""
        local = {p.stem for p in ROOT.glob("*.py")}
        used = set()
        for path in ROOT.glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    used.update(a.name for a in node.names)
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    used.add(node.module)
        self.assertEqual({n for n in used if n.split(".")[0] not in local} - BUNDLED, set())


BUNDLED = {
    "PIL",
    "__future__",
    "atexit",
    "base64",
    "collections",
    "collections.abc",
    "contextlib",
    "ctypes",
    "dataclasses",
    "datetime",
    "enum",
    "hashlib",
    "importlib.util",
    "io",
    "json",
    "keyboard",
    "keyring",
    "logging",
    "logging.handlers",
    "math",
    "mss",
    "ntpath",
    "numpy",
    "os",
    "pathlib",
    "platform",
    "pynput.keyboard",
    "pynput.mouse",
    "queue",
    "re",
    "shutil",
    "statistics",
    "subprocess",
    "sys",
    "tempfile",
    "threading",
    "time",
    "typing",
    "urllib.error",
    "urllib.parse",
    "urllib.request",
    "webbrowser",
    "webview",
    "zipfile",
}

if __name__ == "__main__":
    unittest.main()
