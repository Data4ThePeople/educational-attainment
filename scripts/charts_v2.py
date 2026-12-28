"""The five pictures and the cover in educational-attainment, redrawn in the new site design (December 28, 2026).

Follows ~/.claude/d4tp-process/CHARTS.md, "Rebuilding an older chart": only the look changes. The numbers come from
the data saved inside dist/index.html and from data/clean/pay_change.csv, with the share, test and dot-placing code
of scripts/post_charts.py, and the published figures are checked before anything is drawn. Picture 05 is a redrawn
still of the map's New York box, not a screenshot: the interactive map keeps its own look.

Color: blue is price (or pay within education groups), orange is mix, gray is a total or a change that does not pass.

    .venv/bin/python scripts/charts_v2.py [01 02 03 04 05 cover]     (from the repo root)

Each chart writes a PNG, a CSV and a .meta.json to posts/educational-attainment/images/v2/.
"""
import csv
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import to_rgb  # noqa: E402
from matplotlib.patches import FancyBboxPatch, PathPatch  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, os.path.expanduser("~/.claude/d4tp-process"))
import d4tp_chart_style as d4  # noqa: E402
from mapping import GROUP_NAMES, GROUPS, ROOT  # noqa: E402
from post_charts import LEVELS, Z90, share, swarm, ztest  # noqa: E402

SLUG = "educational-attainment"
OUT = ROOT / "posts" / SLUG / "images" / "v2"
METHOD = "https://github.com/Data4ThePeople/educational-attainment/blob/main/DATASETS.md"
ACS = "U.S. Census Bureau, American Community Survey 1-year estimates"
PRICE, MIX, TOTAL = d4.SERIES[0], d4.SERIES[1], d4.CONTEXT
PRICE_T, MIX_T = d4.SERIES_TEXT[0], d4.SERIES_TEXT[1]
BOLD = {"fontweight": "semibold"}
HALO = dict(facecolor=d4.BG, edgecolor="none", pad=1.5)
NEW_YORK = "310XX00US35620"
plt.rcdefaults()          # post_charts sets the old look when it is imported
d4.use()


def must(name, got, want):
    if got != want:
        raise SystemExit(f"{name}: read {got}, published {want}")


def signed(v, places, unit=""):
    return f"{v:+.{places}f}{unit}".replace("-", "−")


def load():
    html = (ROOT / "dist" / "index.html").read_text()
    data, geo = (json.loads(re.search(rf"const {k} = (\{{.*?\}});\n", html).group(1)) for k in ("DATA", "GEO"))
    must("years", (data["first"], data["last"]), (2015, 2025))
    return data, geo


def split():
    """Pay index parts for the 391 comparable metro and micro areas."""
    d = pd.read_csv(ROOT / "data" / "clean" / "pay_change.csv")
    d = d[d.level == "cbsa"]
    must("areas", len(d), 391)
    return d


def out(fig, stem, rows, **meta):
    d4.save(fig, OUT / f"{stem}.png")
    plt.close(fig)
    with (OUT / f"{stem}.csv").open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["date", "value", "series"])
        w.writerows(rows)
    d4.write_meta(OUT / stem, method_link=METHOD, data_through="2025", cadence="yearly", **meta)


