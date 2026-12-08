"""Numerical algorithms and calculation traces for the CS301 workspace."""
from math import fsum
from time import perf_counter

from expressions import finite, make_function_from_string
from gaussian_elimination import gaussian_elimination, parse_matrix_text
from legacy_methods import numerical_derivative, euler_step, rk4_step


def required(p, key):
    value = str(p.get(key, "")).strip()
    if not value:
        raise ValueError(f"Enter a value for {key}.")
    return value


def number(p, key):
    return finite(required(p, key))


def count(p, key, limit):
    n = number(p, key)
    if n != int(n) or not 1 <= n <= limit:
        raise ValueError(f"{key} must be a whole number from 1 to {limit}.")
    return int(n)


def result(value, label, detail, columns, rows, *, plot=None, metric=None, warning="", frames=None):
    if isinstance(value, (int, float)):
        finite(value)
    return dict(value=value, label=label, detail=detail, columns=columns, rows=rows,
                plot=plot, metric=metric, warning=warning, frames=frames)


def chart(title, x, y, points, markers=None):
    return dict(title=title, x=x, y=y, points=points, markers=markers)


def measure(label, value):
    return dict(label=label, value=finite(value))


def root(method, p):
    f = make_function_from_string(required(p, "f"))
    tol, cap = number(p, "tol"), count(p, "max_iter", 500)
    if tol <= 0:
        raise ValueError("Tolerance must be greater than zero.")
    rows = []
    converged = False
    if method in ("bisection", "false"):
        a, b = number(p, "a"), number(p, "b")
        if a >= b:
            raise ValueError("Enter interval bounds with a < b.")
        fa, fb = f(a), f(b)
        if fa == 0 or fb == 0:
            x, fx = (a if fa == 0 else b), 0
            rows.append([0, a, b, x, fx, 0])
            converged = True
        elif (fa < 0) == (fb < 0):
            raise ValueError("The endpoints must have opposite signs. Choose a sign-changing interval.")
        for i in range(1, cap + 1):
            if converged:
                break
            x = a + (b-a)/2 if method == "bisection" else b - fb*((b-a)/(fb-fa))
            fx, width = f(x), (b-a)/2
            rows.append([i, a, b, x, fx, width])
            converged = abs(fx) <= tol or (method == "bisection" and width <= tol)
            if (fa < 0) != (fx < 0):
                b, fb = x, fx
            else:
                a, fa = x, fx
        columns, residual_col = ["Step","a","b","x","f(x)","Half-width"], 4
    else:
        x = number(p, "x0")
        if method == "secant":
            previous, prior_fx = x, f(x)
            x = number(p, "x1")
        fx = f(x)
        rows.append([0, x, fx, 0])
        converged = abs(fx) <= tol
        for i in range(1, cap + 1):
            if converged:
                break
            if method == "newton":
                slope = numerical_derivative(f, x, 1e-5*max(1, abs(x)))
            elif x != previous:
                slope = (fx-prior_fx)/(x-previous)
            else:
                break
            if slope == 0:
                break
            next_x = finite(x-fx/slope)
            step = abs(next_x-x)
            previous, prior_fx = x, fx
            x, fx = next_x, f(next_x)
            rows.append([i, x, fx, step])
            converged = abs(fx) <= tol
            if step == 0:
                break
        columns, residual_col = ["Step","x","f(x)","|Δx|"], 2
    detail = {
        "bisection":"Halve the interval and keep the half containing the sign change.",
        "false":"Intersect the line through the bracket endpoints with the x-axis and update the bracket.",
        "newton":"Subtract f(x) divided by a central-difference slope.",
        "secant":"Estimate the slope from two guesses and follow the line to the x-axis."
    }[method]
    return result(x, "Estimated root" if converged else "Last estimate", detail, columns, rows,
                  metric=measure("Absolute residual", abs(fx)),
                  plot=chart("Convergence", "Iteration", "|f(x)|", [[r[0],abs(r[residual_col])] for r in rows]),
                  warning="" if converged else "The tolerance was not reached. Review the starting values or iteration limit.")


