#!/usr/bin/env python3
"""Generates the profile header: name, role and one slowly rotating 3D form.
Two variants so the header follows GitHub's light or dark theme."""
import math, os, sys

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"


def f(x):
    s = f"{x:.1f}"
    return s[:-2] if s.endswith(".0") else s


def rot_y(p, a):
    x, y, z = p
    c, s = math.cos(a), math.sin(a)
    return (x * c + z * s, y, -x * s + z * c)


def rot_x(p, a):
    x, y, z = p
    c, s = math.cos(a), math.sin(a)
    return (x, y * c - z * s, y * s + z * c)


def project(p, cx, cy, scale, persp=5.0):
    x, y, z = p
    k = persp / (persp - z)
    return cx + x * scale * k, cy - y * scale * k, z


def icosahedron():
    vs = [(0, 1, 0), (0, -1, 0)]
    h, r = 1 / math.sqrt(5), 2 / math.sqrt(5)
    for i in range(5):
        a = 2 * math.pi * i / 5
        vs.append((r * math.cos(a), h, r * math.sin(a)))
    for i in range(5):
        a = 2 * math.pi * i / 5 + math.pi / 5
        vs.append((r * math.cos(a), -h, r * math.sin(a)))
    emin = min(math.dist(vs[i], vs[j]) for i in range(12) for j in range(i + 1, 12))
    edges = [(i, j) for i in range(12) for j in range(i + 1, 12) if abs(math.dist(vs[i], vs[j]) - emin) < 1e-6]
    return vs, edges


def form(cx, cy, scale, color, dur=9, frames=40):
    """Icosahedron with its 5-fold axis vertical, so a 72 degree turn loops seamlessly."""
    vs, edges = icosahedron()
    tilt = math.radians(-18)
    pts = [[project(rot_x(rot_y(v, (2 * math.pi / 5) * k / frames), tilt), cx, cy, scale) for v in vs]
           for k in range(frames + 1)]
    out = []
    for i, j in edges:
        ds, ops = [], []
        for fr in pts:
            (x1, y1, z1), (x2, y2, z2) = fr[i], fr[j]
            ds.append(f"M{f(x1)} {f(y1)}L{f(x2)} {f(y2)}")
            ops.append(f"{0.14 + 0.76 * ((z1 + z2) / 2 + 1) / 2:.2f}")
        out.append(
            f'<path d="{ds[0]}"><animate attributeName="d" dur="{dur}s" repeatCount="indefinite" values="{";".join(ds)}"/>'
            f'<animate attributeName="stroke-opacity" dur="{dur}s" repeatCount="indefinite" values="{";".join(ops)}"/></path>'
        )
    dots = []
    for i in range(12):
        xs = ";".join(f(fr[i][0]) for fr in pts)
        ys = ";".join(f(fr[i][1]) for fr in pts)
        op = ";".join(f"{0.2 + 0.8 * (fr[i][2] + 1) / 2:.2f}" for fr in pts)
        dots.append(
            f'<circle r="2.6" cx="{f(pts[0][i][0])}" cy="{f(pts[0][i][1])}">'
            f'<animate attributeName="cx" dur="{dur}s" repeatCount="indefinite" values="{xs}"/>'
            f'<animate attributeName="cy" dur="{dur}s" repeatCount="indefinite" values="{ys}"/>'
            f'<animate attributeName="fill-opacity" dur="{dur}s" repeatCount="indefinite" values="{op}"/></circle>'
        )
    return (f'<g fill="none" stroke="{color}" stroke-width="1.3" stroke-linecap="round">{"".join(out)}</g>'
            f'<g fill="{color}">{"".join(dots)}</g>')


def header(theme):
    fg, muted, line, accent = {
        "dark": ("#f0f6fc", "#9198a1", "#3d444d", "#f0f6fc"),
        "light": ("#1f2328", "#59636e", "#d1d9e0", "#1f2328"),
    }[theme]
    W, H = 1200, 340
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t">
<title id="t">Archit Shah. AI-native digital marketing strategist, Kolkata.</title>
<g font-family="{SANS}">
  <text x="0" y="120" font-size="76" font-weight="600" letter-spacing="-2.4" fill="{fg}">Archit Shah</text>
  <text x="2" y="178" font-size="28" font-weight="400" letter-spacing="-0.3" fill="{muted}">AI-native digital marketing strategist.</text>
  <line x1="2" y1="232" x2="64" y2="232" stroke="{line}" stroke-width="2"/>
  <text x="2" y="276" font-family="{MONO}" font-size="17" letter-spacing="1.5" fill="{muted}">KOLKATA, INDIA</text>
</g>
{form(1010, 168, 132, accent)}
</svg>"""
    with open(os.path.join(OUT, f"header-{theme}.svg"), "w") as fh:
        fh.write(svg)
    print(theme, len(svg) // 1024, "KB")


header("dark")
header("light")