def education():
    data, geo = load()
    ids = {x["id"] for x in geo["cbsa"]}
    areas = [a for a in data["areas"] if a["id"] in ids and a.get("c") and a["v"].get("2015") and a["v"].get("2025")]
    must("areas", len(areas), 391)
    W, H, L, wide, row = 1600, 1390, 360, 920, 290
    fig = plt.figure(figsize=(W / d4.DPI, H / d4.DPI), dpi=d4.DPI)
    ax = fig.add_axes([L / W, 125 / H, wide / W, 4 * row / H])
    names = {"grad": "Graduate or\nprofessional\ndegree", "baplus": "Bachelor's\ndegree or more",
             "scplus": "Some college\nor more", "hsplus": "High school\nor more"}
    rows = []
    for j, (key, label, groups) in enumerate(LEVELS):
        pairs = [(share(a["v"]["2015"], groups), share(a["v"]["2025"], groups)) for a in areas]
        d = np.array([n[0] - t[0] for t, n in pairs])
        sig = np.array([ztest(t, n) > Z90 for t, n in pairs])
        pct = f"{100 * sig.mean():.0f}%"
        must(label, pct, {"hsplus": "26%", "scplus": "54%", "baplus": "78%", "grad": "64%"}[key])
        y0 = 3 - j
        ys = y0 + swarm(d * wide / 24, 4.0) / row          # placed in pixels, so dots barely touch
        must("dots inside their row", bool(abs(ys - y0).max() < 0.5), True)
        for s, c, z in ((~sig, "#a9b1b9", 2), (sig, PRICE, 3)):
            ax.scatter(d[s], ys[s], s=(9.0 * 72 / d4.DPI) ** 2, color=c, linewidths=0, zorder=z)
        t = ax.get_yaxis_transform()
        ax.text(1.025, y0 + 0.09, pct, va="center", fontsize=24, color=PRICE_T, fontweight="bold", transform=t)
        ax.text(1.025, y0 - 0.13, "passed the test", va="center", fontsize=d4.NOTE_PT, color=d4.TEXT_MUTED, transform=t)
        ax.text(-0.03, y0, names[key], va="center", ha="right", fontsize=d4.TICK_PT, transform=t, linespacing=1.15)
        rows += [("2015 to 2025", round(v, 3), f"{a['n']}: {label}, change in points ({'rise passes' if s else 'does not pass'})")
                 for a, v, s in zip(areas, d, sig)]
    ax.axvline(0, color=d4.TEXT_MUTED, lw=1.2, zorder=1)
    ax.set_xlim(-6, 18)
    ax.set_ylim(-0.5, 3.5)
    ax.set_yticks([])
    ax.grid(axis="x", visible=True)
    ax.grid(axis="y", visible=False)
    ax.set_xticks([-5, 0, 5, 10, 15])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: signed(v, 0) if v else "0"))
    ax.set_xlabel("Change in percentage points")
    fig.text(30 / W, 1 - 50 / H, "Rise passes the Census Bureau's test", fontsize=d4.TICK_PT, color=PRICE_T, va="center", **BOLD)
    fig.text(840 / W, 1 - 50 / H, "Change does not pass the test", fontsize=d4.TICK_PT, color=d4.TEXT_MUTED, va="center", **BOLD)
    out(fig, "01-edu-rise-metros", rows, title="Change in education in metro and micro areas, 2015 to 2025",
        source=f"{ACS}, table B15003",
        caption="Change in the share of adults 25 and over. Each dot is one of 391 metro and micro areas with comparable "
                "2015 and 2025 boundaries. Blue dots had a rise large enough to pass the Census Bureau's test at 90% confidence.",
        alt="Dot chart of 391 metro and micro areas showing the change from 2015 to 2025 in the share of adults 25 and over "
            "at four levels of education. Most dots sit to the right of zero at every level. Blue dots passed the Census "
            "Bureau's test and gray dots did not. The share of areas that passed was 26% for high school or more, 54% for "
            "some college or more, 78% for a bachelor's degree or more and 64% for a graduate or professional degree.")


