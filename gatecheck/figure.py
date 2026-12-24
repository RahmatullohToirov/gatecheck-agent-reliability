"""A deterministic vector summary of the detector sensitivity experiment."""


def draw(stats):
    rows = stats["shift"]

    def x(p):
        return 80 + 840 * p

    def y(score):
        return 336 - 2.48 * score * 100

    plot = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 426" role="img" aria-labelledby="name desc">',
        '<title id="name">When the first booking was saved, a fixed detector becomes less reliable</title>',
        '<desc id="desc">Timeout traces only. The model goes from 100% to 25% accuracy while the trace-only ceiling falls to 62.5% at equal probability and then rises.</desc>',
        '<rect width="1000" height="426" fill="#f4f1e8"/>',
        '<g font-family="Arial, sans-serif" fill="#20231e" font-size="16">',
        '<text x="30" y="39" font-weight="bold" font-size="24">Accuracy on timeout traces</text>',
        '<path d="M545 33h32" stroke="#bd3815" stroke-width="4"/><text x="587" y="39">Fixed detector</text>',
        '<path d="M730 33h32" stroke="#20231e" stroke-width="3" stroke-dasharray="6,4"/><text x="772" y="39">Trace-only ceiling</text>',
    ]
    for tick in range(0, 101, 25):
        at = y(tick / 100)
        plot.append(
            f'<path d="M80 {at:g}H920" stroke="#c6c5ba"/><text x="68" y="{at + 6:g}" text-anchor="end">{tick}%</text>'
        )
    for i in range(0, 11, 2):
        plot.append(
            f'<text x="{x(i / 10):g}" y="366" text-anchor="middle">{10 * i}%</text>'
        )
    for key, color, dash in [
        ("accuracy", "#bd3815", "none"),
        ("bound", "#20231e", "7,6"),
    ]:
        coords = [(x(row["p"]), y(row[key])) for row in rows]
        if key == "bound":
            # Both curves coincide through 50%. Offset the dash stroke within the orange line.
            weight = 2.5
        else:
            weight = 5
        points = " ".join(f"{a:g},{b:g}" for a, b in coords)
        plot.append(
            f'<polyline points="{points}" stroke="{color}" stroke-width="{weight}" stroke-dasharray="{dash}" fill="none"/>'
        )
        for a, b in coords:
            plot.append(f'<circle cx="{a:g}" cy="{b:g}" r="{weight}" fill="{color}"/>')
    plot.extend(
        [
            f'<text x="500" y="{y(rows[5]["bound"]) - 26:g}" text-anchor="middle" font-weight="bold">{rows[5]["bound"]:.1%}</text>',
            '<text x="500" y="403" text-anchor="middle">Probability that the original booking was saved before the timeout</text>',
            "</g></svg>",
        ]
    )
    return "\n".join(plot) + "\n"
