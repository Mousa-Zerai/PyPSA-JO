# SPDX-License-Identifier: MIT
# PyPSA-JO: detailed map of the transmission grid, for the README, docs and papers.
"""
A publication map of Jordan's grid: 400 kV and 132 kV line routes
(OpenStreetMap via PyPSA-Earth), substations named as on NEPCO's transmission
map, cities and towns (GeoNames), interconnectors, neighbouring countries and
water (Natural Earth), with insets for Amman-Zarqa and Aqaba.

    python scripts/plot_grid_detail.py
    python scripts/plot_grid_detail.py --min-population 3000

Reads   <pypsa-earth>/networks/JO/base.nc                 (line routes and voltages)
        data/jordan/reference/nepco_map_substations.csv   (substation names)
        data/jordan/interconnectors.csv
        data/external/JO_geonames.zip                     (places, GeoNames, CC BY 4.0)
        data/external/ne_10m_*.zip                        (Natural Earth, public domain)
Writes  docs/images/grid_detail.png and grid_detail.svg

Download the external data once (not committed):
    mkdir -p data/external && cd data/external
    curl -L -o JO_geonames.zip https://download.geonames.org/export/dump/JO.zip
    for f in cultural/ne_10m_admin_0_countries physical/ne_10m_lakes physical/ne_10m_ocean; do
      curl -L -O https://naciscdn.org/naturalearth/10m/$f.zip; done
    curl -L -o ne_10m_rivers.zip https://naciscdn.org/naturalearth/10m/physical/ne_10m_rivers_lake_centerlines.zip

Colours: 400 kV red and 132 kV blue, as on NEPCO's map (dataviz reference
palette slots 8 and 1, validated as a pair: CVD dE 23, normal-vision dE 34).
"""
import argparse
import unicodedata
import zipfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import geopandas as gpd
import matplotlib.patheffects as pe_
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa
from matplotlib.lines import Line2D
from shapely import wkt
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "jordan" / "reference"
EXT = ROOT / "data" / "external"

plt.rcParams["font.family"] = ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
V400, V132 = "#ec4647", "#257de0"
TEXT, TEXT2, TEXT3 = "#1a1a1a", "#4d4d4d", "#8c8c8c"
JORDAN, NEIGHBOUR, BORDER = "#fbfbf8", "#ecebe6", "#8f8f8f"
WATER, WATER_TEXT = "#d6e6f3", "#4f7fa8"
HALO = [pe_.withStroke(linewidth=2.6, foreground="white")]
CASING = "white"

MAIN = (34.55, 39.45, 29.05, 33.50)          # lon0, lon1, lat0, lat1
AMMAN = (35.70, 36.25, 31.75, 32.20)
AQABA = (34.80, 35.18, 29.30, 29.66)

# Common English spellings for places whose GeoNames name is a transliteration.
ENGLISH = {
    "As Salt": "Salt", "Ajlun": "Ajloun", "'Ajlun": "Ajloun", "Ar Ramtha": "Ramtha",
    "At Tafilah": "Tafila", "Karak City": "Karak", "Al Fuhays": "Fuheis", "Az Zulayl": "Dhuleil",
    "Wadi Musa": "Wadi Musa (Petra)", "Wadi as Sir": "Wadi as-Seer", "Al Azraq ash Shamali": "Azraq",
    "Ar Ruwayshid": "Ruwished", "Ruwaished": "Ruwished", "Al Quwayrah": "Quweira", "Al Jafr": "Jafr",
    "Ash Shawbak": "Shoubak", "Al Hasa": "Hasa", "Dayr `Alla": "Deir Alla", "Dayr Alla": "Deir Alla",
    "Ash Shunah al Janubiyah": "South Shuneh", "Ash Shunah ash Shamaliyah": "North Shuneh",
    "Suwaylih": "Sweileh", "Al Mafraq": "Mafraq", "Al Qatranah": "Qatrana", "Ar Rishah": "Risha",
    "Khuraybat as Suq": "Khraibet al-Souq", "Marj Al Hamam": "Marj al-Hamam",
}
SKIP = {"Rukban"}   # a camp on the Syrian border berm, not a town on the grid
NEIGHBOURS = {      # label positions (lon, lat)
    "SYRIA": (36.6, 33.2), "IRAQ": (39.15, 33.05), "SAUDI ARABIA": (37.9, 29.75),
    "EGYPT": (34.68, 29.5), "PALESTINE": (35.0, 31.55),
}
WATER_LABELS = {"Dead Sea": (35.42, 31.45, 90), "Gulf of\nAqaba": (34.88, 29.15, 0)}


