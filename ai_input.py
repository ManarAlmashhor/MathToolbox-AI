"""Local recognition and conservative conversion into editable method fields."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

from expressions import make_function_from_string
from method_catalog import METHODS as CATALOG

BASE = Path(__file__).resolve().parent
NUM = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?"
WORDS = "zero one two three four five six seven eight nine ten".split()
SPEECH_SYMBOLS = str.maketrans("−’٠١٢٣٤٥٦٧٨٩٫", "-\'0123456789.")
EXPRESSION_END = (r"(?=\s+(?:between|from|on|with|using|tolerance)\b|[;\n]|\.\s|\.$|"
                  r",\s*(?:a|b|n|x0|x1|tol|h|lower bound|upper bound)\s*(?:=|:|is\b|equals\b)|$)")
METHODS = (
    (r"simpson(?:'s)?\s*3\s*(?:/\s*8|eighths|over\s+8)", "simpson38"),
    (r"simpson", "simpson"), (r"bisect", "bisection"), (r"false position|regula falsi", "false"),
    (r"newton.?\s*raphson|newton(?:\s+method)?\b(?!\s+(?:divided|interpolation))", "newton"),
    (r"secant", "secant"), (r"trapez", "trap"), (r"lagrange", "lagrange"),
    (r"divided differences|newton interpolation", "divided"), (r"gaussian|augmented matrix", "gaussian"),
    (r"runge.kutta|rk4", "rk4"), (r"euler", "euler"), (r"forward difference", "forward"),
    (r"backward difference", "backward"), (r"central difference", "central"), (r"error analysis", "error")
)
SPOKEN = {"cubed":"^3","squared":"^2","minus":"-","plus":"+","times":"*",
          "divided by":"/","open parenthesis":"(","close parenthesis":")",
          "to the power of":"^","ex":"x","eks":"x","why":"y"}


def read_expression(text):
    explicit = list(re.finditer(
        r"\b(?:f\s*(?:\(\s*x(?:\s*,\s*y)?\s*\))?|dy\s*/\s*dx|function)"
        r"\s*(?:=|:|equals\b|is\b)\s*(.+?)" + EXPRESSION_END, text))
    if explicit:
        candidate = explicit[-1][1]
    else:
        match = re.search(
            r"\b(?:solve(?: the equation)?|find (?:a|the) (?:root|zero) of|integrate|for)\s+(.+?)"
            + EXPRESSION_END, text)
        point_assignment = re.fullmatch(rf"x\s*(?:=|:|equals\b|is\b)\s*{NUM}\.?", text)
        bare_expression = re.search(r"\b[xy]\b", text) and not point_assignment
        candidate = match[1] if match else text if bare_expression else ""
    expression = candidate.strip().rstrip(".,")
    for word, symbol in SPOKEN.items():
        expression = re.sub(rf"\b{word}\b", symbol, expression)
    expression = re.sub(r"\b([xy])\s*\^\s*", r"\1^", expression)
    sides = re.split(r"\s*(?:=|\bequals\b|\bis equal to\b)\s*", expression, maxsplit=1)
    if len(sides) == 2:
        left, right = sides
        if not left or not right:
            return None
        expression = left if right in {"0", "0.0"} else f"({left}) - ({right})"
    try:
        make_function_from_string(expression, variables=("x", "y"))
    except ValueError:
        return None
    return expression


def interpret(source):
    text = source.lower().strip().replace("²", "^2").replace("³", "^3").translate(SPEECH_SYMBOLS)
    text = re.sub(r'\b(?:'+'|'.join(WORDS)+r')\b', lambda m:str(WORDS.index(m[0])), text)
    text = re.sub(r'(\d)[ \t]+point((?:[ \t]+\d)+)',
                  lambda match: match[1] + "." + "".join(match[2].split()), text)
    text = re.sub(r'\bnegative\s+', "-", text)
    # Prefer an explicit method label over incidental words in the exercise.
    heading = re.search(r"(?m)^\s*(?:numerical\s+)?method\s*:\s*([^\n]+)", text)
    method = next((name for pattern,name in METHODS if heading and re.search(pattern,heading[1])),None)
    if method is None:
        method = next((name for pattern,name in METHODS if re.search(pattern,text)),None)
    params = {}
    intervals = list(re.finditer(rf'\b(?:between|from|on the interval)\s+({NUM})\s+(?:and|to)\s+({NUM})|\[\s*({NUM})\s*,\s*({NUM})\s*\]', text))
    if intervals:
        interval = intervals[-1]
        params["a"],params["b"] = interval.groups()[:2] if interval[1] is not None else interval.groups()[2:]
    for key, aliases in {
        "a":r"a|lower bound","b":r"b|upper bound","n":r"n|subintervals|steps",
        "tol":r"tol(?:erance)?","x0":r"x_?0|initial x|initial guess|first guess","x1":r"x_?1|second guess",
        "y0":r"y_?0|initial y","h":r"h|step size","max_iter":r"max(?:imum)? iterations",
        "target":r"target","x":r"x","order":r"order","exact":r"exact(?: value)?","estimate":r"estimate|approximation"
    }.items():
        separator = r'(?:=|:|equals\b|of\b|is\b)'
        sep = rf'\s*{separator}{"" if len(aliases) == 1 else "?"}\s*'
        matches = list(re.finditer(rf'\b(?:{aliases})\b{sep}({NUM})(?![\d^])',text))
        if matches:
            params[key] = matches[-1][1].rstrip(".")
    expression = read_expression(text)
    if expression is not None:
        params["f"] = expression
    lines = (re.sub(r"^(?:row|point)\s+\d+\s*:\s*", "", line.strip())
             for line in text.splitlines())
    rows = [line for line in lines if re.fullmatch(r"[\d.,+\-e \t|]+", line) and re.search(r"\d", line)]
    if len(rows) > 1:
        if method in ("lagrange","divided"):
            params["data"] = "\n".join(rows)
        elif method == "gaussian":
            params["matrix"] = "\n".join(rows)
    if method and not params:
        message = "A method was suggested. Enter the expression and values using the fields below."
    elif not method:
        message = "Choose a method and review any extracted values. Use the editable fields for unsupported notation."
    else:
        message = "Check the interpretation against the source and fill in any missing fields."
    return dict(method=method, params=params, message=message)


def prepare_exercise_update(text, old_text, selected_method, current):
    """Apply one replacement exercise, or an explicitly partial correction."""
    text = text.strip()
    headers = re.findall(r"(?im)^\s*(?:numerical\s+)?method\s*:\s*([^\n]+)", text)
    if len(headers) > 1:
        raise ValueError("More than one method is listed. Apply one exercise at a time.")
    if old_text and text == old_text:
        parsed = interpret(text)
        if parsed["method"] in (None, selected_method):
            # Recognition or a previous apply already populated this source.
            return dict(method=selected_method, params=dict(current))

    parsed = interpret(text)
    suffix = text[len(old_text):].strip() if old_text and text.startswith(old_text) else ""
    candidate = suffix or text
    correction_text = re.sub(r"^(?:correction|change|update)\s*:?\s+", "", candidate, flags=re.I)
    correction = interpret(correction_text)
    primary = {"f", "matrix", "data", "exact"}
    marked = correction_text != candidate
    partial = bool(old_text and correction["method"] is None and correction["params"]
                   and (marked or (bool(suffix) and len(correction["params"]) <= 2)
                        or (not (primary & correction["params"].keys())
                            and len(candidate.splitlines()) == 1)))
    if partial:
        method = selected_method
        source_params = correction["params"]
        params = dict(current)
    else:
        method = parsed["method"] or selected_method
        source_params = parsed["params"]
        # Never carry values into a replacement exercise, even for the same method.
        params = {}
    fields = CATALOG[method][2]
    applied = {key: value for key, value in source_params.items() if key in fields}
    if not applied:
        raise ValueError("No usable exercise values found. Check the text and method, then apply again.")
    params = {key: value for key, value in params.items() if key in fields}
    params.update(applied)
    if "max_iter" in fields and not params.get("max_iter"):
        params["max_iter"] = fields["max_iter"]
    return dict(method=method, params=params)


def media_format(mode, media):
    if mode == "image" and media.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png", "image/png"
    if mode == "image" and media.startswith(b"\xff\xd8\xff"):
        return ".jpg", "image/jpeg"
    if mode == "voice" and media.startswith(b"RIFF") and media[8:12] == b"WAVE":
        return ".wav", "audio/wav"
    raise ValueError("Choose a PNG or JPG image, or a PCM WAV recording for voice input.")


def recognize(mode, media):
    if os.name != "nt":
        raise ValueError("Windows recognition requires Windows. Try Gemini or typed input.")
    extension, _ = media_format(mode, media)

    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / ("exercise"+extension)
        path.write_bytes(media)
        try:
            output = subprocess.run(
                ["powershell.exe","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
                 "-File",str(BASE/"recognize.ps1"),mode,str(path)],
                capture_output=True,text=True,encoding="utf-8",errors="replace",
                timeout=55,creationflags=subprocess.CREATE_NO_WINDOW
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Recognition timed out. Try a smaller image or a shorter recording.") from exc
        if output.returncode:
            raise ValueError("Windows recognition was unavailable for this file. Check English OCR and Speech in Windows Settings, or enter the exercise as text.")
    transcript = output.stdout.strip()
    if not transcript:
        raise ValueError("No readable exercise was found. Try a clearer image or recording, or enter it as text.")
    return dict(source=transcript, **interpret(transcript))