def coffee():
    then, now = [(5000, 2.00), (6000, 12.00)], [(3000, 2.50), (8000, 12.50)]
    r1, r2 = (sum(u * p for u, p in x) for x in (then, now))
    volume = (sum(u for u, _ in now) - sum(u for u, _ in then)) * r1 / sum(u for u, _ in then)
    price = sum(u * (p2 - p) for (u, p), (_, p2) in zip(then, now))
    mix = r2 - r1 - volume - price
    must("coffee shop", (r1, r2, volume, price, mix), (82000, 107500, 0, 5500, 20000))
    fig, ax = d4.figure()
    steps = [("Last year", 0, r1, TOTAL), ("Volume", r1, volume, PRICE), ("Price", r1 + volume, price, PRICE),
             ("Mix", r1 + volume + price, mix, MIX), ("This year", 0, r2, TOTAL)]
    for x, (name, base, v, c) in enumerate(steps):
        ax.bar(x, v, bottom=base, width=0.62, color=c, linewidth=0, zorder=2)
        ax.text(x, base + v + 1500, f"\\${v:,.0f}" if base == 0 else f"+\\${v:,.0f}", ha="center", va="bottom",
                fontsize=d4.LABEL_PT, bbox=HALO, **BOLD)
        if x < 4:
            ax.plot([x + (0.31 if v else -0.31), x + 0.69], [base + v] * 2, color=d4.TEXT_MUTED, lw=1.2, zorder=1.5)
    ax.set_xticks(range(5), [s[0] for s in steps])
    ax.tick_params(axis="x", labelcolor=d4.TEXT, labelsize=d4.LABEL_PT)
    ax.set_ylim(0, 120000)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"\\${v / 1000:.0f}k" if v else "\\$0"))
    out(fig, "02-coffee-bridge", [("example", v, n) for n, _, v, _ in steps],
        title="Coffee shop revenue, last year to this year", source="Made-up numbers for this example",
        caption="Made-up numbers for the coffee shop example. Volume: 11,000 drinks sold in both years. Price: the $0.50 "
                "increase applied to last year's sales. Mix: the rest, from selling more of the higher-priced drink.",
        alt="Bridge chart of a coffee shop's revenue. Last year's revenue of $82,000 rises by $0 from volume, $5,500 from "
            "price and $20,000 from mix to reach this year's revenue of $107,500.")


def nation():
    """[(name, 2015 dollars, 2025 dollars, yearly change, passes)] by education, then the pay index parts."""
    data, _ = load()
    f = data["cpi"]["2025"] / data["cpi"]["2015"]
    e1, e2 = [x * f for x in data["usPay"]["2015"]], data["usPay"]["2025"]
    w1, w2 = data["us"]["2015"], data["us"]["2025"]

    def yearly(a, b):
        return 100 * ((b / a) ** (1 / 10) - 1)

    def index(e, w):
        return sum(w[2 + 2 * i] / w[0] * e[2 + 2 * i] for i in range(len(GROUPS)))
    groups = []
    for i, g in enumerate(GROUPS, 1):
        a, b, ma, mb = e1[2 * i], e2[2 * i], e1[2 * i + 1], e2[2 * i + 1]
        groups.append((GROUP_NAMES[g], a, b, yearly(a, b), abs(b - a) / np.hypot(ma / Z90, mb / Z90) > Z90))
    h1, h2, o2 = index(e1, w1), index(e2, w1), index(e2, w2)
    must("medians", [(round(a), round(b), f"{v:.2f}", bool(s)) for _, a, b, v, s in groups],
         [(29056, 34670, "1.78", True), (39528, 41466, "0.48", True), (46851, 50003, "0.65", True),
          (69410, 71709, "0.33", True), (91701, 91554, "-0.02", False)])
    within, total = yearly(h1, h2), yearly(h1, o2)
    must("pay index", [f"{x:.2f}" for x in (h1 / 1000, o2 / 1000, within, total - within, total)],
         ["52.03", "57.47", "0.49", "0.51", "1.00"])
    must("pay index dollars", [round(x) for x in (h1, o2, h2 - h1, o2 - h2)], [52033, 57469, 2589, 2847])
    return groups, h1, h2, o2, within, total


