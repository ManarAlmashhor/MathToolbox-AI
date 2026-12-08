"""Gaussian elimination with partial pivoting and optional row-operation tracing."""
from math import isfinite
import re


def parse_matrix_text(text):
    """Read an augmented matrix or a coefficient matrix followed by a blank line and b."""
    blocks = re.split(r'\n[ \t\r]*\n', text.strip(), maxsplit=1)
    try:
        rows = [list(map(float, re.split(r'[\s,|]+', ln.strip())))
                for ln in blocks[0].splitlines() if ln.strip()]
        if len(blocks) == 2:
            return rows, list(map(float, re.split(r'[\s,]+', blocks[1].strip())))
    except ValueError as exc:
        raise ValueError("Enter only numeric entries in the matrix.") from exc
    if not rows or any(len(row) != len(rows) + 1 for row in rows):
        raise ValueError("For n rows, enter n coefficients and one right-hand value per row.")
    return [row[:-1] for row in rows], [row[-1] for row in rows]


def gaussian_elimination(A, b, eps=1e-12, *, trace=None):
    n = len(A)
    if not n or len(b) != n or any(len(row) != n for row in A):
        raise ValueError("Matrix A must be square and b must match its row count.")
    M = [list(map(float, row)) + [float(rhs)] for row, rhs in zip(A, b)]
    if any(not isfinite(x) for row in M for x in row):
        raise ValueError("All matrix entries must be finite.")
    scales = [max(map(abs, row[:-1])) or abs(row[-1]) or 1.0 for row in M]
    pivots = []
    if trace is not None:
        trace.append(("Starting augmented matrix", [row[:] for row in M]))
    for col in range(n):
        k = len(pivots)
        max_row = max(range(k, n), key=lambda i: abs(M[i][col]) / scales[i])
        if abs(M[max_row][col]) / scales[max_row] <= eps:
            continue
        if max_row != k:
            M[k], M[max_row] = M[max_row], M[k]
            scales[k], scales[max_row] = scales[max_row], scales[k]
            if trace is not None:
                trace.append((f"Swap rows {k+1} and {max_row+1}", [row[:] for row in M]))
        pivots.append(col)
        for i in range(k + 1, n):
            factor = M[i][col] / M[k][col]
            if not factor:
                continue
            M[i][col] = 0.0
            for j in range(col + 1, n + 1):
                M[i][j] -= factor * M[k][j]
            if trace is not None:
                trace.append((f"R{i+1} ← R{i+1} − ({factor:.6g})R{k+1}", [row[:] for row in M]))
    if len(pivots) < n:
        for i in range(len(pivots), n):
            if abs(M[i][-1]) / scales[i] > eps:
                raise ValueError("The system has no solution: elimination produced a contradictory row.")
        raise ValueError("The system has infinitely many solutions: there are free variables.")
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        remainder = M[i][-1] - sum(M[i][j] * x[j] for j in range(i + 1, n))
        x[i] = remainder / M[i][i]
        if trace is not None:
            trace.append((f"Back substitution gives x{i+1} = {x[i]:.10g}", [row[:] for row in M]))
    return x
