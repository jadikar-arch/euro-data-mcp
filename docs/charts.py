"""The README charts, made with europa-mcp itself: the server is started over stdio like any MCP app does, every
number comes from one of its tool answers, and the source lines of those answers are printed under each chart.

    uv run --with plotly --with "kaleido>=1" python docs/charts.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import plotly.graph_objects as go
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

OUT = Path(__file__).parent / "img"
SURFACE, TEXT, MUTED, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#8c8c8c"  # categorical slots 1-3, EU as a gray reference
COUNTRY = {"Norway": BLUE, "Switzerland": ORANGE, "Slovenia": AQUA}
FONT = dict(family="Inter, Helvetica, Arial, sans-serif", color=TEXT, size=14)


def table(answer: str) -> tuple[list[list[str]], str]:
    """A tool answer → (data rows, source line). Answers are a header line ('…|value'), rows, then '#' notes."""
    lines = answer.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.endswith("|value"))
    rows = []
    for ln in lines[start + 1 :]:
        if ln.startswith(("#", "source:")) or "|" not in ln:
            break
        rows.append(ln.split("|"))
    source = next(ln for ln in lines if ln.startswith("source:"))
    return rows, source


async def ask(client: Client, tool: str, **args) -> tuple[list[list[str]], str]:
    result = await client.call_tool(tool, args)
    answer = "".join(getattr(b, "text", "") for b in result.content)
    if answer.startswith("Error"):
        raise SystemExit(f"{tool}: {answer}")
    return table(answer)


def credit(source: str, table: str) -> str:
    """'Data from <table> via europa-mcp · licence: …', the licence as the tool answer gave it."""
    licence = source.split(" · licence: ", 1)[1]
    licence = licence.split(", Source: ")[0].split(". Must provide")[0]  # the attribution is the table name itself
    return f"Data from {table}, fetched with europa-mcp · licence: {licence}"


def layout(fig: go.Figure, title: str, subtitle: str, source: str, height: int = 520, bottom: int = 90) -> None:
    fig.update_layout(
        title=dict(
            text=f"<b>{title}</b><br><span style='font-size:14px;color:{MUTED}'>{subtitle}</span>", x=0.02, y=0.95
        ),
        font=FONT,
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        width=1000,
        height=height,
        margin=dict(l=70, r=150, t=100, b=bottom),
        showlegend=False,
    )
    fig.add_annotation(
        text=source, xref="paper", yref="paper", x=0, y=-0.13, yanchor="top", showarrow=False, xanchor="left",
        font=dict(size=11, color=MUTED), align="left",
    )  # fmt: skip
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickfont=dict(color=MUTED))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont=dict(color=MUTED))


async def unemployment(client: Client) -> None:
    rows, source = await ask(
        client,
        "stats_data",
        country="eu",
        dataset_id="une_rt_m",
        filters={"geo": ["NO", "CH", "SI", "EU27_2020"], "s_adj": ["SA"], "age": ["TOTAL"], "sex": ["T"],
                 "unit": ["PC_ACT"]},
        last_n=36,
        limit=200,
    )  # fmt: skip
    series: dict[str, list[tuple[str, float]]] = {}
    for geo, month, value in rows:
        name = "EU" if geo.startswith("European Union") else geo
        series.setdefault(name, []).append((month, float(value)))
    fig = go.Figure()
    for name in ["EU", *COUNTRY]:
        points = sorted(series[name])
        color = COUNTRY.get(name, GRAY)
        fig.add_scatter(
            x=[m for m, _ in points], y=[v for _, v in points], mode="lines", name=name,
            line=dict(color=color, width=2.5, dash="dot" if name == "EU" else "solid"),
        )  # fmt: skip
        last_month, last = points[-1]
        fig.add_annotation(
            x=last_month, y=last, text=f"<b>{name}</b> {last:g}%", showarrow=False, xanchor="left", xshift=8,
            font=dict(color=TEXT, size=13),
        )  # fmt: skip
    layout(
        fig,
        "Unemployment rate, last 36 months",
        "% of the labour force, seasonally adjusted · stats_data('eu', 'une_rt_m')",
        credit(source, "Eurostat, table une_rt_m"),
    )
    months = sorted(m for pts in series.values() for m, _ in pts)
    fig.update_xaxes(range=[months[0], months[-1]])
    fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    fig.write_image(OUT / "unemployment.png", scale=2)


async def cities(client: Client) -> None:
    calls = [
        ("Norway", "stats_data", {"country": "no", "dataset_id": "07459", "filters": {"Region": ["0301", "4601", "5001"]}}),
        ("Slovenia", "stats_data", {"country": "si", "dataset_id": "05C4003S", "filters": {"MUNICIPALITIES": ["061", "070"], "AGE": ["999"]}}),
        (
            "Switzerland",
            "stats_data",
            {
                "country": "ch",
                "dataset_id": "0102010000_101",
                "filters": {
                    "Kanton (-) / Bezirk (>>) / Gemeinde (......)": ["0261", "6621", "2701", "5586", "0351"],
                    "Bevölkerungstyp": ["1"],
                },
            },
        ),
    ]  # fmt: skip
    bars, sources = [], []
    for country, tool, args in calls:
        rows, source = await ask(client, tool, **args)
        for place, value in rows:
            city = place.lstrip(".").split(" - ")[0]
            city = city.split(" ", 1)[1] if city[:4].isdigit() else city  # BFS labels: '......0261 Zürich'
            bars.append((int(value), city, country))
        sources.append(source)
    bars.sort()
    fig = go.Figure(
        go.Bar(
            x=[v for v, _, _ in bars], y=[c for _, c, _ in bars], orientation="h",
            marker=dict(color=[COUNTRY[k] for _, _, k in bars], cornerradius=4), width=0.62,
            text=[f"{v:,}" for v, _, _ in bars], textposition="outside", textfont=dict(color=TEXT, size=13),
            cliponaxis=False,
        )
    )  # fmt: skip
    for i, (country, color) in enumerate(COUNTRY.items()):
        fig.add_annotation(
            text=f"<span style='color:{color}'>■</span> {country}", xref="paper", yref="paper", x=0.78,
            y=0.25 - i * 0.08, showarrow=False, xanchor="left", font=dict(size=13, color=TEXT),
        )  # fmt: skip
    layout(
        fig,
        "Largest cities by population, from each national office",
        "Norway 1 Jan 2026 (stats_data, no) · Slovenia 2nd half 2026 (stats_data, si) · Switzerland end 2025 (stats_data, ch)",
        credit(sources[0], "Statistics Norway (SSB), table 07459")
        + "<br>"
        + credit(sources[1], "Statistical Office of Slovenia (SURS), table 05C4003S")
        + "<br>"
        + credit(sources[2], "Swiss Federal Statistical Office (BFS), STAT-TAB 0102010000_101"),
        height=600,
        bottom=140,
    )
    fig.update_xaxes(showgrid=True, gridcolor=GRID, showticklabels=False)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=TEXT, size=13))
    fig.write_image(OUT / "cities.png", scale=2)


async def hotel_nights(client: Client) -> None:
    rows, source = await ask(
        client,
        "stats_data",
        country="ch",
        dataset_id="1003020000_102",
        filters={"Monat": ["YYYY"], "Indikator": ["2"]},
        last_n=12,
    )
    points = sorted((int(year), int(value)) for year, value in rows)
    fig = go.Figure(
        go.Bar(
            x=[y for y, _ in points], y=[v / 1e6 for _, v in points], marker=dict(color=ORANGE, cornerradius=4),
            width=0.62, text=[f"{v / 1e6:.1f}" for _, v in points], textposition="outside",
            textfont=dict(color=TEXT, size=12), cliponaxis=False,
        )
    )  # fmt: skip
    low = min(points, key=lambda p: p[1])
    fig.add_annotation(
        x=low[0], y=low[1] / 1e6, text="pandemic", showarrow=False, yshift=38, font=dict(color=MUTED, size=12)
    )
    layout(
        fig,
        "Hotel overnight stays in Switzerland, millions per year",
        "All cantons and countries of residence · stats_data('ch', '1003020000_102')",
        credit(source, "Swiss Federal Statistical Office (BFS), STAT-TAB 1003020000_102"),
    )
    fig.update_xaxes(dtick=1)
    fig.update_yaxes(rangemode="tozero")
    fig.write_image(OUT / "swiss-hotel-nights.png", scale=2)


async def main() -> None:
    OUT.mkdir(exist_ok=True)
    server = StdioTransport(command=sys.executable, args=["-c", "from europa_mcp.server import main; main()"])
    async with Client(server, timeout=600) as client:
        await unemployment(client)
        await cities(client)
        await hotel_nights(client)
    print("charts written to", OUT)


if __name__ == "__main__":
    asyncio.run(main())