def pay():
    groups, h1, _, o2, within, total = nation()
    W, H, L, wide = 1600, 1160, 355, 800
    fig = plt.figure(figsize=(W / d4.DPI, H / d4.DPI), dpi=d4.DPI)
    ax = fig.add_axes([L / W, 90 / H, wide / W, 1035 / H])
    ys = [5.6, 4.6, 3.6, 2.6, 1.6, 0.35]
    short = ["Less than\nhigh school", "High school\nor equivalent", "Some college\nor associate's", "Bachelor's",
             "Graduate or\nprofessional", "Pay index"]
    t = ax.get_yaxis_transform()

    def value(y, x, s):
        ax.annotate(s, (max(x, 0), y), xytext=(6, 0), textcoords="offset points", va="center", fontsize=d4.TICK_PT,
                    bbox=HALO, zorder=3, **BOLD)
    for y, (_, _, _, v, ok) in zip(ys, groups):
        ax.barh(y, v, height=0.58, color=PRICE if ok else TOTAL, linewidth=0, zorder=2)
        value(y, v, signed(v, 2, "%") + ("" if ok else " (does not pass the test)"))
    ax.barh(ys[-1], within, height=0.58, color=PRICE, linewidth=0, zorder=2)
    ax.barh(ys[-1], total - within, left=within, height=0.58, color=MIX, linewidth=0, zorder=2)
    ax.plot([within] * 2, [ys[-1] - 0.29, ys[-1] + 0.29], color=d4.BG, lw=1.5, zorder=3)
    value(ys[-1], total, signed(total, 2, "%"))
    ax.annotate(f"Pay within groups {signed(within, 2)}", (0, ys[-1] - 0.52), xytext=(5, 0), textcoords="offset points",
                va="center", fontsize=d4.NOTE_PT, color=PRICE_T, bbox=HALO, zorder=3, **BOLD)
    ax.annotate(f"Education mix {signed(total - within, 2)}", (0, ys[-1] - 0.86), xytext=(5, 0), textcoords="offset points",
                va="center", fontsize=d4.NOTE_PT, color=MIX_T, bbox=HALO, zorder=3, **BOLD)
    ax.plot([-(L - 30) / wide, (W - L - 30) / wide], [1.0] * 2, color=d4.CONTEXT, lw=1, transform=t, clip_on=False)
    for y, name, (a, b) in zip(ys, short, [(g[1], g[2]) for g in groups] + [(h1, o2)]):
        ax.text(-0.03, y, name, ha="right", va="center", fontsize=d4.TICK_PT, transform=t, linespacing=1.15,
                **(BOLD if name == "Pay index" else {}))
        for px, v in ((1375, a), (1570, b)):
            ax.text((px - L) / wide, y, f"\\${v:,.0f}", ha="right", va="center", fontsize=d4.TICK_PT, transform=t)
    for px, yr in ((1375, "2015"), (1570, "2025")):
        ax.text((px - L) / wide, 6.25, yr, ha="right", va="center", fontsize=d4.TICK_PT, color=d4.TEXT_MUTED, transform=t, **BOLD)
    ax.axvline(0, color=d4.TEXT_MUTED, lw=1.2, zorder=2.5)
    ax.set_xlim(-0.2, 2.4)
    ax.set_ylim(-0.75, 6.5)
    ax.set_yticks([])
    ax.grid(axis="x", visible=True)
    ax.set_xticks([0, 0.5, 1, 1.5, 2])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: signed(v, 1, "%") if v else "0%"))
    rows = [(yr, round(x), f"{n}, median pay, 2025 dollars") for n, a, b, _, _ in groups for yr, x in (("2015", a), ("2025", b))]
    rows += [("2015", round(h1), "Pay index, 2025 dollars"), ("2025", round(o2), "Pay index, 2025 dollars")]
    rows += [("2015 to 2025", round(v, 4), f"{n}, percent a year") for n, _, _, v, _ in groups]
    rows += [("2015 to 2025", round(v, 4), n) for v, n in ((total, "Pay index, percent a year"),
             (within, "Pay index, from pay within groups"), (total - within, "Pay index, from the education mix, points a year"))]
    out(fig, "03-pay-mix-nation", rows, title="Yearly change in median pay by education, 2015 to 2025",
        source=f"{ACS}, tables B20004 and B15003; Bureau of Labor Statistics, R-CPI-U-RS",
        caption="Percent change a year after inflation, with compounding. Pay is median earnings of people 25 and over who had "
                "earnings, in 2025 dollars. The pay index weights each group's median pay by that group's share of all adults "
                "25 and over. It is an index, not a median. The education mix part is in percentage points a year.",
        alt="Bar chart of the yearly change in U.S. median pay after inflation, 2015 to 2025, in 2025 dollars. Less than high "
            "school: $29,056 to $34,670, 1.78% a year. High school: $39,528 to $41,466, 0.48%. Some college: $46,851 to "
            "$50,003, 0.65%. Bachelor's: $69,410 to $71,709, 0.33%. Graduate: $91,701 to $91,554, flat. Pay index: $52,033 to "
            "$57,469, 1.00%, of which 0.49 points from pay within groups and 0.51 from the education mix.")


