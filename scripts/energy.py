"""Render the graph of V in scaled coordinates (x₁, 4x₂) as a projected mesh."""

from math import cos, pi, sin


def point(r, angle):
    x, y = r * cos(angle), r * sin(angle)
    return f"{300 + 249 * x:.1f},{284 + 82 * y - 184 * r**2:.1f}"


def mesh():
    yield """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 378">
<defs>
<pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse">
<path d="M0 28V0H28" fill="none" stroke="#cfddf4"/></pattern>
<linearGradient id="ink" x2="0" y2="1">
<stop stop-color="#002ed1"/><stop offset=".53" stop-color="#276bfb"/><stop offset="1" stop-color="#0433ae"/>
</linearGradient></defs>
<rect x="0" y="0" width="600" height="372" fill="url(#grid)"/>
<g stroke="#87a6d8" stroke-dasharray="4 5" fill="none">
<ellipse cx="300" cy="284" rx="249" ry="82"/>
<path d="M35 334L560 235M65 225L535 343M300 355V4M51 100V284M549 100V284"/>
</g>
<g fill="#45628c" font-family="serif" font-style="italic" font-size="20">
<text x="554" y="226">x<tspan dy="4" font-size="14">1</tspan></text><text x="540" y="352">4x<tspan dy="4" font-size="14">2</tspan></text><text x="315" y="18">V</text></g>
<g stroke="url(#ink)" stroke-width="1.1" fill="none">"""
    for i in range(1, 29):
        r = i / 28
        yield f'<ellipse cx="300" cy="{284-184*r*r:.1f}" rx="{249*r:.1f}" ry="{82*r:.1f}"/>'
    for i in range(72):
        points = " ".join(point(j / 30, pi * i / 36) for j in range(31))
        yield f'<polyline points="{points}"/>'
    yield """</g><ellipse cx="300" cy="100" rx="249" ry="82" stroke="#123ce1" stroke-width="2" fill="none"/>
<path d="M300 284H441L471 307H520" stroke="#ff6721" stroke-width="1.5" fill="none"/>
<circle cx="300" cy="284" r="6" fill="#ff6721" stroke="white" stroke-width="2"/>
<text x="478" y="300" font-family="monospace" font-size="14" fill="#9f3f11">V(0)=0</text></svg>"""


if __name__ == "__main__":
    print("\n".join(mesh()))