def plain(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c))
    return s.replace("‘", "").replace("’", "").replace("`", "").strip()


def load_places(min_pop):
    cols = ["geonameid", "name", "asciiname", "alternatenames", "lat", "lon", "fclass", "fcode",
            "cc", "cc2", "a1", "a2", "a3", "a4", "population", "elevation", "dem", "tz", "mod"]
    with zipfile.ZipFile(EXT / "JO_geonames.zip") as z:
        d = pd.read_csv(z.open("JO.txt"), sep="\t", names=cols, low_memory=False)
    p = d[(d.fclass == "P") & ~d.fcode.isin(["PPLX", "PPLQ", "PPLH", "PPLW"])].copy()
    p = p[p.fcode.isin(["PPLC", "PPLA", "PPLA2"]) | (p.population >= min_pop)]
    p = p[~p.asciiname.isin(SKIP)]
    p["label"] = p.asciiname.map(lambda s: ENGLISH.get(s, ENGLISH.get(plain(s), plain(s)))).str.strip("'")
    p["rank"] = np.select([p.fcode == "PPLC", p.fcode == "PPLA", p.population >= 50000], [0, 1, 2], 3)
    return p.sort_values(["rank", "population"], ascending=[True, False])


def load_basemap():
    clip = box(33.0, 27.5, 41.0, 35.0)
    rd = lambda f: gpd.read_file(EXT / f, bbox=clip).clip(clip)
    return {"countries": rd("ne_10m_admin_0_countries.zip"), "lakes": rd("ne_10m_lakes.zip"),
            "ocean": rd("ne_10m_ocean.zip"), "rivers": rd("ne_10m_rivers.zip")}


class Labeller:
    """Greedy placement: a label that would overlap one already placed is skipped."""

    def __init__(self, ax):
        self.ax, self.boxes = ax, []
        self.r = ax.figure.canvas.get_renderer()

    def add(self, x, y, text, **kw):
        t = self.ax.annotate(text, (x, y), annotation_clip=True, **kw)
        bb = t.get_window_extent(self.r).expanded(1.10, 1.30)
        axbb = self.ax.get_window_extent(self.r)
        if any(bb.overlaps(b) for b in self.boxes) or not axbb.contains(bb.x0, bb.y0) \
                or not axbb.contains(bb.x1, bb.y1):
            t.remove()
            return False
        self.boxes.append(bb)
        return True


def frame(ax, ext):
    ax.set_xlim(ext[0], ext[1])
    ax.set_ylim(ext[2], ext[3])
    ax.set_aspect(1 / np.cos(np.radians((ext[2] + ext[3]) / 2)))
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_color(BORDER)
        sp.set_linewidth(0.8)


def draw_base(ax, bm, scale):
    ax.set_facecolor(NEIGHBOUR)
    c = bm["countries"]
    c[c.ADM0_A3 != "JOR"].plot(ax=ax, color=NEIGHBOUR, edgecolor="white", linewidth=1.2, zorder=0)
    c[c.ADM0_A3 == "JOR"].plot(ax=ax, color=JORDAN, edgecolor=BORDER, linewidth=1.3 * scale, zorder=0.5)
    bm["ocean"].plot(ax=ax, color=WATER, edgecolor="none", zorder=0.6)
    bm["lakes"].plot(ax=ax, color=WATER, edgecolor="none", zorder=0.6)
    bm["rivers"].plot(ax=ax, color=WATER_TEXT, linewidth=0.7 * scale, alpha=0.6, zorder=0.7)
    ax.set_xlabel("")
    ax.set_ylabel("")