def metros():
    d = split()
    d = d[d.held_sig & d.mix_sig]
    x, y = d.held_cagr.to_numpy(), d.mix_part.to_numpy()
    must("areas", (len(d), int(((x > 0) & (y > 0)).sum()), int(((x < 0) & (y > 0)).sum())), (129, 121, 8))
    W, H = 1600, 1250
    fig = plt.figure(figsize=(W / d4.DPI, H / d4.DPI), dpi=d4.DPI)
    ax = fig.add_axes([120 / W, 135 / H, 1445 / W, 1000 / H])
    ax.axvline(0, color=d4.TEXT_MUTED, lw=1.2, zorder=1)
    ax.plot([0, 0.9], [0, 0.9], color=d4.TEXT_MUTED, lw=1.4, ls=(0, (4, 3)), zorder=1.5)
    ax.text(0.93, 0.885, "Both parts equal", va="center", fontsize=d4.NOTE_PT, color=d4.TEXT_MUTED, bbox=HALO, zorder=1.6)
    ax.scatter(x, y, s=48, color=PRICE, alpha=0.75, edgecolor=d4.BG, linewidth=0.6, zorder=3)
    ax.text(3.36, 0.93, "Both parts rose:\n121 areas", ha="right", va="center", fontsize=d4.NOTE_PT, bbox=HALO, linespacing=1.2)
    ax.text(-1.27, 0.90, "Pay within groups\nfell, education mix\nrose: 8 areas", va="center", fontsize=d4.NOTE_PT, bbox=HALO,
            linespacing=1.2)
    rows = [("2015 to 2025", round(v, 4), f"{r['name']}: {n}") for _, r in d.sort_values("held_cagr").iterrows()
            for v, n in ((r.held_cagr, "from pay within education groups, percent a year"),
                         (r.mix_part, "from the change in education mix, points a year"))]
    for name, short, xy, ha, want in (("New York-Newark", "New York", (-0.31, 0.65), "right", ("-0.20", "0.65")),
                                      ("Indianapolis", "Indianapolis", (0.47, 0.585), "right", ("0.53", "0.52")),
                                      ("Twin Falls", "Twin Falls, ID", (3.36, 0.135), "right", ("3.06", "0.18"))):
        r = d[d.name.str.startswith(name)].iloc[0]
        must(short, (f"{r.held_cagr:.2f}", f"{r.mix_part:.2f}"), want)
        ax.scatter([r.held_cagr], [r.mix_part], s=130, facecolor="none", edgecolor=d4.TEXT, linewidth=1.8, zorder=4)
        ax.text(*xy, short, ha=ha, va="center", fontsize=d4.TICK_PT, zorder=2.5, bbox=HALO, **BOLD)
    ax.set_xlim(-1.3, 3.4)
    ax.set_ylim(0, 1.0)
    ax.set_yticks(np.arange(0, 1.01, 0.2))
    ax.grid(axis="x", visible=True)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: signed(v, 0, "%") if v else "0%"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: signed(v, 1) if v else "0"))
    ax.set_xlabel("From pay within education groups (percent a year)")
    fig.text(20 / W, 1 - 45 / H, "From the change in education mix (percentage points a year)", fontsize=d4.TICK_PT,
             color=d4.TEXT_MUTED, va="center")
    out(fig, "04-pay-mix-metros", rows, title="Pay index growth in metro and micro areas, 2015 to 2025", width="wide",
        source=f"{ACS}, tables B20004 and B15003; Bureau of Labor Statistics, R-CPI-U-RS",
        caption="Yearly change after inflation. Each dot is one of the 129 metro or micro areas where both parts pass the test; "
                "the three examples below are circled. The two parts add up to the yearly change in the pay index. Dots above "
                "the dashed line have a larger education mix part than pay part. The test for the education mix part is approximate.",
        alt="Scatter plot of 129 metro and micro areas where both parts of the pay index change pass the test. The horizontal "
            "axis is growth from pay within education groups, in percent a year; the vertical axis is growth from the change in "
            "education mix, in points a year. The dots are widely scattered. Three are circled: New York sits left of zero on "
            "pay with a large mix part, Indianapolis near the line where both parts are equal, and Twin Falls, ID far right "
            "with a small mix part.")