def integrate(method, p):
    f = make_function_from_string(required(p, "f"))
    a, b, n = number(p, "a"), number(p, "b"), count(p, "n", 1000)
    if a >= b:
        raise ValueError("Enter integration bounds with a < b.")
    multiple, factor = {"trap":(1,0.5), "simpson":(2,1/3), "simpson38":(3,3/8)}[method]
    if n % multiple:
        raise ValueError(f"For this rule, n must be a multiple of {multiple}.")

    def samples(segments):
        h = (b-a)/segments
        for i in range(segments+1):
            x = b if i == segments else a+i*h
            weight = 1
            if 0 < i < segments:
                weight = {"trap":2, "simpson":4 if i%2 else 2, "simpson38":3 if i%3 else 2}[method]
            y = f(x)
            yield [i,x,y,weight,weight*y]

    h = (b-a)/n
    rows = list(samples(n))
    value = factor*h*fsum(r[-1] for r in rows)
    refined = factor*h/2*fsum(r[-1] for r in samples(2*n))
    ratio = 4 if method == "trap" else 16
    return result(value,"Integral approximation",f"h = {h:.8g}. Multiply the weighted sum by {factor:.8g}h.",
                  ["i","xᵢ","f(xᵢ)","Weight","Weighted value"],rows,
                  metric=measure("Estimated error",abs(refined-value)*ratio/(ratio-1)),
                  plot=chart("Sampled integrand","x","f(x)",[r[1:3] for r in rows]))


def interpolate(method, p):
    points = [list(map(finite, ln.replace(","," ").split()))
              for ln in required(p,"data").splitlines() if ln.strip()]
    if not 2 <= len(points) <= 30 or any(len(row) != 2 for row in points):
        raise ValueError("Enter 2 to 30 points, one x, y pair per row.")
    xs, ys = zip(*points)
    if len(set(xs)) != len(xs):
        raise ValueError("Each interpolation node must have a distinct x value.")
    target, n = number(p,"target"), len(xs)
    if method == "lagrange":
        from math import prod
        weights = [prod(x-xs[j] for j in range(n) if j != i) for i,x in enumerate(xs)]

        def terms(t):
            for i,x in enumerate(xs):
                basis = prod(t-xs[j] for j in range(n) if j != i)/weights[i]
                yield [i,x,ys[i],basis,ys[i]*basis]
        cols = ["i","xᵢ","yᵢ","Basis Lᵢ","Term"]
        detail = "Evaluate each Lagrange basis and sum the weighted terms."
    else:
        coeffs = list(ys)
        for k in range(1,n):
            for i in range(n-1,k-1,-1):
                coeffs[i] = (coeffs[i]-coeffs[i-1])/(xs[i]-xs[i-k])

        def terms(t):
            basis = 1
            for i,coef in enumerate(coeffs):
                yield [i,xs[i],coef,basis,coef*basis]
                basis *= t-xs[i]
        cols = ["i","xᵢ","Coefficient","Basis","Term"]
        detail = "Find successive divided differences and sum the Newton polynomial terms."

    def poly(t):
        return fsum(r[-1] for r in terms(t))

    start, end = min(*xs,target), max(*xs,target)
    domain = [start+(end-start)*i/100 for i in range(101)]
    value = poly(target)
    return result(value,"Interpolated value",detail,cols,list(terms(target)),
                  metric=measure("Max error at nodes",max(abs(poly(x)-y) for x,y in points)),
                  plot=chart("Interpolating polynomial","x","P(x)",[[x,poly(x)] for x in domain],points+[[target,value]]),
                  warning="The target is outside the data range, so this is extrapolation." if target < min(xs) or target > max(xs) else "")