def draw_lines(ax, n, ic, scale):
    L = n.lines.assign(v=n.lines.bus0.map(n.buses.v_nom))
    for v, col, lw in [(132, V132, 1.0), (400, V400, 2.0)]:
        for geom in L.loc[np.isclose(L.v, v), "geometry"]:
            try:
                g = wkt.loads(geom)
            except Exception:
                continue
            for part in getattr(g, "geoms", [g]):
                x, y = part.xy
                ax.plot(x, y, color=CASING, lw=(lw + 1.4) * scale, solid_capstyle="round", zorder=2)
                ax.plot(x, y, color=col, lw=lw * scale, solid_capstyle="round", zorder=2.1 + v / 1000)
    for r in ic.itertuples():
        col = V400 if r.voltage_kV >= 300 else V132
        ax.annotate("", xy=(r.far_lon, r.far_lat), xytext=(r.jordan_lon, r.jordan_lat), zorder=2.5,
                    arrowprops=dict(arrowstyle="-|>", color=col, lw=1.3 * scale, linestyle=(0, (3, 2)),
                                    shrinkA=0, shrinkB=0, mutation_scale=9 * scale))


def draw_points(ax, subs, places, ext, scale, lab, skip_box=None):
    def inside(lon, lat, b=ext):
        return b[0] <= lon <= b[1] and b[2] <= lat <= b[3]

    def skipped(lon, lat):
        return skip_box is not None and inside(lon, lat, skip_box)

    s = subs.dropna(subset=["lat", "lon"])
    s = s[[inside(x, y) for x, y in zip(s.lon, s.lat)]]
    is400 = s.kV_on_map.astype(str).str.contains("400")
    ax.scatter(s.lon[~is400], s.lat[~is400], s=9 * scale, color=TEXT, zorder=5, linewidth=0)
    ax.scatter(s.lon[is400], s.lat[is400], s=24 * scale, color=TEXT, marker="s", zorder=5,
               edgecolor="white", linewidth=0.6)
    towns = {plain(t).lower().replace("'", ""): (x, y) for t, x, y in zip(places.label, places.lon, places.lat)}

    def repeats_town(name, lon, lat):
        k = plain(name).lower().replace("'", "")
        return k in towns and abs(towns[k][0] - lon) + abs(towns[k][1] - lat) < 0.15

    def town(r, size, weight, colour):
        if lab.add(r.lon, r.lat, r.label, xytext=(4, 3), textcoords="offset points", fontsize=size,
                   fontweight=weight, color=colour, path_effects=HALO, zorder=7):
            ax.scatter(r.lon, r.lat, s={0: 34, 1: 20, 2: 12}.get(r.rank, 7) * scale, color="white",
                       edgecolor=TEXT2, linewidth=0.9, zorder=4.5)

    pl = places[[inside(x, y) and not skipped(x, y) for x, y in zip(places.lon, places.lat)]]
    for r in pl[pl["rank"] <= 1].itertuples():                     # capital and governorate seats
        town(r, 11 if r.rank == 0 else 9.5, "bold", TEXT)
    for r in s[is400].itertuples():                                 # 400 kV substations
        if not skipped(r.lon, r.lat):
            lab.add(r.lon, r.lat, r.nepco_map_name, xytext=(5, -10), textcoords="offset points",
                    fontsize=7.8, fontweight="bold", color=TEXT, path_effects=HALO, zorder=6)
    for r in pl[pl["rank"] >= 2].itertuples():                      # towns
        town(r, 7.6, "normal", TEXT2)
    for r in s[~is400].itertuples():                                # 132 kV substations
        if not skipped(r.lon, r.lat) and not repeats_town(r.nepco_map_name, r.lon, r.lat):
            lab.add(r.lon, r.lat, r.nepco_map_name, xytext=(4, -8), textcoords="offset points",
                    fontsize=6.6, color=TEXT3, path_effects=HALO, zorder=6)


