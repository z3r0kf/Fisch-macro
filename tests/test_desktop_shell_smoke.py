import sys
import tkinter as tk
import unittest


@unittest.skipUnless(sys.platform == "win32", "Windows desktop shell smoke test")
class DesktopShellSmokeTests(unittest.TestCase):
    def test_shell_builds_all_navigation_pages_without_first_run_prompts(self):
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError as exc:
            self.skipTest(f"Tk desktop session unavailable: {exc}")

        from main import ZeroClient

        app = None
        try:
            app = ZeroClient(root)
            root.update_idletasks()
            self.assertEqual(len(app.pages.tabs()), 14)
            self.assertEqual(
                set(app.automation_detail_pages),
                {
                    "Auto Fishing", "Auto Aquarium", "Auto Totems",
                    "Auto Potions", "Appraisal", "Weather & Session",
                    "Discord & Reports",
                },
            )
            self.assertIsNotNone(app.nav_frame)
            self.assertIsNotNone(app.drawer)
        finally:
            if app is not None:
                app.close()
            elif root.winfo_exists():
                root.destroy()


if __name__ == "__main__":
    unittest.main()
