"""Core differentiation and one-step ODE formulas retained from the original GUI."""

def numerical_derivative(f, x, h=1e-6, method="Central"):
    if method == "Forward":
        return (f(x + h) - f(x)) / h
    elif method == "Backward":
        return (f(x) - f(x - h)) / h
    else:  # Central
        return (f(x + h) - f(x - h)) / (2*h)

def euler_step(f, x0, y0, h):
    return y0 + h*f(x0, y0)

def rk4_step(f, x0, y0, h):
    k1 = h*f(x0, y0)
    k2 = h*f(x0 + h/2, y0 + k1/2)
    k3 = h*f(x0 + h/2, y0 + k2/2)
    k4 = h*f(x0 + h, y0 + k3)
    return y0 + (k1 + 2*k2 + 2*k3 + k4)/6
