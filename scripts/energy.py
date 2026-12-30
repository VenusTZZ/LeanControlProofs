"""Projected saddle z = x² − y² with an illustrative path to the origin."""


def point(x, y, z=None):
    if z is None:
        z = x*x - y*y
    return f"{343 + 225*x - 72*y:.1f},{189 + 6*x + 42*y - 120*z:.1f}"


def mesh():
    yield """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 370">
<defs>
  <linearGradient id="ice" gradientUnits="userSpaceOnUse" x2="0" y1="54" y2="325">
    <stop stop-color="#9bc2ff"/><stop offset=".5" stop-color="#eef7ff"/><stop offset="1" stop-color="#b3d4ff"/>
  </linearGradient>
  <marker id="tip" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
    <path d="M0 0L7 3 0 6 2 3" fill="#334569"/>
  </marker>
</defs>
<g fill="none" stroke="#97baf6" stroke-width=".65" opacity=".7">"""
    for i in range(-6, 7):
        t = i / 5
        yield f'<path d="M{point(t,-.9,-.78)}L{point(t,.9,-.78)}"/>'
        yield f'<path d="M{point(-1.2,t*.75,-.78)}L{point(1.2,t*.75,-.78)}"/>'
    yield '</g><g stroke="#2560ff" fill="none">'
    # Paint translucent cross sections from back to front so folds stay legible.
    xs = [i / 22 for i in range(-22, 23)]
    ys = [i / 19 for i in range(-19, 17)]
    yield '<polyline points="' + ' '.join(point(x, ys[0]) for x in xs) + '"/>'
    for y0, y1 in zip(ys, ys[1:]):
        strip = [point(x, y0) for x in xs] + [point(x, y1) for x in reversed(xs)]
        yield f'<polygon points="{" ".join(strip)}" fill="url(#ice)" stroke="none" fill-opacity=".86"/>'
        yield '<polyline stroke-opacity=".68" stroke-width=".9" points="' + ' '.join(point(x, y1) for x in xs) + '"/>'
        lines = "".join(f"M{point(x, y0)}L{point(x, y1)}" for x in xs)
        yield f'<path stroke-opacity=".66" stroke-width=".9" d="{lines}"/>'
    yield '</g><g stroke="#334569" stroke-width="1.4" marker-end="url(#tip)">'
    for end in [(1.37,0,-.78), (0,1.38,-.78), (0,0,1.38)]:
        yield f'<path d="M{point(0,0,-.78)}L{point(*end)}"/>'
    yield """</g><g font-family="Georgia,serif" font-size="21" font-style="italic" fill="#14264a">
<text x="651" y="311">x</text><text x="227" y="361">y</text><text x="338" y="16">z</text>
<text x="532" y="36">z = x² − y²</text><text x="185" y="77">x₀</text></g>
<g fill="#093dff" stroke="#093dff">
<path fill="none" stroke-width="2.6" d="M167 100Q191 189 343 189"/>
<path d="M343 189l-14 -6 3 6 -3 6Z"/>"""
    for t in (0, .22, .44, .67, 1):
        yield f'<circle cx="{167+48*t+128*t*t}" cy="{100+178*t-89*t*t}" r="{7 if not t else 4.5}" stroke="#fff"/>'
    yield '</g></svg>'