def scale_bar(ax, lon0, lat0, km=100):
    dlon = km / (111.32 * np.cos(np.radians(lat0)))
    for i, (a, b) in enumerate([(0, 0.5), (0.5, 1)]):
        ax.add_patch(plt.Rectangle((lon0 + a * dlon, lat0), (b - a) * dlon, 0.035,
                                   facecolor=TEXT if i == 0 else "white", edgecolor=TEXT, lw=0.8, zorder=9))
    for f, t in [(0, "0"), (0.5, f"{km // 2}"), (1, f"{km} km")]:
        ax.text(lon0 + f * dlon, lat0 + 0.07, t, ha="center", va="bottom", fontsize=8, color=TEXT, zorder=9)


def north_arrow(ax, lon, lat):
    ax.annotate("N", xy=(lon, lat + 0.22), xytext=(lon, lat), ha="center", va="top", fontsize=10,
                fontweight="bold", color=TEXT, zorder=9,
                arrowprops=dict(arrowstyle="-|>", color=TEXT, lw=1.2, mutation_scale=12))


def inset_box(ax, b, label, lab, where="right"):
    """Dashed box on the main map; its label is placed first so towns avoid it."""
    ax.add_patch(plt.Rectangle((b[0], b[2]), b[1] - b[0], b[3] - b[2], fill=False, ec=TEXT2, lw=0.9,
                               ls=(0, (4, 2)), zorder=8))
    x, y, ha = (b[1] + 0.03, b[2] + 0.02, "left") if where == "right" else (b[0], b[3] + 0.03, "left")
    lab.add(x, y, label, xytext=(0, 0), textcoords="offset points", fontsize=7.5, color=TEXT2,
            ha=ha, va="bottom", style="italic", zorder=8, path_effects=HALO)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--pypsa-earth", default="../pypsa-earth")
    p.add_argument("--run", default="JO")
    p.add_argument("--network", default=None, help="base.nc (default <pypsa-earth>/networks/<run>/base.nc)")
    p.add_argument("--min-population", type=int, default=5000)
    p.add_argument("--out", default=str(ROOT / "docs" / "images" / "grid_detail.png"))
    a = p.parse_args()
    need = ["JO_geonames.zip", "ne_10m_admin_0_countries.zip", "ne_10m_lakes.zip", "ne_10m_ocean.zip",
            "ne_10m_rivers.zip"]
    missing = [f for f in need if not (EXT / f).exists()]
    if missing:
        raise SystemExit(f"Missing in data/external: {', '.join(missing)}. See the download lines at the "
                         "top of this script.")
    pe = Path(a.pypsa_earth).expanduser()
    n = pypsa.Network(a.network or pe / "networks" / a.run / "base.nc")
    subs = pd.read_csv(REF / "nepco_map_substations.csv")
    places = load_places(a.min_population)
    bm = load_basemap()
    ic = pd.read_csv(ROOT / "data" / "jordan" / "interconnectors.csv")
    ic = ic[ic.status.astype(str).str.startswith("operating")]
    far = {"EG": (34.80, 29.47), "IQ": (39.40, 32.80), "PS": (35.40, 31.90), "SY": (36.05, 33.0),
           "SA": (37.6, 30.6)}
    ic = ic.assign(far_lon=ic.neighbour.map(lambda c: far.get(c, (np.nan,))[0]),
                   far_lat=ic.neighbour.map(lambda c: far.get(c, (np.nan, np.nan))[1])).dropna(subset=["far_lon"])

    fig = plt.figure(figsize=(16, 11), dpi=150)
    fig.canvas.draw()

    # ---- main map
    ax = fig.add_axes([0.015, 0.035, 0.60, 0.93])
    frame(ax, MAIN)
    draw_base(ax, bm, 1.0)
    for name, (x, y) in NEIGHBOURS.items():
        ax.text(x, y, name, ha="center", va="center", fontsize=9, color=TEXT3, fontweight="bold", zorder=1)
    for name, (x, y, rot) in WATER_LABELS.items():
        ax.text(x, y, name, ha="center", va="center", fontsize=7.5, color=WATER_TEXT, style="italic",
                rotation=rot, zorder=1)
    draw_lines(ax, n, ic, 1.0)
    fig.canvas.draw()
    main_lab = Labeller(ax)
    inset_box(ax, AMMAN, "see inset", main_lab, "right")
    inset_box(ax, AQABA, "see inset", main_lab, "right")
    draw_points(ax, subs, places, MAIN, 1.0, main_lab, skip_box=AMMAN)
    scale_bar(ax, 37.35, 29.25)
    north_arrow(ax, 39.15, 29.25)

    # ---- right column: title, insets, legend, sources
    fig.text(0.635, 0.945, "Jordan's transmission grid", fontsize=21, fontweight="bold", color=TEXT)
    fig.text(0.635, 0.915, "PyPSA-JO · 400 kV and 132 kV network with named substations",
             fontsize=11, color=TEXT2)
    for (rect, ext, title, scale) in [([0.635, 0.45, 0.355, 0.41], AMMAN, "Amman – Zarqa", 1.25),
                                      ([0.635, 0.15, 0.17, 0.27], AQABA, "Aqaba and the Egypt link", 1.25)]:
        iax = fig.add_axes(rect)
        frame(iax, ext)
        draw_base(iax, bm, scale)
        if ext == AQABA:
            iax.text(34.86, 29.60, "EGYPT", fontsize=8, color=TEXT3, fontweight="bold", zorder=1)
            iax.text(34.87, 29.42, "Gulf of\nAqaba", fontsize=7.5, color=WATER_TEXT, style="italic",
                     ha="center", zorder=1)
        draw_lines(iax, n, ic, scale)
        fig.canvas.draw()
        draw_points(iax, subs, places, ext, scale, Labeller(iax))
        iax.set_title(title, fontsize=10.5, fontweight="bold", color=TEXT, loc="left", pad=4)
    handles = [Line2D([], [], color=V400, lw=2.4, label="400 kV line"),
               Line2D([], [], color=V132, lw=1.4, label="132 kV line"),
               Line2D([], [], color=V400, lw=1.4, ls=(0, (3, 2)), label="Interconnector\n(colour = voltage)"),
               Line2D([], [], marker="s", color=TEXT, lw=0, markersize=6, label="400 kV substation"),
               Line2D([], [], marker="o", color=TEXT, lw=0, markersize=3.5, label="132 kV substation"),
               Line2D([], [], marker="o", color="white", markeredgecolor=TEXT2, lw=0, markersize=7,
                      label="City or town")]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.82, 0.445), frameon=False,
               fontsize=9.5, handlelength=2.2, labelspacing=0.9)
    fig.text(0.635, 0.035,
             "Sources: line routes © OpenStreetMap contributors (ODbL), via PyPSA-Earth;\n"
             "substation names from NEPCO's National Transmission Grid map;\n"
             "places: GeoNames (CC BY 4.0); borders and water: Natural Earth (public domain).\n"
             "Borders are shown for orientation only.",
             fontsize=7.5, color=TEXT2, linespacing=1.5)

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor="white")
    fig.savefig(out.with_suffix(".svg"), facecolor="white")
    print(f"Saved {out} and {out.with_suffix('.svg').name}")


if __name__ == "__main__":
    main()
