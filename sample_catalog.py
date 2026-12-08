"""Practice examples for the three input tabs."""
from method_catalog import FIELD_LABELS, METHODS


TEXT_PRACTICE = {
    "bisection": ("Cubic equation", "Square root of 3",
                  dict(f="x^2-3", a="1", b="2", tol="0.0001", max_iter="50")),
    "newton": ("Cubic equation", "Cosine fixed point",
               dict(f="cos(x)-x", x0="0.75", tol="1e-8", max_iter="40")),
    "secant": ("Cubic equation", "Square root of 7",
               dict(f="x^2-7", x0="2", x1="3", tol="1e-8", max_iter="50")),
    "false": ("Cubic equation", "Cube root of 5",
              dict(f="x^3-5", a="1", b="2", tol="1e-7", max_iter="80")),
    "gaussian": ("Three simultaneous equations", "Two-variable system",
                 dict(matrix="3 1 9\n1 -1 -1")),
    "lagrange": ("Quadratic data points", "Linear data points",
                 dict(data="0 1\n2 5\n4 9", target="3")),
    "divided": ("Evenly spaced samples", "Unevenly spaced samples",
                dict(data="0 1\n2 5\n3 10", target="1.5")),
    "trap": ("Area under a parabola", "Area under a line",
             dict(f="2*x+3", a="1", b="4", n="6")),
    "simpson": ("Area under a parabola", "Area under a cubic",
                dict(f="x^3", a="0", b="2", n="8")),
    "simpson38": ("Area under a parabola", "Area under a shifted parabola",
                  dict(f="x^2+1", a="0", b="3", n="9")),
    "central": ("First derivative of sine", "Second derivative of a quartic",
                dict(f="x^4", x="2", h="0.01", order="2")),
    "forward": ("First derivative of sine", "Derivative of an exponential",
                dict(f="exp(x)", x="0", h="0.001", order="1")),
    "backward": ("First derivative of sine", "Slope of a parabola",
                 dict(f="x^2", x="3", h="0.01", order="1")),
    "rk4": ("Slope depends on x and y", "Exponential growth",
            dict(f="y", x0="0", y0="2", h="0.2", n="5")),
    "euler": ("Slope depends on x and y", "Slope depends only on x",
              dict(f="2*x", x0="0", y0="1", h="0.1", n="10")),
    "error": ("Error in a root estimate", "Compare 7.8 with 8",
              dict(exact="8", estimate="7.8")),
}

SAMPLE_STEMS = {method: method for method in METHODS}
SAMPLE_STEMS.update(trap="trapezoidal", false="false_position", divided="divided_differences")
IMAGE_PRACTICE = {method: f"{stem}_exercise.png" for method, stem in SAMPLE_STEMS.items()}
VOICE_PRACTICE = {
    method: (f"{stem}_exercise.wav", f"{stem}_transcript.txt")
    for method, stem in SAMPLE_STEMS.items()
}


def text_examples(method):
    first_title, second_title, alternate = TEXT_PRACTICE[method]
    return ((first_title, METHODS[method][2]), (second_title, alternate))


def format_text_example(method, parameters):
    labels = {
        "f": "Function", "x0": "Initial x0", "x1": "Second guess", "y0": "Initial y0",
        "target": "Target", "order": "Order", "max_iter": "Max iterations",
        "n": "Steps" if method in ("euler", "rk4") else "Subintervals",
        "matrix": "Augmented matrix", "data": "Data points (x, y)",
    }
    name = "Error analysis" if method == "error" else METHODS[method][1]
    lines = [f"Method: {name}"]
    for key, value in parameters.items():
        name = labels.get(key, FIELD_LABELS[key])
        separator = "\n" if key in ("matrix", "data") else " "
        lines.append(f"{name}:{separator}{value}")
    return "\n".join(lines)