def shape(d):
    """An SVG path of M, L and Z commands as a matplotlib path."""
    pts, codes = [], []
    for ring in re.findall(r"M[^M]*", d):
        p = [tuple(map(float, q.split(","))) for q in re.findall(r"-?[\d.]+,-?[\d.]+", ring)]
        pts += p + [p[0]]
        codes += [MPath.MOVETO] + [MPath.LINETO] * (len(p) - 1) + [MPath.CLOSEPOLY]
    return MPath(pts, codes)


def tint(t):
    return tuple((1 - t) * a + t * b for a, b in zip(to_rgb(d4.BG), to_rgb(d4.ACCENT)))


def map_classes():
    """{area id: class} as the map colors them: 'none', 'hatch', or 3, 4, 5 for the three rising steps."""
    d = split().set_index("geoid")
    shown = np.sort(d.mix_part[d.mix_sig].abs().to_numpy())
    target = shown[int(0.9 * (len(shown) - 1))] / 3
    k = min([0.05, 0.1, 0.2, 0.25, 0.5, 0.75, 1], key=lambda s: abs(s - target))
    cls = {i: "hatch" if not r.mix_sig else (3 if r.mix_part < k else 4 if r.mix_part < 2 * k else 5)
           for i, r in d.iterrows()}
    assert (d.mix_part[d.mix_sig] > 0).all()
    return cls, k


def box():
    _, geo = load()
    r = split().set_index("geoid").loc[NEW_YORK]
    table = [("Median pay, all workers", signed(r.all_cagr, 2, "%"), r.all_sig, ""),
             ("Pay index, total", signed(r.own_cagr, 2, "%"), r.own_sig, "*"),
             ("From pay within education groups", signed(r.held_cagr, 2, "%"), r.held_sig, ""),
             ("From the education mix", signed(r.mix_part, 2, " pts"), r.mix_sig, "*")]
    must("New York", [(v, bool(s)) for _, v, s, _ in table],
         [("+0.73%", True), ("+0.46%", True), ("−0.20%", True), ("+0.65 pts", True)])
    cls, _ = map_classes()
    W, H, top = 1600, 1450, 830
    fig = plt.figure(figsize=(W / d4.DPI, H / d4.DPI), dpi=d4.DPI)
    ax = fig.add_axes([0, 1 - top / H, 1, top / H])
    x0, y0, wide = 505, 75, 460                               # the part of the map the old picture showed
    ax.set_xlim(x0, x0 + wide)
    ax.set_ylim(y0 + wide * top / W, y0)
    ax.set_axis_off()
    plt.rcParams["hatch.linewidth"] = 0.8
    style = {"none": dict(fc=d4.GRID, ec=d4.BG), "hatch": dict(fc=d4.BG, ec=d4.CONTEXT, hatch="/////"),
             3: dict(fc=tint(0.35), ec=d4.BG), 4: dict(fc=tint(0.65), ec=d4.BG), 5: dict(fc=tint(1), ec=d4.BG)}
    for a in geo["cbsa"]:
        ax.add_patch(PathPatch(shape(a["d"]), lw=0.4, **style[cls.get(a["id"], "none")]))
    for s in geo["state"]:
        ax.add_patch(PathPatch(shape(s["d"]), fc="none", ec=d4.TEXT_MUTED, lw=0.8))
    ny = next(a for a in geo["cbsa"] if a["id"] == NEW_YORK)
    ax.add_patch(PathPatch(shape(ny["d"]), fc=style[cls[NEW_YORK]]["fc"], ec=d4.TEXT, lw=2.6, joinstyle="round"))

    card = fig.add_axes([0, 0, 1, 1])
    card.set_xlim(0, W)
    card.set_ylim(H, 0)
    card.set_axis_off()
    card.patch.set_alpha(0)
    L, R = 60, 1540
    card.add_patch(FancyBboxPatch((L, 850), R - L, 560, boxstyle="round,pad=0,rounding_size=4", fc=d4.BG, ec=d4.CONTEXT, lw=1.2))

    def t(x, y, s, right=False, size=17, color=d4.TEXT, **kw):
        card.text(x, y, s, fontsize=size, color=color, ha="right" if right else "left", va="center", **kw)
    t(L + 45, 915, "New York-Newark-Jersey City, NY-NJ Metro Area", fontweight="bold")
    t(1215, 1000, "Yearly change", True, d4.TICK_PT, d4.TEXT_MUTED)
    t(R - 45, 1000, "Passes test", True, d4.TICK_PT, d4.TEXT_MUTED)
    card.plot([L + 45, R - 45], [1040] * 2, color=d4.GRID, lw=1.2)
    for i, (name, v, ok, star) in enumerate(table):
        y, kw = 1093 + 84 * i, dict(fontweight="bold") if i == 3 else {}
        t(L + 45 + (45 if i > 1 else 0), y, name, **kw)
        t(1215, y, v, True, **kw)
        t(R - 45, y, ("Yes" if ok else "No") + star, True, **kw)
    out(fig, "05-map-tooltip-new-york", [("2015 to 2025", v.replace("−", "-"), f"New York-Newark-Jersey City, NY-NJ Metro Area: {n}")
                                          for n, v, _, _ in table],
        title="What the map shows for New York", source=f"{ACS}, tables B20004 and B15003; Bureau of Labor Statistics, R-CPI-U-RS",
        caption="The numbers in the pop-up box for New York on the map's pay view, 2015 to 2025, after inflation. Pts means "
                "percentage points a year, and * marks an approximate test. Darker blue areas have a larger education mix part; "
                "hatched areas do not pass the test.",
        alt="Map of metro and micro areas in the eastern half of the United States with the New York-Newark-Jersey City metro "
            "area outlined, above a box with its numbers. The box shows median pay for all workers up 0.73% a year, the pay "
            "index up 0.46% a year, pay within education groups down 0.20% a year, and the education mix part up 0.65 points a "
            "year, with each change passing the test.")


