"""Draws unit_price_copied.svg from the warehouse: python docs/draw_chart.py"""

import os
from pathlib import Path

import psycopg

WIDTH, HEIGHT, LEFT, TOP, BOTTOM = 1000, 430, 60, 96, 50
SQL = """
    select unit_price_copied_pct::float, unit_price_verdict from marts.mart_chain_scorecard
    where unit_price_verdict not in ('no usable rows', 'missing or unreadable') order by 1 desc
"""


def text(x: float, y: float, size: int, value: str, color: str = "#666", more: str = "") -> str:
    return f'<text x="{x:.0f}" y="{y:.0f}" font-size="{size}" fill="{color}" {more}>{value}</text>'


with psycopg.connect(os.environ["WAREHOUSE_DSN"]) as conn:
    chains = conn.execute(SQL).fetchall()
copies = sum(verdict == "copy of the shelf price" for _, verdict in chains)
plot = HEIGHT - TOP - BOTTOM
step = (WIDTH - LEFT - 20) / len(chains)
title = f"In {copies} chains the unit price always repeats the shelf price"
parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
    'font-family="system-ui,Segoe UI,Arial,sans-serif">',
    f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#fff"/>',
    text(20, 30, 19, title, "#191919", 'font-weight="600"'),
    text(20, 54, 14, "Share of rows where both prices are equal although the package is not 1 kg"
         " or 1 l (or 100 g, if that is the unit)"),
]  # fmt: skip
for tick in (0, 25, 50, 75, 100):
    y = TOP + plot * (1 - tick / 100)
    parts.append(f'<path d="M{LEFT} {y:.1f}H{WIDTH - 20}" stroke="#e5e5e5"/>')
    parts.append(text(LEFT - 8, y + 4, 12, f"{tick}%", more='text-anchor="end"'))
for i, (share, verdict) in enumerate(chains):
    height = max(plot * share / 100, 1)
    x, y, width, r = LEFT + i * step + 2, TOP + plot - height, step - 4, min(4, height)
    color = "#257de0" if verdict == "copy of the shelf price" else "#9dc8f7"
    parts.append(
        f'<path fill="{color}" d="M{x:.1f} {TOP + plot}V{y + r:.1f}q0-{r:.1f} {r:.1f}-{r:.1f}'
        f'h{width - 2 * r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}V{TOP + plot}Z"/>'
    )
parts.append(
    text(LEFT, HEIGHT - 18, 12, f"{len(chains)} chains with readable unit prices, one bar each")
)
parts.append("</svg>\n")
Path(__file__).with_name("unit_price_copied.svg").write_text("\n".join(parts))
