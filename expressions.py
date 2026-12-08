"""Compile a small mathematical expression language using an AST allowlist."""
import ast
import math
import operator
import re

FUNCTIONS = {name: getattr(math, name) for name in (
    "sin", "cos", "tan", "asin", "acos", "atan", "sqrt", "exp",
    "log", "log10", "log2", "sinh", "cosh", "tanh", "floor", "ceil"
)}
FUNCTIONS.update(abs=abs, pow=math.pow, min=min, max=max, ln=math.log)
BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Pow: math.pow, ast.Mod: operator.mod}
UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
CONSTANTS = {"pi": math.pi, "e": math.e}


def finite(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("The calculation produced a non-finite number.")
    return value


def make_function_from_string(source, variables=("x",)):
    s = source.strip().translate(str.maketrans({"−":"-", "×":"*", "÷":"/", "π":"pi", "²":"^2", "³":"^3"}))
    s = re.sub(r"(?<=\d)\s*(?=[xy(])|(?<=[xy)])\s*(?=\()", "*", s)
    if not s or len(s) > 256:
        raise ValueError("Enter a mathematical expression of up to 256 characters.")
    try:
        tree = ast.parse(s.replace("^", "**"), mode="eval")
    except SyntaxError as exc:
        raise ValueError("Check the expression syntax. Example: x^3 - x - 2.") from exc
    if sum(1 for _ in ast.walk(tree)) > 120:
        raise ValueError("This expression has too many operations.")

    def compile_node(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            number = finite(node.value)
            return lambda env: number
        if isinstance(node, ast.Name) and node.id in variables:
            return lambda env: env[node.id]
        if isinstance(node, ast.Name) and node.id in CONSTANTS:
            return lambda env: CONSTANTS[node.id]
        if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY:
            fn, operand = UNARY[type(node.op)], compile_node(node.operand)
            return lambda env: fn(operand(env))
        if isinstance(node, ast.BinOp) and type(node.op) in BIN:
            fn, left, right = BIN[type(node.op)], compile_node(node.left), compile_node(node.right)
            return lambda env: fn(left(env), right(env))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS:
            if node.keywords or not 1 <= len(node.args) <= 5:
                raise ValueError("Use positional arguments for math functions.")
            fn, args = FUNCTIONS[node.func.id], [compile_node(arg) for arg in node.args]
            return lambda env: fn(*(arg(env) for arg in args))
        raise ValueError("Use numbers, supported variables, operators, and common math functions.")

    evaluate = compile_node(tree.body)

    def function(*args):
        try:
            return finite(evaluate(dict(zip(variables, args))))
        except (ArithmeticError, TypeError, ValueError) as exc:
            raise ValueError(f"Expression is undefined at {', '.join(f'{a:.7g}' for a in args)}.") from exc
    return function
