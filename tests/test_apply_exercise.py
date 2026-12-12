import os
from pathlib import Path
from io import StringIO
import json
import unittest
from unittest.mock import patch

from ai_input import prepare_exercise_update
from gemini_input import recognize_with_gemini

BIS = "Method: Bisection\nf(x) = x^2 - 2\nLower bound: 0\nUpper bound: 2\nTolerance: 0.001"
SIM = "Method: Simpson 1/3\nf(x) = x^2\nLower bound: 0\nUpper bound: 2\nSubintervals: 4"
OLD = {"f": "x^2 - 2", "a": "0", "b": "3", "tol": "0.001", "max_iter": "50"}
SAMPLES = Path(__file__).resolve().parents[1] / "samples"

class ApplyPlanTests(unittest.TestCase):
    def test_new_exercise_clears_untold_previous_bounds(self):
        p = prepare_exercise_update("Method: Bisection\nf(x) = x^2 - 3\nTolerance: 0.01", BIS, "bisection", OLD)
        self.assertEqual(p["params"], {"f": "x^2 - 3", "tol": "0.01", "max_iter": "50"})

    def test_full_source_owns_the_formula_and_method(self):
        p = prepare_exercise_update(SIM, BIS, "bisection", OLD)
        self.assertEqual(p, {"method": "simpson", "params": {"f":"x^2","a":"0","b":"2","n":"4"}})

    def test_partial_updates_preserve_unrelated_manual_values(self):
        for text in (BIS + "\nTolerance: 0.0001", "Tolerance: 0.0001"):
            p = prepare_exercise_update(text, BIS, "bisection", OLD)
            self.assertEqual(p["params"], dict(OLD, tol="0.0001"))

    def test_appended_function_is_a_specific_correction(self):
        p = prepare_exercise_update(BIS + "\nf(x) = x^2 - 3", BIS, "bisection", OLD)
        self.assertEqual(p["params"], dict(OLD, f="x^2 - 3"))

    def test_explicit_method_wins_over_incidental_mentions(self):
        p = prepare_exercise_update(SIM + "\nDo not use the trapezoidal method.", None, "trap", {})
        self.assertEqual(p["method"], "simpson")

    def test_does_not_guess_between_two_exercises(self):
        with self.assertRaisesRegex(ValueError, "one exercise"):
            prepare_exercise_update(BIS + "\n\n" + SIM, BIS, "bisection", OLD)

    @patch("gemini_input.build_opener")
    def test_model_cannot_replace_visible_values(self, mock):
        for method in ("simpson", "bisection"):
            mock.return_value.open.return_value = StringIO(json.dumps({"candidates": [{"content": {"parts": [
                {"text": json.dumps({"source": SIM, "method": method, "params": {"f": "x^3","a":1,"b":3,"n":6}})}
            ]}}]}))
            p = recognize_with_gemini("image", b"\x89PNG\r\n\x1a\nmock", "test-key-for-mocked-requests", True)
            self.assertEqual(p["method"],"simpson")
            self.assertEqual(p["params"], {"f":"x^2","a":"0","b":"2","n":"4"})

@unittest.skipUnless(os.name == "nt" or os.environ.get("DISPLAY"), "Requires a desktop display")
class ApplyButtonTests(unittest.TestCase):
    def setUp(self):
        from gui_app import MathToolbox
        self.app = MathToolbox()
        self.addCleanup(self.app.close_app)
        self.app.update()

    def button(self, parent, name):
        import tkinter as tk
        controls=list(parent.winfo_children())
        while controls:
            w=controls.pop(0)
            if isinstance(w, tk.Button) and w.cget("text")==name:
                return w
            controls.extend(w.winfo_children())
        self.fail("Button missing: " + name)

    def invoke_apply(self, text):
        self.app.display_transcript(text)
        self.app.update()
        name="Apply text" if self.app.mode=="text" else "Apply to exercise"
        self.button(self.app.text_area,name).invoke()
        self.app.update()

    def test_image_replacement_then_solving_uses_new_formula(self):
        self.app.mode_buttons["image"].invoke()
        self.invoke_apply(BIS)
        self.app.stage_media(SAMPLES/"simpson_exercise.png")
        self.app.update()
        self.assertEqual(self.app.values()["f"],"")
        self.invoke_apply(SIM)
        self.assertEqual(self.app.method,"simpson")
        self.app.confirm.invoke()
        self.app.solve_button.invoke()
        self.assertAlmostEqual(self.app.result["value"],8/3)

    def test_voice_edits_block_stale_solve_and_keep_partial_fields(self):
        self.app.mode_buttons["voice"].invoke()
        self.invoke_apply(BIS)
        self.app.confirm.invoke()
        self.assertTrue(self.app.can_solve())
        self.app.transcript.insert("end","\nTolerance: 0.0001")
        self.app.update()
        self.assertFalse(self.app.can_solve())
        self.button(self.app.text_area,"Apply to exercise").invoke()
        self.assertEqual(self.app.values()["tol"],"0.0001")
        self.assertEqual(self.app.values()["f"],"x^2 - 2")
        self.assertFalse(self.app.can_solve())
        self.app.confirm.invoke()
        self.assertTrue(self.app.can_solve())

    def test_missing_fields_cannot_solve_a_mixed_exercise(self):
        self.invoke_apply(SIM)
        self.invoke_apply("Method: Simpson 1/3\nf(x) = x^3\nSubintervals: 8")
        self.assertEqual(self.app.values(), {"f":"x^3","a":"","b":"","n":"8"})
        self.assertIn("missing fields",self.app.status.get())
        self.app.confirm.invoke()
        self.assertFalse(self.app.can_solve())

    def test_each_original_text_sample_still_solves_through_desktop(self):
        from method_catalog import METHODS
        for method in METHODS:
            with self.subTest(method=method):
                self.app.show_method(method)
                self.app.sample_button.invoke()
                self.app.update()
                self.app.confirm.invoke()
                self.assertTrue(self.app.can_solve())
                self.app.solve_button.invoke()
                self.assertIsNotNone(self.app.result)
