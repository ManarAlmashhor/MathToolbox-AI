"""Fields, examples, and navigation labels for the desktop studio."""

FIELD_LABELS = {
    "f": "Function f(x)", "a": "Lower bound a", "b": "Upper bound b",
    "x0": "Initial x₀", "x1": "Second guess x₁", "y0": "Initial y₀",
    "tol": "Tolerance", "max_iter": "Maximum iterations", "h": "Step size h",
    "x": "Evaluate at x", "n": "Subinterval count", "matrix": "Augmented matrix [A | b]",
    "data": "Data points (x, y)", "target": "Evaluate at x", "order": "Derivative order (1 or 2)",
    "exact": "Exact value", "estimate": "Approximation",
}

CUBIC = "x^3 - x - 2"
BOUNDS = dict(f=CUBIC, a="1", b="2", tol="0.001", max_iter="50")
INTEGRAL = dict(f="x^2", a="0", b="2", n="4")
DIFF = dict(f="sin(x)", x="1", h="0.01", order="1")
POINTS = dict(data="0 1\n1 2\n2 5", target="1.5")
ODE = dict(f="x + y", x0="0", y0="1", h="0.1", n="10")

FAMILIES = (
    ("Root finding", "ƒ", "Find a zero of a nonlinear function and track how each estimate changes.", (
        ("bisection", "Bisection", BOUNDS, "Use two bounds with opposite signs of f(x)."),
        ("newton", "Newton–Raphson", dict(f=CUBIC, x0="1.5", tol="1e-6", max_iter="50"),
         "Start near the root. The method estimates the slope numerically."),
        ("secant", "Secant", dict(f=CUBIC, x0="1", x1="2", tol="1e-6", max_iter="50"),
         "Choose two distinct starting guesses."),
        ("false", "False position", BOUNDS, "Use endpoint signs and a secant line to refine the bracket."),
    )),
    ("Linear systems", "⊞", "Solve simultaneous equations and inspect the matrix after each row operation.", (
        ("gaussian", "Gaussian elimination", dict(matrix="2 1 -1 8\n-3 -1 2 -11\n-2 1 2 -3"),
         "Enter one equation per line with the right-hand value after its coefficients."),
    )),
    ("Interpolation", "⋮", "Reconstruct a polynomial from known points to estimate intermediate values.", (
        ("lagrange", "Lagrange", POINTS, "Enter one x y pair per line. Use distinct x values."),
        ("divided", "Newton divided differences", POINTS, "Enter one x y pair per line. Use distinct x values."),
    )),
    ("Integration", "∫", "Approximate signed area and inspect the contribution of each weighted sample.", (
        ("trap", "Composite trapezoidal", INTEGRAL, "Choose a positive number of subintervals."),
        ("simpson", "Simpson’s 1/3", INTEGRAL, "Use an even number of subintervals."),
        ("simpson38", "Simpson’s 3/8", dict(INTEGRAL, n="6"), "Use a subinterval count divisible by 3."),
    )),
    ("Differentiation", "∂", "Estimate first and second derivatives and compare finite-difference stencil samples.", (
        ("central", "Central difference", DIFF, "Samples on both sides of the evaluation point."),
        ("forward", "Forward difference", DIFF, "Samples at or to the right of the evaluation point."),
        ("backward", "Backward difference", DIFF, "Samples at or to the left of the evaluation point."),
    )),
    ("Differential equations", "↝", "Approximate the path of an initial-value problem one time step at a time.", (
        ("rk4", "Runge–Kutta 4", ODE, "Enter the slope as a function of x and y."),
        ("euler", "Euler", ODE, "Enter the slope as a function of x and y."),
    )),
    ("Error analysis", "≈", "Compare an approximation with an independently verified reference value.", (
        ("error", "Absolute and relative error", dict(exact="1.5213797068", estimate="1.52148"),
         "Use an exact or independently verified reference."),
    )),
)

METHODS = {method[0]: (family, *method[1:]) for family, item in enumerate(FAMILIES) for method in item[3]}
