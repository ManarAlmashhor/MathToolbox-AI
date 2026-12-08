from pathlib import Path
from unittest import TestCase

from ai_input import interpret
from method_catalog import METHODS
from numerics import solve
from sample_catalog import IMAGE_PRACTICE, VOICE_PRACTICE, format_text_example, text_examples


SAMPLES = Path(__file__).resolve().parents[1] / "samples"


class MethodSamples(TestCase):
    def test_generated_text_is_an_editable_exercise(self):
        for method in METHODS:
            for title, parameters in text_examples(method):
                with self.subTest(method=method, title=title):
                    parsed = interpret(format_text_example(method, parameters))
                    self.assertEqual(parsed["method"], method)
                    self.assertEqual(parsed["params"], parameters)

    def test_ocr_point_labels_do_not_merge_with_previous_numbers(self):
        parsed = interpret("Lagrange interpolation\nPoint 1:\n10, 21\nPoint 2: 20, 41\nPoint 3:\n30, 61\nTarget: 25")
        self.assertEqual(parsed["params"]["data"], "10, 21\n20, 41\n30, 61")
        self.assertAlmostEqual(solve("lagrange", parsed["params"])["value"], 51)

    def test_every_method_has_examples_in_all_input_tabs(self):
        self.assertEqual(IMAGE_PRACTICE.keys(), METHODS.keys())
        self.assertEqual(VOICE_PRACTICE.keys(), METHODS.keys())
        for method, (_, _, defaults, _) in METHODS.items():
            with self.subTest(method=method):
                examples = text_examples(method)
                self.assertEqual(len(examples), 2)
                self.assertNotEqual(examples[0][1], examples[1][1])
                self.assertTrue((SAMPLES / IMAGE_PRACTICE[method]).is_file())
                _, transcript = VOICE_PRACTICE[method]
                parsed = interpret((SAMPLES / transcript).read_text(encoding="utf-8"))
                self.assertEqual(parsed["method"], method)
                parameters = parsed["params"]
                if "max_iter" in defaults:
                    parameters.setdefault("max_iter", defaults["max_iter"])
                self.assertFalse(solve(method, parameters).get("warning"))
