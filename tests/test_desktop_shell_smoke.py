import gc
import sys
import tkinter as tk
from tkinter import ttk
import unittest


@unittest.skipUnless(sys.platform == "win32", "Windows desktop shell smoke test")
class DesktopShellSmokeTests(unittest.TestCase):
    def test_shell_builds_all_navigation_pages_without_first_run_prompts(self):
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError as exc:
            self.skipTest(f"Tk desktop session unavailable: {exc}")

        import main
        from main import ZeroClient
        from rod_profiles import RodProfile

        class FakeKeyboard:
            def __init__(self):
                self.bindings = []
            def add_hotkey(self, key, callback, **kwargs):
                self.bindings.append((key, callback, kwargs))
                return len(self.bindings)
            def remove_hotkey(self, binding):
                return None

        real_keyboard = main.keyboard
        main.keyboard = FakeKeyboard()
        app = None
        try:
            app = ZeroClient(root)
            root.update_idletasks()
            self.assertEqual(len(app.pages.tabs()), 16)
            self.assertEqual(
                set(app.automation_detail_pages),
                {
                    "Auto Fishing", "Auto Aquarium", "Auto Totems",
                    "Auto Potions", "Fish Appraisal", "Treasure Appraisal",
                    "Weather", "Disconnect & Reconnect", "Discord & Reports",
                },
            )
            self.assertIsNotNone(app.nav_frame)
            self.assertIsNotNone(app.log_view)
            self.assertEqual(str(app.log_view.cget("state")), "disabled")
            self.assertIsNotNone(app.log_count_label)
            self.assertIsNotNone(app.drawer)
            nav_labels = [
                child.cget("text") for child in app.nav_frame.winfo_children()
                if isinstance(child, ttk.Button)
            ]
            self.assertEqual(
                nav_labels[:7],
                ["DASHBOARD", "AUTOMATIONS", "CAPTURE", "SETTINGS",
                 "STATISTICS", "LOGS", "ROD PROFILES"],
            )
            fishing_page = app.automation_detail_pages["Auto Fishing"]
            action_frame = next(
                child for child in fishing_page.winfo_children()
                if any(isinstance(item, ttk.Button) for item in child.winfo_children())
            )
            action_buttons = [
                item for item in action_frame.winfo_children()
                if isinstance(item, ttk.Button)
            ]
            self.assertEqual(len(action_buttons), 4)
            self.assertEqual(
                {(int(item.grid_info()["row"]), int(item.grid_info()["column"]))
                 for item in action_buttons},
                {(0, 0), (0, 1), (1, 0), (1, 1)},
            )

            app.rod_profiles = [RodProfile("No Shake Test Rod", shake_required=False)]
            app.rod_profile_store.save(app.rod_profiles)
            app.active_rod_profile_name = "No Shake Test Rod"
            app.active_rod_profile_var.set(app.active_rod_profile_name)

            app._open_rod_setup_wizard()
            wizard = app._rod_wizard_window
            root.update_idletasks()

            def advance_wizard():
                footer = wizard.winfo_children()[-1]
                next_button = next(
                    child for child in footer.winfo_children()
                    if isinstance(child, ttk.Button) and child.cget("text") == "NEXT"
                )
                next_button.invoke()
                root.update_idletasks()

            advance_wizard()  # Profile step -> calibration stage step.
            body = wizard.winfo_children()[1]
            stage_selector = next(
                child for child in body.winfo_children()
                if isinstance(child, ttk.Combobox)
            )
            self.assertNotIn("shake", tuple(stage_selector.cget("values")))
            for _ in range(3):
                advance_wizard()
            self.assertEqual(app.calibration_stage_var.get(), "rod_identity")
            self.assertTrue(any(
                isinstance(child, ttk.Button) and child.cget("text") == "FINISH"
                for child in wizard.winfo_children()[-1].winfo_children()
            ))
            wizard.destroy()
        finally:
            if app is not None:
                app.close()
                app = None
            elif root.winfo_exists():
                root.destroy()
            main.keyboard = real_keyboard
            # Tk variables/widgets must be finalized on the thread that owns
            # the Tcl interpreter. Collect the destroyed shell here, before
            # any unrelated worker-thread teardown can trigger cyclic GC.
            gc.collect()


if __name__ == "__main__":
    unittest.main()
