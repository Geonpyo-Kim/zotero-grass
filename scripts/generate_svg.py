#!/usr/bin/env python3
"""
Generate an adaptive Light/Dark GitHub-style SVG heatmap card from reading-data.json.
Suitable for embedding directly in a GitHub Profile README, blog, or Notion page.
"""

from __future__ import annotations

import argparse
import html
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any


PALETTES: dict[str, dict[str, list[str]]] = {
    "green": {
        "light": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
        "dark": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
    },
    "blue": {
        "light": ["#ebedf0", "#b6e3ff", "#54aeff", "#0969da", "#0a3069"],
        "dark": ["#161b22", "#0c2d6b", "#1158c7", "#388bfd", "#79c0ff"],
    },
    "purple": {
        "light": ["#ebedf0", "#d8b9ff", "#a475f9", "#8250df", "#512a97"],
        "dark": ["#161b22", "#2e1065", "#5b21b6", "#8b5cf6", "#c4b5fd"],
    },
    "amber": {
        "light": ["#ebedf0", "#fde68a", "#fbbf24", "#d97706", "#92400e"],
        "dark": ["#161b22", "#451a03", "#92400e", "#d97706", "#fbbf24"],
    },
}

MONTH_NAMES = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def render_heatmap_svg(data: dict[str, Any], theme: str = "auto") -> str:
    """Render a 52-week contribution graph SVG card with light/dark support."""
    profile = data.get("profile") or {}
    site = data.get("site") or {}
    summary = data.get("summary") or {}
    daily = data.get("dailyActivity") or {}

    palette_name = (site.get("accentPalette") or "green").lower()
    palette = PALETTES.get(palette_name, PALETTES["green"])

    # Determine end date from updatedAt or latest day
    updated_at = str(data.get("updatedAt") or "")
    try:
        end_date = date.fromisoformat(updated_at[:10])
    except ValueError:
        end_date = date.today()

    # Align grid to full weeks ending on Saturday (or current week)
    # GitHub graph shows 53 columns starting from Sunday ~52 weeks ago
    days_since_sunday = (end_date.weekday() + 1) % 7
    current_week_sunday = end_date - timedelta(days=days_since_sunday)
    start_sunday = current_week_sunday - timedelta(weeks=52)

    cell = 11
    gap = 3
    step = cell + gap
    left_pad = 36
    top_pad = 64
    num_weeks = 53
    grid_w = num_weeks * step - gap
    grid_h = 7 * step - gap
    width = left_pad + grid_w + 20
    height = top_pad + grid_h + 40

    # Month labels
    month_labels: list[tuple[int, str]] = []
    last_month = -1
    for w in range(num_weeks):
        col_sunday = start_sunday + timedelta(weeks=w)
        # Label month on the first week containing the 1st..7th
        if col_sunday.month != last_month and (w == 0 or col_sunday.day <= 7):
            month_labels.append((left_pad + w * step, MONTH_NAMES[col_sunday.month - 1]))
            last_month = col_sunday.month

    rects: list[str] = []
    for w in range(num_weeks):
        for d_idx in range(7):
            cur = start_sunday + timedelta(days=w * 7 + d_idx)
            if cur > end_date:
                continue
            iso = cur.isoformat()
            info = daily.get(iso)
            level = int(info.get("level", 0)) if info else 0
            level = max(0, min(4, level))
            notes = int(info.get("notes", 0)) if info else 0
            hls = int(info.get("highlights", 0)) if info else 0
            x = left_pad + w * step
            y = top_pad + d_idx * step
            tip = f"{iso}: {notes} notes, {hls} highlights"
            rects.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2.5" '
                f'class="cell l{level}"><title>{html.escape(tip)}</title></rect>'
            )

    name = html.escape(str(profile.get("name") or "Zotero Grass"))
    active_days = int(summary.get("activeDaysThisYear", summary.get("activeDaysTotal", 0)))
    streak = int(summary.get("currentStreak", 0))
    total_notes = int(summary.get("totalNotes", 0))
    stats_line = f"{active_days} active days · {streak}d streak · {total_notes} notes"

    light_css = "\n".join(
        [
            "  .bg { fill: #ffffff; stroke: #d0d7de; }",
            "  .title { fill: #1f2328; }",
            "  .muted { fill: #656d76; }",
            *[f"  .l{i} {{ fill: {palette['light'][i]}; }}" for i in range(5)],
        ]
    )
    dark_css = "\n".join(
        [
            "  .bg { fill: #0d1117; stroke: #30363d; }",
            "  .title { fill: #e6edf3; }",
            "  .muted { fill: #8b949e; }",
            *[f"  .l{i} {{ fill: {palette['dark'][i]}; }}" for i in range(5)],
        ]
    )

    if theme == "dark":
        style_block = dark_css
    elif theme == "light":
        style_block = light_css
    else:
        style_block = f"{light_css}\n@media (prefers-color-scheme: dark) {{\n{dark_css}\n}}"

    month_svg = "\n".join(
        f'  <text x="{x}" y="{top_pad - 8}" class="muted label">{m}</text>'
        for x, m in month_labels
    )

    weekday_svg = "\n".join(
        [
            f'  <text x="14" y="{top_pad + 1 * step + 9}" class="muted label">Mon</text>',
            f'  <text x="14" y="{top_pad + 3 * step + 9}" class="muted label">Wed</text>',
            f'  <text x="14" y="{top_pad + 5 * step + 9}" class="muted label">Fri</text>',
        ]
    )

    legend_x = width - 135
    legend_y = height - 22
    legend_cells = "\n".join(
        f'  <rect x="{legend_x + 32 + i * 14}" y="{legend_y - 9}" width="10" height="10" rx="2" class="l{i}" />'
        for i in range(5)
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{name} paper reading contribution graph">
<style>
  text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}
  .title {{ font-size: 14px; font-weight: 600; }}
  .stats {{ font-size: 11.5px; font-weight: 500; }}
  .label {{ font-size: 10px; }}
  .cell {{ shape-rendering: geometricPrecision; }}
{style_block}
</style>
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" class="bg" />
  <text x="16" y="28" class="title">{name} · Paper Reading Grass</text>
  <text x="{width - 16}" y="28" text-anchor="end" class="muted stats">{html.escape(stats_line)}</text>
{month_svg}
{weekday_svg}
  {"".join(rects)}
  <text x="16" y="{legend_y}" class="muted label">Powered by Zotero Grass</text>
  <text x="{legend_x}" y="{legend_y}" class="muted label">Less</text>
{legend_cells}
  <text x="{legend_x + 106}" y="{legend_y}" class="muted label">More</text>
</svg>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate SVG heatmap from reading-data.json")
    parser.add_argument("--input", default="site/data/reading-data.json")
    parser.add_argument("--output", default="site/heatmap.svg")
    parser.add_argument("--theme", choices=["auto", "light", "dark"], default="auto")
    args = parser.parse_args()

    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    svg = render_heatmap_svg(data, theme=args.theme)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
