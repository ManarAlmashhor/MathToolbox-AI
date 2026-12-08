"""Reproduce the integration, convergence, ODE, and recognition examples."""
import math
from ai_input import interpret
from numerics import solve

def numerical_cases():
    reference = 1.5213797068045676
    rows = []
    for method in ("bisection","false","newton","secant"):
        p = dict(f="x^3-x-2", a=1,b=2,x0=1,x1=2,tol=1e-8,max_iter=200)
        r = solve(method,p)
        rows.append((method,len(r["rows"])-(method in ("newton","secant")),r["value"],abs(r["value"]-reference),r["runtime"]))
    for method in ("trap","simpson","simpson38"):
        for n in (6,12,24):
            r = solve(method,dict(f="x^4",a=0,b=1,n=n))
            rows.append((f"{method} (n={n})",n,r["value"],abs(r["value"]-0.2),r["runtime"]))
    for method in ("euler","rk4"):
        r=solve(method,dict(f="y",x0=0,y0=1,h=0.1,n=10))
        rows.append((method,10,r["value"],abs(r["value"]-math.e),r["runtime"]))
    return rows

if __name__=="__main__":
    print("Method | Iterations or n | Approximation | Absolute error | Runtime (ms)")
    for method,n,value,error,ms in numerical_cases():
        print(f"{method:18} {n:4} {value:14.10f} {error:12.5g} {ms:8.4f}")
    print(interpret("Use bisection for x cubed minus x minus two between one and two tolerance zero point zero zero one."))
