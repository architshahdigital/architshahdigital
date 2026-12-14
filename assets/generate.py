#!/usr/bin/env python3
"""Generates the animated SVG assets for the profile README."""
import math, os, sys

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)

SANS = "'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "Menlo, Consolas, 'DejaVu Sans Mono', 'Liberation Mono', monospace"
CYAN, VIOLET, PINK, GREEN = "#22d3ee", "#a78bfa", "#f472b6", "#34d399"


def f(x):
    s = f"{x:.1f}"
    return s[:-2] if s.endswith(".0") else s


def write(name, body):
    with open(os.path.join(OUT, name), "w") as fh:
        fh.write(body)
    print(name, len(body.encode()) // 1024, "KB")


# ---------- 3D helpers ----------
def rot_y(p, a):
    x, y, z = p
    c, s = math.cos(a), math.sin(a)
    return (x * c + z * s, y, -x * s + z * c)


def rot_x(p, a):
    x, y, z = p
    c, s = math.cos(a), math.sin(a)
    return (x, y * c - z * s, y * s + z * c)


def project(p, cx, cy, scale, persp=4.5):
    x, y, z = p
    k = persp / (persp - z)
    return cx + x * scale * k, cy - y * scale * k, z


# ---------- icosahedron (5-fold axis vertical, so 72 degrees loops seamlessly) ----------
def icosahedron():
    vs = [(0, 1, 0), (0, -1, 0)]
    h = 1 / math.sqrt(5)
    r = 2 / math.sqrt(5)
    for i in range(5):
        a = 2 * math.pi * i / 5
        vs.append((r * math.cos(a), h, r * math.sin(a)))
    for i in range(5):
        a = 2 * math.pi * i / 5 + math.pi / 5
        vs.append((r * math.cos(a), -h, r * math.sin(a)))
    d = lambda a, b: math.dist(a, b)
    emin = min(d(vs[i], vs[j]) for i in range(12) for j in range(i + 1, 12))
    edges = [(i, j) for i in range(12) for j in range(i + 1, 12) if abs(d(vs[i], vs[j]) - emin) < 1e-6]
    return vs, edges


def poly3d(cx, cy, scale, tilt, frames, dur, grad, vertex_color, period=2 * math.pi / 5):
    vs, edges = icosahedron()
    out = []
    pts = []  # per frame projected vertices
    for k in range(frames + 1):
        a = period * k / frames
        fr = [project(rot_x(rot_y(v, a), tilt), cx, cy, scale) for v in vs]
        pts.append(fr)
    for (i, j) in edges:
        ds, ops = [], []
        for fr in pts:
            (x1, y1, z1), (x2, y2, z2) = fr[i], fr[j]
            ds.append(f"M{f(x1)} {f(y1)}L{f(x2)} {f(y2)}")
            z = (z1 + z2) / 2
            ops.append(f"{0.18 + 0.82 * (z + 1) / 2:.2f}")
        out.append(
            f'<path stroke="url(#{grad})" stroke-width="2" stroke-linecap="round" d="{ds[0]}">'
            f'<animate attributeName="d" dur="{dur}s" repeatCount="indefinite" values="{";".join(ds)}"/>'
            f'<animate attributeName="stroke-opacity" dur="{dur}s" repeatCount="indefinite" values="{";".join(ops)}"/></path>'
        )
    for i in range(12):
        xs = ";".join(f(fr[i][0]) for fr in pts)
        ys = ";".join(f(fr[i][1]) for fr in pts)
        rs = ";".join(f"{2.2 + 2.2 * (fr[i][2] + 1) / 2:.1f}" for fr in pts)
        out.append(
            f'<circle fill="{vertex_color}" filter="url(#glow)" cx="{f(pts[0][i][0])}" cy="{f(pts[0][i][1])}" r="3">'
            f'<animate attributeName="cx" dur="{dur}s" repeatCount="indefinite" values="{xs}"/>'
            f'<animate attributeName="cy" dur="{dur}s" repeatCount="indefinite" values="{ys}"/>'
            f'<animate attributeName="r" dur="{dur}s" repeatCount="indefinite" values="{rs}"/></circle>'
        )
    return "".join(out)


# ---------- wireframe globe (8 meridians, so 22.5 degrees loops seamlessly) ----------
def globe(cx, cy, R, tilt, dur, color, n_mer=8, n_par=5, samples=28, frames=8):
    out = []
    step = math.pi / n_mer
    # parallels: static ellipses
    for i in range(1, n_par + 1):
        lat = -math.pi / 2 + math.pi * i / (n_par + 1)
        y, r = math.sin(lat), math.cos(lat)
        front, back = [], []
        for s in range(samples + 1):
            t = 2 * math.pi * s / samples
            p = rot_x((r * math.cos(t), y, r * math.sin(t)), tilt)
            (front if p[2] >= 0 else back).append(project(p, cx, cy, R, 9))
        ring = [project(rot_x((r * math.cos(2 * math.pi * s / 64), y, r * math.sin(2 * math.pi * s / 64)), tilt), cx, cy, R, 9) for s in range(65)]
        segs_f, segs_b = [], []
        for a, b in zip(ring, ring[1:]):
            seg = f"M{f(a[0])} {f(a[1])}L{f(b[0])} {f(b[1])}"
            (segs_f if (a[2] + b[2]) >= 0 else segs_b).append(seg)
        out.append(f'<path d="{"".join(segs_b)}" stroke="{color}" stroke-opacity="0.15" stroke-width="1.2"/>')
        out.append(f'<path d="{"".join(segs_f)}" stroke="{color}" stroke-opacity="0.75" stroke-width="1.4"/>')
    # meridians: animated half circles (front and back) over a 180/n_mer rotation
    for m in range(n_mer):
        dfront, dback = [], []
        for k in range(frames + 1):
            a = m * step + step * k / frames
            # great circle through the poles at longitude a; find split where z=0
            def P(t):
                return rot_x((math.cos(t) * math.cos(a), math.sin(t), math.cos(t) * math.sin(a)), tilt)
            # z(t) = A cos t + B sin t ; zero at t0
            zc, zs = P(0)[2], P(math.pi / 2)[2]
            t0 = math.atan2(-zc, zs)
            mid = P(t0 + math.pi / 2)[2]
            if mid < 0:
                t0 += math.pi
            ptsf = [project(P(t0 + math.pi * s / samples), cx, cy, R, 9) for s in range(samples + 1)]
            ptsb = [project(P(t0 + math.pi + math.pi * s / samples), cx, cy, R, 9) for s in range(samples + 1)]
            dfront.append("M" + "L".join(f"{f(x)} {f(y)}" for x, y, _ in ptsf))
            dback.append("M" + "L".join(f"{f(x)} {f(y)}" for x, y, _ in ptsb))
        for ds, op, w in ((dback, 0.15, 1.2), (dfront, 0.8, 1.4)):
            out.append(
                f'<path d="{ds[0]}" stroke="{color}" stroke-opacity="{op}" stroke-width="{w}" fill="none">'
                f'<animate attributeName="d" dur="{dur}s" repeatCount="indefinite" values="{";".join(ds)}"/></path>'
            )
    return "".join(out)


DEFS = f"""
<linearGradient id="brand" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="{CYAN}"/><stop offset="0.5" stop-color="{VIOLET}"/><stop offset="1" stop-color="{PINK}"/>
</linearGradient>
<filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
  <feGaussianBlur stdDeviation="2.4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<filter id="softglow" x="-20%" y="-60%" width="140%" height="220%">
  <feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
"""


# ======================= HERO =======================
def hero():
    W, H = 1200, 420
    hz = 268  # horizon
    parts = []
    # perspective floor: converging verticals
    vx = 880
    for i in range(-18, 19):
        x = vx + i * 85
        parts.append(f'<line x1="{vx + i * 6}" y1="{hz}" x2="{x}" y2="{H}"/>')
    # horizontal lines moving toward the viewer
    for i in range(8):
        parts.append(
            f'<line x1="0" x2="{W}" y1="{hz}" y2="{hz}">'
            f'<animate attributeName="y1" values="{hz};{H}" dur="4s" begin="-{i * 0.5}s" repeatCount="indefinite" calcMode="spline" keyTimes="0;1" keySplines="0.55 0 1 0.6"/>'
            f'<animate attributeName="y2" values="{hz};{H}" dur="4s" begin="-{i * 0.5}s" repeatCount="indefinite" calcMode="spline" keyTimes="0;1" keySplines="0.55 0 1 0.6"/>'
            f'<animate attributeName="stroke-opacity" values="0;0.9;0.9" keyTimes="0;0.25;1" dur="4s" begin="-{i * 0.5}s" repeatCount="indefinite"/>'
            f"</line>"
        )
    floor = "".join(parts)

    # typing lines
    phrases = [
        "I turn AI workflows into brand growth.",
        "Agentic AI · LLM workflows · Performance SEO",
        "D2C · E-commerce · Performance marketing",
        "I design and build: web, content, campaigns.",
    ]
    cw, x0, ty = 11.4, 112, 300
    slot, type_t, hold_t, del_t = 5.2, 2.2, 2.2, 0.5
    T = slot * len(phrases)
    texts = []
    cursor_t, cursor_x = [0.0], [x0]
    for pi_, ph in enumerate(phrases):
        n = len(ph)
        st = pi_ * slot
        kt, kv = [0.0], [0]
        if st > 0:
            kt.append(st / T); kv.append(0)
        for c in range(1, n + 1):
            t = st + type_t * c / n
            kt.append(t / T); kv.append(c * cw)
            cursor_t.append(t); cursor_x.append(x0 + c * cw)
        t_hold = st + type_t + hold_t
        kt.append(t_hold / T); kv.append(n * cw)
        cursor_t.append(t_hold); cursor_x.append(x0 + n * cw)
        steps = 6
        for c in range(1, steps + 1):
            t = t_hold + del_t * c / steps
            w = n * cw * (1 - c / steps)
            kt.append(t / T); kv.append(w)
            cursor_t.append(t); cursor_x.append(x0 + w)
        if kt[-1] < 1:
            kt.append(1.0); kv.append(0)
        kts = ";".join(f"{k:.4f}" for k in kt)
        kvs = ";".join(f(v) for v in kv)
        texts.append(
            f'<clipPath id="tc{pi_}"><rect x="{x0}" y="{ty - 24}" height="34" width="0">'
            f'<animate attributeName="width" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kts}" values="{kvs}"/></rect></clipPath>'
            f'<text clip-path="url(#tc{pi_})" x="{x0}" y="{ty}" font-family="{MONO}" font-size="19" fill="#e6edf3" textLength="{f(n * cw)}" lengthAdjust="spacingAndGlyphs">{ph}</text>'
        )
    if cursor_t[-1] < T:
        cursor_t.append(T); cursor_x.append(x0)
    ckt = ";".join(f"{t / T:.4f}" for t in cursor_t)
    ckv = ";".join(f(x) for x in cursor_x)
    cursor = (
        f'<rect x="{x0}" y="{ty - 18}" width="10" height="22" rx="1.5" fill="{CYAN}">'
        f'<animate attributeName="x" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{ckt}" values="{ckv}"/>'
        f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" dur="1s" repeatCount="indefinite"/></rect>'
    )

    poly = poly3d(905, 168, 112, math.radians(-16), 36, 9, "polygrad", "#e0f7ff")

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">
<title id="t">Archit Shah, AI-native Digital Marketing Strategist</title>
<desc id="d">Animated banner with a rotating 3D icosahedron over a moving perspective grid.</desc>
<defs>{DEFS}
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0a0e16"/><stop offset="1" stop-color="#0d1117"/></linearGradient>
<radialGradient id="g1" cx="0.18" cy="0.1" r="0.55"><stop offset="0" stop-color="{VIOLET}" stop-opacity="0.28"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient>
<radialGradient id="g2" cx="0.76" cy="0.42" r="0.4"><stop offset="0" stop-color="{CYAN}" stop-opacity="0.22"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></radialGradient>
<radialGradient id="core" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#ffffff" stop-opacity="0.9"/><stop offset="0.25" stop-color="{CYAN}" stop-opacity="0.6"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient>
<linearGradient id="polygrad" gradientUnits="userSpaceOnUse" x1="790" y1="60" x2="1020" y2="280"><stop offset="0" stop-color="{CYAN}"/><stop offset="0.55" stop-color="{VIOLET}"/><stop offset="1" stop-color="{PINK}"/></linearGradient>
<linearGradient id="name" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="1100" y2="0">
  <stop offset="0" stop-color="#ffffff"/><stop offset="0.25" stop-color="{CYAN}"/><stop offset="0.5" stop-color="{VIOLET}"/><stop offset="0.75" stop-color="{PINK}"/><stop offset="1" stop-color="#ffffff"/>
  <animateTransform attributeName="gradientTransform" type="translate" values="-550 0;0 0;-550 0" dur="10s" repeatCount="indefinite"/>
</linearGradient>
<linearGradient id="floorfade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0d1117" stop-opacity="1"/><stop offset="0.35" stop-color="#0d1117" stop-opacity="0"/></linearGradient>
<clipPath id="card"><rect width="{W}" height="{H}" rx="18"/></clipPath>
</defs>
<g clip-path="url(#card)">
<rect width="{W}" height="{H}" fill="url(#bg)"/>
<rect width="{W}" height="{H}" fill="url(#g1)"><animate attributeName="opacity" values="0.7;1;0.7" dur="7s" repeatCount="indefinite"/></rect>
<rect width="{W}" height="{H}" fill="url(#g2)"><animate attributeName="opacity" values="1;0.6;1" dur="6s" repeatCount="indefinite"/></rect>
<g stroke="{VIOLET}" stroke-opacity="0.35" stroke-width="1">{floor}</g>
<rect y="{hz}" width="{W}" height="{H - hz}" fill="url(#floorfade)"/>
<line x1="0" y1="{hz}" x2="{W}" y2="{hz}" stroke="url(#brand)" stroke-opacity="0.6" stroke-width="1.5"/>
<ellipse cx="905" cy="300" rx="120" ry="16" fill="{CYAN}" opacity="0.14" filter="url(#softglow)"/>
<g>
  <circle cx="905" cy="168" r="70" fill="url(#core)"><animate attributeName="r" values="58;74;58" dur="4s" repeatCount="indefinite"/></circle>
  <g fill="none">{poly}</g>
  <ellipse cx="905" cy="168" rx="165" ry="38" fill="none" stroke="{CYAN}" stroke-opacity="0.35" stroke-width="1.2" transform="rotate(-14 905 168)" stroke-dasharray="4 7">
    <animate attributeName="stroke-dashoffset" values="0;-110" dur="5s" repeatCount="indefinite"/></ellipse>
  <circle r="5" fill="{PINK}" filter="url(#glow)"><animateMotion dur="6s" repeatCount="indefinite" path="M1065.1 128.1 A165 38 -14 1 1 744.9 207.9 A165 38 -14 1 1 1065.1 128.1" rotate="0"/></circle>
  <ellipse cx="905" cy="168" rx="140" ry="54" fill="none" stroke="{VIOLET}" stroke-opacity="0.25" stroke-width="1" transform="rotate(24 905 168)"/>
</g>
<g font-family="{SANS}">
  <text x="80" y="104" font-size="20" fill="#8b949e" letter-spacing="4">HI, I'M</text>
  <text x="78" y="172" font-size="66" font-weight="800" fill="url(#name)" letter-spacing="-1" filter="url(#softglow)">Archit Shah</text>
  <text x="80" y="214" font-size="22" font-weight="600" fill="#e6edf3">AI-native Digital Marketing Strategist</text>
  <text x="80" y="244" font-size="16" fill="#8b949e" letter-spacing="1">KOLKATA, INDIA  ·  OPEN TO REMOTE AND GLOBAL OPPORTUNITIES</text>
</g>
<rect x="72" y="272" width="560" height="42" rx="10" fill="#0d1117" fill-opacity="0.85" stroke="#30363d"/>
<text x="88" y="300" font-family="{MONO}" font-size="19" fill="{GREEN}">❯</text>
{''.join(texts)}
{cursor}
<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="18" fill="none" stroke="url(#brand)" stroke-opacity="0.55" stroke-width="1.5"/>
</g>
</svg>"""
    write("hero.svg", svg)


# ======================= TERMINAL =======================
def terminal():
    W, H = 1200, 520
    rows = [
        ("OS", "macOS / AI Agent Core"),
        ("Role", "AI-Native Growth PM &amp; Marketer"),
        ("Focus", "Agentic AI, LLM Workflows, Performance SEO"),
        ("AI Tools", "Claude, ChatGPT, Gemini, Remotion"),
        ("Design", "Midjourney, ElevenLabs, CapCut"),
        ("Web/E-com", "React, FastAPI, Shopify, WordPress"),
        ("Active", "Course Upgrader AI Agent"),
        ("Base", "Kolkata, India (UTC+05:30)"),
    ]
    x = 480
    y0 = 150
    lines = []
    lines.append(
        f'<text x="{x}" y="112" font-size="18"><tspan fill="{GREEN}">archit</tspan><tspan fill="#8b949e">@</tspan><tspan fill="{CYAN}">ai-core</tspan><tspan fill="#8b949e"> ~ $ </tspan><tspan fill="#e6edf3">neofetch</tspan></text>'
    )
    lines.append(f'<line x1="{x}" y1="{y0 - 14}" x2="{x + 430}" y2="{y0 - 14}" stroke="#30363d"/>')
    for i, (k, v) in enumerate(rows):
        y = y0 + 12 + i * 31
        b = 0.4 + i * 0.18
        lines.append(
            f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{b:.2f}s" dur="0.35s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" from="-12 0" to="0 0" begin="{b:.2f}s" dur="0.35s" fill="freeze"/>'
            f'<text x="{x}" y="{y}" font-size="17"><tspan fill="url(#brand)" font-weight="700">{k}</tspan><tspan fill="#8b949e">: </tspan><tspan fill="#e6edf3">{v}</tspan></text></g>'
        )
    # colour blocks
    cols = ["#f85149", "#f0883e", "#d29922", GREEN, CYAN, "#58a6ff", VIOLET, PINK]
    by = y0 + 12 + len(rows) * 31 - 8
    b = 0.4 + len(rows) * 0.18
    blocks = "".join(f'<rect x="{x + i * 30}" y="{by}" width="26" height="14" rx="3" fill="{c}"/>' for i, c in enumerate(cols))
    lines.append(f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{b:.2f}s" dur="0.4s" fill="freeze"/>{blocks}</g>')
    # status bar
    sy = by + 52
    b2 = b + 0.5
    lines.append(
        f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{b2:.2f}s" dur="0.3s" fill="freeze"/>'
        f'<text x="{x}" y="{sy}" font-size="17"><tspan fill="{GREEN}">archit</tspan><tspan fill="#8b949e">@</tspan><tspan fill="{CYAN}">ai-core</tspan><tspan fill="#8b949e"> ~ $ </tspan><tspan fill="#e6edf3">./status.sh</tspan></text>'
        f'<rect x="{x}" y="{sy + 14}" width="420" height="14" rx="7" fill="#161b22" stroke="#30363d"/>'
        f'<rect x="{x}" y="{sy + 14}" width="0" height="14" rx="7" fill="url(#brand)"><animate attributeName="width" from="0" to="420" begin="{b2 + 0.3:.2f}s" dur="2.2s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.3 0 0.2 1"/></rect>'
        f'<text x="{x + 436}" y="{sy + 26}" font-size="16" fill="#e6edf3" opacity="0">100% Upskilled<animate attributeName="opacity" from="0" to="1" begin="{b2 + 2.4:.2f}s" dur="0.3s" fill="freeze"/></text>'
        f'<rect x="{x + 568}" y="{sy + 13}" width="9" height="17" fill="{CYAN}" opacity="0"><animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.01;0.5;0.51" begin="{b2 + 2.6:.2f}s" dur="1s" repeatCount="indefinite"/></rect>'
        f"</g>"
    )
    gl = globe(230, 285, 150, math.radians(-22), 3, GREEN)
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">
<title id="t">neofetch: Archit Shah's stack</title>
<desc id="d">Terminal card with a rotating 3D wireframe globe and Archit's role, focus areas and tools.</desc>
<defs>{DEFS}
<radialGradient id="halo" cx="0.5" cy="0.5" r="0.5"><stop offset="0.55" stop-color="{GREEN}" stop-opacity="0.16"/><stop offset="1" stop-color="{GREEN}" stop-opacity="0"/></radialGradient>
<radialGradient id="sph" cx="0.38" cy="0.32" r="0.75"><stop offset="0" stop-color="{GREEN}" stop-opacity="0.18"/><stop offset="1" stop-color="#0d1117" stop-opacity="0"/></radialGradient>
<clipPath id="card"><rect width="{W}" height="{H}" rx="16"/></clipPath>
</defs>
<g clip-path="url(#card)">
<rect width="{W}" height="{H}" fill="#0d1117"/>
<rect width="{W}" height="48" fill="#161b22"/>
<line x1="0" y1="48" x2="{W}" y2="48" stroke="#30363d"/>
<circle cx="30" cy="24" r="7" fill="#ff5f57"/><circle cx="54" cy="24" r="7" fill="#febc2e"/><circle cx="78" cy="24" r="7" fill="#28c840"/>
<text x="{W / 2}" y="30" text-anchor="middle" font-family="{MONO}" font-size="15" fill="#8b949e">archit@ai-core: ~</text>
<circle cx="230" cy="285" r="200" fill="url(#halo)"><animate attributeName="r" values="185;205;185" dur="5s" repeatCount="indefinite"/></circle>
<circle cx="230" cy="285" r="150" fill="url(#sph)" stroke="{GREEN}" stroke-opacity="0.5" stroke-width="1.5"/>
<g fill="none" stroke-linecap="round">{gl}</g>
<ellipse cx="230" cy="285" rx="190" ry="46" fill="none" stroke="{CYAN}" stroke-opacity="0.35" stroke-dasharray="3 6" transform="rotate(-18 230 285)"><animate attributeName="stroke-dashoffset" values="0;-90" dur="4s" repeatCount="indefinite"/></ellipse>
<circle r="5" fill="{CYAN}" filter="url(#glow)"><animateMotion dur="5s" repeatCount="indefinite" path="M410.7 226.3 A190 46 -18 1 1 49.3 343.7 A190 46 -18 1 1 410.7 226.3"/></circle>
<g font-family="{MONO}">{''.join(lines)}</g>
<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="16" fill="none" stroke="#30363d" stroke-width="1.5"/>
</g>
</svg>"""
    write("terminal.svg", svg)


def text_w(t, size=17):
    w = 0
    for ch in t:
        if ch in "ilIj.,()'|": w += 0.28
        elif ch == " ": w += 0.28
        elif ch in "mwMW": w += 0.85
        elif ch.isupper() or ch.isdigit(): w += 0.66
        else: w += 0.54
    return w * size


# ======================= TOOLS MARQUEE =======================
def tools():
    W, H = 1200, 196
    groups = [
        [("Claude", CYAN), ("ChatGPT", CYAN), ("Gemini", CYAN), ("Perplexity", CYAN), ("Grok", CYAN), ("Higgsfield", VIOLET),
         ("Remotion", VIOLET), ("Midjourney", VIOLET), ("Ideogram", VIOLET), ("Reframer", VIOLET), ("Pixverse", VIOLET),
         ("ElevenLabs", VIOLET), ("GLM", CYAN), ("Hermes Agent", CYAN)],
        [("Meta Ads", PINK), ("Google Ads", PINK), ("GA4", PINK), ("Semrush", PINK), ("Ahrefs", PINK), ("AIOSEO", PINK),
         ("HubSpot", PINK), ("Canva", "#f0883e"), ("CapCut", "#f0883e"), ("Shopify (Liquid)", GREEN), ("WordPress", GREEN),
         ("HTML5", GREEN), ("CSS3", GREEN), ("JavaScript", GREEN), ("Tailwind CSS", GREEN), ("Bootstrap", GREEN)],
    ]
    rows = []
    for r, items in enumerate(groups):
        x = 0
        pills = []
        for name, c in items:
            w = 36 + text_w(name) + 22
            pills.append(
                f'<g transform="translate({f(x)} 0)"><rect width="{f(w)}" height="44" rx="22" fill="#161b22" stroke="{c}" stroke-opacity="0.55"/>'
                f'<circle cx="22" cy="22" r="5" fill="{c}"/><text x="36" y="28.5" font-size="17" fill="#e6edf3">{name}</text></g>'
            )
            x += w + 14
        span = x
        seq = "".join(pills)
        dur = span / 45
        frm, to = ("0", f"-{f(span)}") if r == 0 else (f"-{f(span)}", "0")
        y = 52 + r * 64
        rows.append(
            f'<g transform="translate(0 {y})"><g>{seq}<g transform="translate({f(span)} 0)">{seq}</g><g transform="translate({f(2 * span)} 0)">{seq}</g>'
            f'<animateTransform attributeName="transform" type="translate" from="{frm} 0" to="{to} 0" dur="{dur:.1f}s" repeatCount="indefinite"/></g></g>'
        )
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t">
<title id="t">Tools: Claude, ChatGPT, Gemini, Perplexity, Grok, Higgsfield, Remotion, Midjourney, Ideogram, Reframer, Pixverse, ElevenLabs, GLM, Hermes Agent, Meta Ads, Google Ads, GA4, Semrush, Ahrefs, AIOSEO, HubSpot, Canva, CapCut, Shopify, WordPress, HTML5, CSS3, JavaScript, Tailwind CSS, Bootstrap</title>
<defs>
<linearGradient id="fade" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#0d1117"/><stop offset="0.08" stop-color="#0d1117" stop-opacity="0"/><stop offset="0.92" stop-color="#0d1117" stop-opacity="0"/><stop offset="1" stop-color="#0d1117"/></linearGradient>
<clipPath id="card"><rect width="{W}" height="{H}" rx="16"/></clipPath>
</defs>
<g clip-path="url(#card)" font-family="{SANS}">
<rect width="{W}" height="{H}" fill="#0d1117"/>
{''.join(rows)}
<rect width="{W}" height="{H}" fill="url(#fade)"/>
<text x="{W / 2}" y="32" text-anchor="middle" font-family="{MONO}" font-size="13" fill="#8b949e" letter-spacing="3">AI AND AUTOMATION  ·  MARKETING AND SEO  ·  DESIGN AND VIDEO  ·  WEB AND E-COMMERCE</text>
<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="16" fill="none" stroke="#30363d" stroke-width="1.5"/>
</g>
</svg>"""
    write("tools.svg", svg)


# ======================= DIVIDER & FOOTER =======================
def divider():
    W, H = 1200, 10
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
<linearGradient id="l" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#30363d" stop-opacity="0"/><stop offset="0.5" stop-color="#30363d"/><stop offset="1" stop-color="#30363d" stop-opacity="0"/></linearGradient>
<linearGradient id="beam" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{CYAN}" stop-opacity="0"/><stop offset="0.5" stop-color="{VIOLET}"/><stop offset="1" stop-color="{PINK}" stop-opacity="0"/></linearGradient>
</defs>
<rect y="4.5" width="{W}" height="1" fill="url(#l)"/>
<rect y="3.5" width="220" height="3" rx="1.5" fill="url(#beam)"><animate attributeName="x" values="-240;{W + 20}" dur="4s" repeatCount="indefinite"/></rect>
</svg>"""
    write("divider.svg", svg)


def footer():
    W, H = 1200, 150

    def wave(amp, phase, yb):
        pts = []
        for i in range(0, 2 * W + 1, 40):
            pts.append((i, yb + amp * math.sin(2 * math.pi * i / 600 + phase)))
        d = f"M{pts[0][0]} {f(pts[0][1])}" + "".join(f"L{x} {f(y)}" for x, y in pts[1:]) + f"L{2 * W} {H}L0 {H}Z"
        return d

    layers = []
    for i, (amp, yb, op, dur, col) in enumerate([(12, 70, 0.25, 14, VIOLET), (10, 86, 0.35, 10, CYAN), (8, 104, 0.6, 7, "url(#brand)")]):
        layers.append(
            f'<path d="{wave(amp, i, yb)}" fill="{col}" fill-opacity="{op}">'
            f'<animateTransform attributeName="transform" type="translate" values="0 0;-600 0" dur="{dur}s" repeatCount="indefinite"/></path>'
        )
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>{DEFS}<clipPath id="c"><rect width="{W}" height="{H}" rx="16"/></clipPath></defs>
<g clip-path="url(#c)">{''.join(layers)}
<text x="{W / 2}" y="134" text-anchor="middle" font-family="{SANS}" font-size="15" fill="#0d1117" font-weight="700" letter-spacing="4">THANKS FOR VISITING</text></g>
</svg>"""
    write("footer.svg", svg)



# ======================= BUTTONS =======================
def icon(kind, c):
    if kind == "linkedin":
        return f'<rect x="-11" y="-11" width="22" height="22" rx="5" fill="{c}"/><text x="0" y="5.5" text-anchor="middle" font-family="{SANS}" font-size="14" font-weight="800" fill="#0d1117">in</text>'
    if kind == "web":
        return (f'<g fill="none" stroke="{c}" stroke-width="1.8"><circle r="10"/><ellipse rx="4.5" ry="10"/><line x1="-10" y1="0" x2="10" y2="0"/>'
                f'<path d="M-8.5 -5 H8.5 M-8.5 5 H8.5"/></g>')
    if kind == "tea":
        return (f'<g fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round"><path d="M-10 -2 H7 V3 A8 8 0 0 1 -1 11 H-2 A8 8 0 0 1 -10 3 Z"/>'
                f'<path d="M7 0 H9 A3 3 0 0 1 9 6 H6"/><path d="M-5 -6 Q-7 -9 -5 -12 M0 -6 Q-2 -9 0 -12"><animate attributeName="opacity" values="0.2;1;0.2" dur="2s" repeatCount="indefinite"/></path></g>')
    if kind == "instagram":
        return f'<g fill="none" stroke="{c}" stroke-width="1.8"><rect x="-10" y="-10" width="20" height="20" rx="6"/><circle r="4.5"/></g><circle cx="5.5" cy="-5.5" r="1.4" fill="{c}"/>'
    if kind == "mail":
        return f'<g fill="none" stroke="{c}" stroke-width="1.8" stroke-linejoin="round"><rect x="-11" y="-8" width="22" height="16" rx="3"/><path d="M-10 -6 L0 2 L10 -6"/></g>'


def buttons():
    items = [("linkedin", "LinkedIn", CYAN), ("web", "Portfolio", VIOLET), ("tea", "BrewYourSip", GREEN),
             ("instagram", "Instagram", PINK), ("mail", "Email", "#f0883e")]
    for i, (kind, label, c) in enumerate(items):
        W = int(62 + text_w(label, 16) + 26)
        H = 48
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{label}">
<defs>
<linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c}" stop-opacity="0.9"/><stop offset="1" stop-color="{c}" stop-opacity="0.2"/></linearGradient>
<linearGradient id="sh" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#ffffff" stop-opacity="0"/><stop offset="0.5" stop-color="#ffffff" stop-opacity="0.12"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient>
<clipPath id="c"><rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="13"/></clipPath>
</defs>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="13" fill="#161b22" stroke="url(#b)" stroke-width="1.5"/>
<g clip-path="url(#c)"><rect y="0" width="60" height="{H}" fill="url(#sh)" transform="skewX(-20)"><animate attributeName="x" values="-80;{W + 80};{W + 80}" keyTimes="0;0.35;1" dur="5s" begin="{i * 0.4}s" repeatCount="indefinite"/></rect></g>
<g transform="translate(30 24)">{icon(kind, c)}</g>
<text x="52" y="30" font-family="{SANS}" font-size="16" font-weight="600" fill="#e6edf3">{label}</text>
</svg>"""
        write(f"btn-{kind}.svg", svg)


# ======================= FEATURED CARDS =======================
def wrap(text, width_px, size):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_w(t, size) > width_px and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    lines.append(cur)
    return lines


def cube_icon(cx, cy, s, dur, color):
    vs = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    edges = [(i, j) for i in range(8) for j in range(i + 1, 8) if sum(a != b for a, b in zip(vs[i], vs[j])) == 1]
    frames = 18
    out = []
    for (i, j) in edges:
        ds, ops = [], []
        for k in range(frames + 1):
            a = (math.pi / 2) * k / frames
            P = [project(rot_x(rot_y(v, a), math.radians(-28)), cx, cy, s, 6) for v in (vs[i], vs[j])]
            ds.append(f"M{f(P[0][0])} {f(P[0][1])}L{f(P[1][0])} {f(P[1][1])}")
            ops.append(f"{0.25 + 0.75 * ((P[0][2] + P[1][2]) / 2 + 1.7) / 3.4:.2f}")
        out.append(f'<path stroke="{color}" stroke-width="2" stroke-linecap="round" d="{ds[0]}"><animate attributeName="d" dur="{dur}s" repeatCount="indefinite" values="{";".join(ds)}"/>'
                   f'<animate attributeName="stroke-opacity" dur="{dur}s" repeatCount="indefinite" values="{";".join(ops)}"/></path>')
    return "".join(out)


def cup_icon(cx, cy, c):
    steam = "".join(
        f'<path d="M{cx - 14 + i * 14} {cy - 16} q-7 -10 0 -20 q7 -10 0 -20" fill="none" stroke="{c}" stroke-width="2.4" stroke-linecap="round" opacity="0">'
        f'<animate attributeName="opacity" values="0;0.9;0" dur="2.6s" begin="{i * 0.6}s" repeatCount="indefinite"/>'
        f'<animateTransform attributeName="transform" type="translate" values="0 6;0 -8" dur="2.6s" begin="{i * 0.6}s" repeatCount="indefinite"/></path>'
        for i in range(3))
    return (f'{steam}<path d="M{cx - 30} {cy - 10} H{cx + 24} V{cy + 2} A26 26 0 0 1 {cx - 2} {cy + 28} H{cx - 4} A26 26 0 0 1 {cx - 30} {cy + 2} Z" fill="{c}" fill-opacity="0.15" stroke="{c}" stroke-width="2.4"/>'
            f'<path d="M{cx + 24} {cy - 4} H{cx + 30} A8 8 0 0 1 {cx + 30} {cy + 12} H{cx + 21}" fill="none" stroke="{c}" stroke-width="2.4"/>'
            f'<ellipse cx="{cx - 3}" cy="{cy + 34}" rx="36" ry="5" fill="none" stroke="{c}" stroke-opacity="0.5" stroke-width="2"/>')


def featured():
    cards = [
        ("brewyoursip", "BrewYourSip", "D2C TEA BRAND", GREEN,
         "D2C tea brand I founded and scaled from zero. I built the storefront, brand identity, Amazon Brand Store and the full AI-integrated marketing engine behind it.",
         "brewyoursip.com", lambda: cup_icon(70, 88, GREEN)),
        ("portfolio", "architshahdigital.com", "PORTFOLIO", VIOLET,
         "My portfolio, with case studies across performance marketing, SEO and AI content workflows.",
         "architshahdigital.com", lambda: f'<g fill="none">{cube_icon(70, 90, 26, 5, VIOLET)}</g>'),
    ]
    W, H = 600, 290
    for key, title, kicker, c, desc, url, ico in cards:
        lines = wrap(desc, W - 70, 17)
        body = "".join(f'<text x="34" y="{186 + i * 25}" font-size="17" fill="#c9d1d9">{ln}</text>' for i, ln in enumerate(lines))
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{title}: {desc}">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#161b22"/><stop offset="1" stop-color="#0d1117"/></linearGradient>
<radialGradient id="glow2" cx="0.12" cy="0.2" r="0.6"><stop offset="0" stop-color="{c}" stop-opacity="0.22"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>
<linearGradient id="bd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c}"/><stop offset="0.6" stop-color="#30363d"/><stop offset="1" stop-color="#30363d"/></linearGradient>
<clipPath id="cl"><rect width="{W}" height="{H}" rx="18"/></clipPath>
</defs>
<g clip-path="url(#cl)" font-family="{SANS}">
<rect width="{W}" height="{H}" fill="url(#bg)"/>
<rect width="{W}" height="{H}" fill="url(#glow2)"><animate attributeName="opacity" values="0.6;1;0.6" dur="5s" repeatCount="indefinite"/></rect>
{ico()}
<text x="140" y="74" font-family="{MONO}" font-size="13" letter-spacing="3" fill="{c}">{kicker}</text>
<text x="140" y="108" font-size="30" font-weight="800" fill="#ffffff">{title}</text>
<line x1="34" y1="148" x2="{W - 34}" y2="148" stroke="#30363d"/>
{body}
<text x="34" y="{H - 24}" font-family="{MONO}" font-size="14" fill="{c}">{url} ↗</text>
<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="18" fill="none" stroke="url(#bd)" stroke-width="1.5"/>
</g>
</svg>"""
        write(f"card-{key}.svg", svg)


hero(); terminal(); tools(); divider(); footer(); buttons(); featured()
