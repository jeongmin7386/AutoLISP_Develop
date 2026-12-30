"""Independent polygon contact reference for the CI11 Lisp host doubles."""
from math import atan2, cos, hypot, pi, sin, sqrt, tau


def ellipse(n=24):
    return [[14.*cos(tau*i/n), 9.*sin(tau*i/n), 0.] for i in range(n)]


def trilobe(n=24):
    vertices = []
    for i in range(n):
        t = tau*i/n
        r = 12.-1.1*cos(3.*(t-pi/2.))
        vertices.append([r*cos(t), r*sin(t), 0.])
    return vertices


def custom(n=36):
    """Support-law profile with a half-cosine rise, dwell, return and dwell."""
    vertices = []
    width = 140.*pi/180.
    for i in reversed(range(n)):
        a = tau*i/n
        t = min(pi, (a % pi)*pi/width)
        sign = 1. if a < pi else -1.
        y = 12.-sign*2.*cos(t)
        x = sign*2.*pi/width*sin(t)
        vertices.append([x*cos(a)+y*sin(a), y*cos(a)-x*sin(a), 0.])
    return vertices


def prism(vertices, angle=0., pivot=(0., 0., 0.), depth=10.):
    """PRISM returns WCS XY coordinates, and separate lower and upper Z."""
    px, py, pz = pivot
    c, s = cos(angle), sin(angle)
    return ["PRISM", pz, pz+depth,
            *[[px+c*x-s*y, py+s*x+c*y, 0.] for x, y, _ in vertices]]


def _contact(vertices, radius, angle):
    pts = prism(vertices, angle)[3:]
    if not radius:
        y = max(v[1] for v in pts)
        tolerance = 8.e-15*max(hypot(x, y) for x, y, _ in pts)
        xs = [v[0] for v in pts if y-v[1] <= tolerance]
        return y, sum(xs)/len(xs), y, 0., 1., 0.

    # The highest centre on x=0 touching p is p.y+sqrt(r²-p.x²).
    # Maximize this concave function separately on every finite edge.
    best = None
    prefix = 0.
    for i, (x0, y0, _) in enumerate(pts):
        x1, y1, _ = pts[(i+1) % len(pts)]
        dx, dy = x1-x0, y1-y0
        length = hypot(dx, dy)
        if dx:
            stationary_x = (radius if dx > 0. else -radius)*dy/length
            t = (stationary_x-x0)/dx
        else:
            t = float(dy > 0.)
        t = min(1., max(0., t))
        x, y = x0+t*dx, y0+t*dy
        if abs(x) <= radius:
            rise = sqrt(max(0., radius**2-x*x))
            if best is None or y+rise > best[0]:
                best = y+rise, x, y, -x/radius, rise/radius, i, t, prefix+t*length
        prefix += length

    # Unwrap the boundary abscissa using the polar angle of the roller
    # centre in the cam frame. It cannot differ from the contacting point's
    # direction by more than pi/2 on a convex profile enclosing the pin.
    h, x, y, nx, ny, index, t, arc = best
    x0, y0, _ = vertices[index]
    x1, y1, _ = vertices[(index+1) % len(vertices)]
    initial = atan2(vertices[0][1], vertices[0][0])
    polar = initial + (atan2(y0, x0)-initial) % tau
    polar += atan2(t*(x0*y1-y0*x1), (1.-t)*(x0*x0+y0*y0)+t*(x0*x1+y0*y1))
    arc += prefix*round((pi/2.-angle-polar)/tau)
    # No slip: roller spin equals boundary travel/r plus normal rotation.
    return h, x, y, nx, ny, arc/radius+atan2(-nx, ny)


def track(vertices, roller_radius, angle):
    """Compute a CI11 TRACK reply without calling the managed solver."""
    if not 12 <= len(vertices) <= 720 or roller_radius < 0.:
        return "UNPROVEN"
    distances, sweep = [], 0.
    for i, (x, y, _) in enumerate(vertices):
        a, b, _ = vertices[i-1]
        u, v, _ = vertices[(i+1) % len(vertices)]
        if a*y-b*x <= 0. or (x-a)*(v-y)-(y-b)*(u-x) <= 0.:
            return "UNPROVEN"
        distances.append((a*y-b*x)/hypot(x-a, y-b))
        sweep += atan2(a*y-b*x, a*x+b*y)
    if abs(sweep-tau) > 1.e-9:
        return "UNPROVEN"
    maximum = max(hypot(x, y) for x, y, _ in vertices)
    h, x, y, nx, ny, spin = _contact(vertices, roller_radius, angle)
    if roller_radius:
        spin -= _contact(vertices, roller_radius, 0.)[-1]
    return ["TRACK", h, x, y, nx, ny, spin, min(distances)+roller_radius,
            maximum+roller_radius, maximum]
