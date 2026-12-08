import math
from pathlib import Path
import unittest

from ai_input import interpret, recognize
from expressions import make_function_from_string
from gaussian_elimination import gaussian_elimination, parse_matrix_text
from numerics import solve

ROOT = Path(__file__).resolve().parents[1]


class Methods(unittest.TestCase):
    def test_gaussian_and_inputs_preserved(self):
        A, b = parse_matrix_text("0, 2, 4\n1, 3, 7")
        trace = []
        self.assertEqual(gaussian_elimination(A, b, trace=trace), [1, 2])
        self.assertEqual(A, [[0, 2], [1, 3]])
        self.assertEqual(b, [4, 7])
        self.assertIn("Swap", trace[1][0])
        self.assertEqual(parse_matrix_text("1 0\n0 1\n\n4 8"), ([[1, 0], [0, 1]], [4, 8]))

    def test_dependent_and_inconsistent_systems(self):
        with self.assertRaisesRegex(ValueError, "infinitely"):
            gaussian_elimination([[1, 2], [2, 4]], [3, 6])
        with self.assertRaisesRegex(ValueError, "no solution"):
            gaussian_elimination([[1, 2], [2, 4]], [3, 7])

    def test_roots(self):
        params = dict(f="x^3-x-2",a=1,b=2,x0=1,x1=2,tol=1e-10,max_iter=90)
        for method in ("bisection","false","newton","secant"):
            with self.subTest(method=method):
                output = solve(method, params)
                self.assertAlmostEqual(output["value"], 1.5213797068045676, places=8)
                self.assertTrue(output["rows"])
        with self.assertRaisesRegex(ValueError, "opposite signs"):
            solve("bisection", dict(params,a=2,b=3))
        self.assertEqual(solve("bisection",dict(params,f="x-1"))["value"], 1)

    def test_integration(self):
        params = dict(f="x^3",a=0,b=2,n=6)
        for method in ("simpson", "simpson38"):
            with self.subTest(method=method):
                self.assertAlmostEqual(solve(method,params)["value"],4)
        self.assertAlmostEqual(solve("trap",dict(params,f="x"))["value"],2)
        with self.assertRaisesRegex(ValueError,"multiple"):
            solve("simpson38",dict(params,n=4))

    def test_interpolation(self):
        for method in ("lagrange","divided"):
            self.assertAlmostEqual(solve(method,dict(data="0 1\n1 2\n2 5",target=1.5))["value"],3.25)
        with self.assertRaisesRegex(ValueError,"distinct"):
            solve("lagrange",dict(data="0 1\n0 2",target=1.5))

    def test_differences(self):
        for method in ("central","forward","backward"):
            self.assertAlmostEqual(solve(method,dict(f="3*x+1",x=1,h=.01,order=1))["value"],3)
            self.assertAlmostEqual(solve(method,dict(f="x^2",x=1,h=.01,order=2))["value"],2)

    def test_ode_and_errors(self):
        p = dict(f="y",x0=0,y0=1,h=.1,n=10)
        self.assertAlmostEqual(solve("euler",p)["value"],1.1**10)
        self.assertAlmostEqual(solve("rk4",p)["value"],math.e,places=5)
        self.assertAlmostEqual(solve("error",dict(exact=-10,estimate=-12))["rows"][-1][1],20)
        self.assertIsNone(solve("error",dict(exact=0,estimate=1))["rows"][-1][1])


class Recognition(unittest.TestCase):
    def test_printed_extraction(self):
        r = interpret("Method: Simpson 1/3\nf(x) = x*x\nLower bound: 0\nUpper bound: 2\nSubintervals: 4")
        self.assertEqual(r["method"],"simpson")
        self.assertAlmostEqual(solve(r["method"],r["params"])["value"],8/3)

    def test_voice_transcript_extraction(self):
        r = interpret("Use bisection for x cubed minus x minus two. Between one and two. Tolerance zero point zero zero one.")
        self.assertEqual(r["method"],"bisection")
        self.assertEqual(r["params"]["tol"],"0.001")
        self.assertAlmostEqual(solve(r["method"],dict(r["params"],max_iter=50))["value"],1.521484375)

    def test_voice_equation_and_appended_correction(self):
        result = interpret("Use bisection to solve the equation x cubed minus x minus two equals zero "
                           "on the interval one to two with a tolerance of 0.001. Tolerance = 0.0001.")
        self.assertEqual(result["method"], "bisection")
        self.assertEqual(result["params"], {"f": "x^3 - x - 2", "a": "1", "b": "2", "tol": "0.0001"})
        self.assertAlmostEqual(solve("bisection", dict(result["params"], max_iter=50))["value"], 1.52138, places=3)

    def test_partial_voice_correction_keeps_expression_separate(self):
        self.assertEqual(interpret("x equals ٢٫٥")['params'], {"x": "2.5"})
        self.assertEqual(interpret("Upper bound is 3.")['params'], {"b": "3"})
        self.assertEqual(interpret("f(x) = x squared, b = 3")['params'], {"f": "x^2", "b": "3"})

    def test_missing_and_unsupported(self):
        self.assertNotIn("b",interpret("Use bisection for x cubed")["params"])
        self.assertIsNone(interpret("Please solve everything.")["method"])
        self.assertEqual(interpret("Use bisection for x - 0.25 between 0 and 1")["params"]["f"],"x - 0.25")

    def test_safe_math(self):
        for source in ("__import__('os')","x.__class__","[i for i in x]"):
            with self.assertRaises(ValueError):
                make_function_from_string(source)
        self.assertAlmostEqual(make_function_from_string("sin(pi/2) + 2x")(3),7)

    def test_malformed_media(self):
        import os
        if os.name == "nt":
            with self.assertRaisesRegex(ValueError,"PNG or JPG"):
                recognize("image",b"not an image")


if __name__ == "__main__":
    unittest.main()