def cover():
    """1680x1080: words on the left, the national pay index bridge on the right."""
    _, h1, h2, o2, _, _ = nation()
    fig = plt.figure(figsize=(1680 / 200, 1080 / 200), dpi=200)
    ax = fig.add_axes([735 / 1680, 215 / 1080, 815 / 1680, 650 / 1080])
    ax.set_axis_off()
    steps = [("2015 pay index", 0, h1, TOTAL, d4.TEXT), ("Pay within education groups", h1, h2, PRICE, PRICE_T),
             ("Education mix", h2, o2, MIX, MIX_T), ("2025 pay index", 0, o2, TOTAL, d4.TEXT)]
    for i, (name, a, b, c, tc) in enumerate(steps):
        y = 3 - i
        ax.barh(y, b - a, left=a, height=0.46, color=c, linewidth=0, zorder=2)
        ax.text(0 if a == 0 else a - o2 * 0.02, y + (0.36 if a == 0 else 0), name, ha="left" if a == 0 else "right",
                va="center", fontsize=13, color=tc, **BOLD)
        if i < 3:
            ax.plot([b, b], [y - 0.23, y - 0.77], color=d4.TEXT_MUTED, lw=1.2, zorder=1)
    ax.set_xlim(0, o2)
    ax.set_ylim(-0.25, 3.5)

    def t(y, s, size, font, c, w):
        fig.text(140 / 1680, 1 - y / 1080, s, fontsize=size * 0.36, family=font, color=c, fontweight=w, va="top")
    y = 270
    fig.add_artist(plt.Rectangle((140 / 1680, 1 - (y + 8) / 1080), 64 / 1680, 8 / 1080, color=d4.ACCENT, transform=fig.transFigure))
    t(y + 40, "DATA STORY", 30, "Inter", d4.ACCENT, "semibold")
    y += 102
    for s in ("How rising", "education", "changes the", "story on pay"):
        t(y, s, 64, "Schibsted Grotesk", d4.TEXT, "bold")
        y += 76
    y += 26
    for s in ("U.S. pay index after", "inflation, 2015 to 2025"):
        t(y, s, 36, "Inter", d4.TEXT_MUTED, "normal")
        y += 48
    t(942, "Data 4 The People", 28, "Inter", d4.TEXT, "semibold")
    d4.save(fig, OUT / f"{SLUG}-hero-1680x1080.png")
    plt.close(fig)


JOBS = {"01": education, "02": coffee, "03": pay, "04": metros, "05": box, "cover": cover}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for job in sys.argv[1:] or JOBS:
        JOBS[job]()