def differentiate(method, p):
    f = make_function_from_string(required(p,"f"))
    x,h = number(p,"x"),number(p,"h")
    if h <= 0 or x+h/2 == x or x-h/2 == x:
        raise ValueError("Choose a positive h large enough to change x.")
    order = count(p,"order",2)
    offsets, weights, divisor = {
        (1,"forward"):([0,1],[-1,1],1), (1,"backward"):([-1,0],[-1,1],1),
        (1,"central"):([-1,1],[-1,1],2), (2,"forward"):([0,1,2],[1,-2,1],1),
        (2,"backward"):([-2,-1,0],[1,-2,1],1), (2,"central"):([-1,0,1],[1,-2,1],1)
    }[order,method]

    def stencil(step):
        return [[k,x+k*step,f(x+k*step),w] for k,w in zip(offsets,weights)]

    def evaluate(step, samples):
        if order == 1:
            return numerical_derivative(f,x,step,method.title())
        return fsum(y*w for _,_,y,w in samples)/(divisor*step**order)

    rows = stencil(h)
    value = evaluate(h,rows)
    refined = evaluate(h/2,stencil(h/2))
    ratio = 4 if method == "central" else 2
    return result(value,f"Derivative of order {order}",f"Multiply by each stencil weight and divide the sum by {divisor} × h^{order}.",
                  ["Offset","Sample x","f(x)","Weight"],rows,
                  metric=measure("Estimated error",abs(refined-value)*ratio/(ratio-1)),
                  plot=chart("Stencil samples","x","f(x)",[r[1:3] for r in rows]))


def ode(method,p):
    f = make_function_from_string(required(p,"f"),("x","y"))
    x0,y0,h = (number(p,k) for k in ("x0","y0","h"))
    n = count(p,"n",1000)
    if h == 0 or x0+h/2 == x0:
        raise ValueError("Enter a nonzero h large enough to change x.")
    step = euler_step if method == "euler" else rk4_step

    def trajectory(h,n):
        y = y0
        yield [0,x0,y]
        for i in range(1,n+1):
            y = finite(step(f,x0+(i-1)*h,y,h))
            yield [i,x0+i*h,y]

    rows = list(trajectory(h,n))
    refined = 0
    for _,_,refined in trajectory(h/2,2*n):
        pass
    value = rows[-1][-1]
    ratio = 2 if method == "euler" else 16
    detail = "Advance using the slope at the beginning of each step." if method == "euler" else "Advance using a weighted mean of four slopes."
    return result(value,"Final y",detail,["Step","x","y"],rows,
                  metric=measure("Estimated error",abs(refined-value)*ratio/(ratio-1)),
                  plot=chart("Solution trajectory","x","y",[r[1:3] for r in rows]))


def linear(p):
    A,b = parse_matrix_text(required(p,"matrix"))
    if len(A)>20:
        raise ValueError("Enter at most 20 rows.")
    trace = []
    x = gaussian_elimination(A,b,trace=trace)
    residual = max(abs(fsum(a*v for a,v in zip(row,x))-rhs) for row,rhs in zip(A,b))
    return result(", ".join(f"x{i+1} = {v:.10g}" for i,v in enumerate(x)),"Solution vector",
                  "Choose a scaled pivot, eliminate below it, and then use back substitution.",
                  ["Step","Operation"],[[i,title] for i,(title,_) in enumerate(trace)],
                  metric=measure("Max absolute residual",residual),
                  frames=[dict(title=title,matrix=matrix) for title,matrix in trace])


def errors(p):
    exact, estimate = number(p,"exact"),number(p,"estimate")
    error = abs(exact-estimate)
    relative = None if exact == 0 else error/abs(exact)
    rows = [["Exact value",exact],["Approximation",estimate],["Absolute error",error],
            ["Relative error",relative],["Percentage error",None if relative is None else 100*relative]]
    return result(error,"Absolute error","Divide the absolute error by the magnitude of the reference to obtain relative error.",
                  ["Measure","Value"],rows,
                  warning="Relative error is undefined when the reference is zero." if exact == 0 else "")


ROUTES = {"gaussian":(linear,"O(n³)"), "error":(errors,"O(1)"),
          **{m:(root,"O(k) evaluations") for m in ("bisection","false","newton","secant")},
          **{m:(integrate,"O(n)") for m in ("trap","simpson","simpson38")},
          **{m:(interpolate,"O(n²) setup") for m in ("lagrange","divided")},
          **{m:(differentiate,"O(1)") for m in ("forward","backward","central")},
          **{m:(ode,"O(n)") for m in ("euler","rk4")}}


def solve(method,parameters):
    if method not in ROUTES:
        raise ValueError("Choose a supported method.")
    fn,cost = ROUTES[method]
    start = perf_counter()
    data = fn(parameters) if method in ("gaussian","error") else fn(method,parameters)
    data.update(runtime=(perf_counter()-start)*1000,complexity=cost)
    return data
