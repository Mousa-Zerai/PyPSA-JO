# SPDX-License-Identifier: MIT
# PyPSA-JO: solve one named future scenario for one year.
"""
Solve a named scenario (config/scenarios/<name>.yaml) for one future year.

    python scripts/run_scenario.py current_policy 2030
    python scripts/run_scenario.py high_renewables 2050
    python scripts/run_scenario.py current_policy 2030 --dry-run   # build only, no solve

Starts from the validated 2024 base-year network that PyPSA-Earth prepared
(15 named zones), so PyPSA-Earth is NOT rerun for each scenario. Then, in order:

  1. lines: planning margin (s_max_pu 0.7), may be reinforced up to a volume cap
  2. demand: 2024 profile scaled by the JESS growth path
  3. Aqaba-Amman water conveyance load (+ its own solar) from 2029
  4. fleet: retirements (DateOut, age) and pipeline plants (powerplants_pipeline.csv)
  5. new solar, wind, CCGT, OCGT the model may build (technology-data costs)
  6. storage: batteries anywhere; Mujib pumped hydro (fixed size)
  7. interconnectors: 2024 flows held flat, or links to neighbour markets
  8. green hydrogen hub at Aqaba (only in hydrogen scenarios)
  9. renewables-share minimum (JESS target, on JESS's basis) as an extra constraint
 10. stability limit (solar + wind share at any moment) and build cap
 11. solve with HiGHS ("overnight": cheapest system for that year on its own)

Reads   <pypsa-earth>/networks/JO/<base network>.nc        (name from config/config.jordan.yaml)
        <pypsa-earth>/resources/JO/costs_<year>_elec.csv    (make with snakemake first, see docs/scenarios.md)
        data/jordan/*.csv, config/scenarios/*.yaml
Writes  results/scenarios/<scenario>/<year>.nc and <year>_summary.csv  (gitignored)

All numbers and assumptions live in the YAML files, not here.
"""

import argparse
import copy
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pypsa
import xarray as xr
import yaml

from _jo import network_name
import distribution_solar as dsol
import operations as ops

SCEN_DIR = Path("config/scenarios")
DATA = Path("data/jordan")
H2_LHV_MWh_per_t = 33.33   # lower heating value of hydrogen
HOURS_PER_YEAR = 8760      # to turn annual energy (GWh/yr, kt/yr) into average MW

GAS_CARRIERS = ["CCGT", "OCGT"]
RE_CARRIERS = ["solar", "onwind"]


# --------------------------------------------------------------- helpers
def deep_merge(base, over):
    """Merge dict `over` into a copy of `base` (nested dicts merged, rest replaced)."""
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and not _is_year_map(v):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _is_year_map(d):
    return isinstance(d, dict) and len(d) > 0 and all(isinstance(k, int) for k in d)


def load_scenario(name):
    """Scenario settings = future.yaml defaults + inherited scenario + this file."""
    path = SCEN_DIR / f"{name}.yaml"
    if not path.exists():
        options = sorted(p.stem for p in SCEN_DIR.glob("*.yaml") if p.stem != "future")
        raise SystemExit(f"No scenario '{name}'. Choose from: {', '.join(options)}")
    own = yaml.safe_load(path.read_text()) or {}
    if name == "future":
        return own
    parent = own.pop("inherit", "future")
    return deep_merge(load_scenario(parent), own)


def at_year(value, year):
    """A number, or {year: number} interpolated in a straight line (flat outside).

    In a year map, null means "no limit": it is returned for that exact year,
    and years without null are interpolated from the other entries.
    """
    if not _is_year_map(value):
        return value
    if year in value:
        return value[year]
    ys = sorted(y for y in value if value[y] is not None)
    if not ys:
        return None
    later_null = [y for y in value if value[y] is None and y < year and y > max(
        [k for k in ys if k < year], default=-1)]
    if later_null:                      # a null already applies before this year
        return None
    return float(np.interp(year, ys, [value[y] for y in ys]))


def km(lat1, lon1, lat2, lon2):
    """Distance in km (equirectangular; fine at Jordan's scale)."""
    x = np.radians(lon2 - lon1) * np.cos(np.radians((lat1 + lat2) / 2))
    y = np.radians(lat2 - lat1)
    return 6371.0 * np.sqrt(x ** 2 + y ** 2)


class Model:
    """The network plus the bookkeeping we report at the end."""

    def __init__(self, n, cfg, year, costs):
        self.n, self.cfg, self.year, self.costs = n, cfg, year, costs
        # Grid buses = AC buses of the PyPSA-Earth network (before we add any).
        self.grid_buses = n.buses.index[n.buses.carrier == "AC"].tolist()
        self.domestic_loads = n.loads.index.tolist()
        self.grid_to_h2_links = []
        self.notes = []
        self.objective_override = None   # set by --summarise-only
        self.shortfall_override = None

    @classmethod
    def from_solved(cls, n, cfg, year, costs):
        """Rebuild the bookkeeping from a network that run_scenario.py saved."""
        m = cls.__new__(cls)
        m.n, m.cfg, m.year, m.costs, m.notes = n, cfg, year, costs, []
        b = n.buses
        m.grid_buses = b.index[(b.carrier == "AC") & (b.index != "Aqaba H2 hub")
                               & ~b.index.str.endswith(" market")].tolist()
        m.domestic_loads = n.loads.index[~n.loads.carrier.isin(
            ["interconnector", "H2 export"])].tolist()
        m.grid_to_h2_links = [l for l in ["Aqaba H2 hub grid connection"] if l in n.links.index]
        m.objective_override = m.shortfall_override = None
        return m

    def note(self, text):
        self.notes.append(text)
        print("  " + text)

    def nearest_bus(self, lat, lon, candidates=None):
        b = self.n.buses.loc[candidates if candidates is not None else self.grid_buses]
        d = km(lat, lon, b.y, b.x)
        return d.idxmin(), float(d.min())

    def zone_buses(self, zones):
        """Buses for a list of zone names from data/jordan/zones.csv ("all" = every bus)."""
        if zones == "all":
            return list(self.grid_buses)
        z = pd.read_csv(DATA / "zones.csv").set_index("zone")
        missing = [x for x in zones if x not in z.index]
        if missing:
            raise SystemExit(f"Unknown zone(s) {missing}; see data/jordan/zones.csv")
        return sorted({self.nearest_bus(z.at[x, "lat"], z.at[x, "lon"])[0] for x in zones})

    def carrier(self, name, **kw):
        if name not in self.n.carriers.index:
            self.n.add("Carrier", name, **kw)

    def cost(self, tech, attr):
        try:
            return float(self.costs.at[tech, attr])
        except KeyError:
            raise SystemExit(f"'{tech}' / '{attr}' not in the cost file for {self.year}.")

    def profile_like(self, bus, carrier):
        """p_max_pu of the existing `carrier` generator at `bus` (or the nearest one)."""
        g = self.n.generators
        cand = g.index[g.carrier == carrier]
        if len(cand) == 0:
            raise SystemExit(f"No {carrier} generator in the base network to copy a profile from.")
        here = [c for c in cand if g.at[c, "bus"] == bus]
        if here:
            src = here[0]
        else:
            b = self.n.buses
            d = km(b.at[bus, "y"], b.at[bus, "x"], b.loc[g.loc[cand, "bus"], "y"].values,
                   b.loc[g.loc[cand, "bus"], "x"].values)
            src = cand[int(np.argmin(d))]
        return self.n.generators_t.p_max_pu[src]


# ------------------------------------------------------------ the steps
def set_lines(m):
    n, c = m.n, m.cfg["lines"]
    n.lines["s_max_pu"] = c["s_max_pu"]
    if not c.get("extendable", False) or n.lines.empty:
        m.note(f"Lines: s_max_pu {c['s_max_pu']}, no reinforcement")
        return
    factor = at_year(c["volume_limit"], m.year)
    n.lines["s_nom_min"] = n.lines.s_nom
    n.lines["s_nom_extendable"] = True
    n.lines["capital_cost"] = m.cost("HVAC overhead", "capital_cost") * n.lines.length
    volume = float((n.lines.length * n.lines.s_nom).sum())
    if "lv_limit" in n.global_constraints.index:   # in case PyPSA-Earth added one
        n.remove("GlobalConstraint", "lv_limit")
    n.add("GlobalConstraint", "lv_limit", type="transmission_volume_expansion_limit",
          carrier_attribute="AC", sense="<=", constant=factor * volume)
    m.note(f"Lines: s_max_pu {c['s_max_pu']}; may be reinforced up to x{factor:.2f} "
           f"of today's {volume / 1e6:.1f} TW·km")


def scale_demand(m):
    c = m.cfg["demand"]
    factor = at_year(c["growth_index"][c["path"]], m.year)
    n = m.n
    n.loads_t.p_set[m.domestic_loads] *= factor
    w = n.snapshot_weightings.generators
    twh = (n.loads_t.p_set[m.domestic_loads].sum(axis=1) * w).sum() / 1e6
    peak = n.loads_t.p_set[m.domestic_loads].sum(axis=1).max()
    m.note(f"Demand: {c['path']} path, x{factor:.3f} of 2024 -> {twh:.1f} TWh, "
           f"peak {peak:,.0f} MW (3-h average)")


def add_distribution_solar(m):
    """Gross demand + fixed distribution/rooftop solar (v0.2 step 4).

    Runs after scale_demand: the loads already include demand growth, so the
    2024 distribution-solar energy is grossed up by the same growth index.
    """
    c = m.cfg.get("distribution_solar", {})
    if not c.get("enabled"):
        return
    idx = at_year(m.cfg["demand"]["growth_index"][m.cfg["demand"]["path"]], m.year)
    cap24, e24 = c["capacity_MW_2024"], c["energy_GWh_2024"]
    cap = cap24 * idx if c.get("capacity_MW", "demand") == "demand" else at_year(c["capacity_MW"], m.year)
    r = dsol.add_distribution_solar(m.n, m.domestic_loads, capacity_mw=cap,
                                    energy_gwh=e24 * cap / cap24, gross_up_gwh=e24 * idx,
                                    hours_per_year=HOURS_PER_YEAR)
    m.note(f"Distribution solar: {cap:,.0f} MW, {r['energy_GWh']:,.0f} GWh/yr fixed output; "
           f"demand grossed up x{r['gross_up_factor']:.3f}")


def set_operations(m):
    """Per-plant fuel costs and outages for existing thermal plants; optionally
    linearized unit commitment + spinning reserve (v0.2 step 5, scripts/operations.py)."""
    oc = m.cfg.get("operations", {})
    m.optimize_kwargs, m.reserve_per_mw = {}, 0
    if oc.get("per_plant_marginal_cost"):
        ch = ops.per_plant_marginal_cost(m.n, m.costs)
        if ch:
            m.note("Per-plant marginal cost: " + ", ".join(f"{k} {v:.0f}" for k, (_, v) in ch.items()) + " EUR/MWh")
    types = ops.classify(m.n)
    if oc.get("availability"):
        ops.apply_availability(m.n, types)
    if oc.get("unit_commitment") and oc.get("in_scenarios"):
        step = float(m.n.snapshot_weightings.generators.iloc[0])
        ops.apply_commitment(m.n, types, step)
        m.optimize_kwargs["linearized_unit_commitment"] = True
        m.reserve_per_mw = oc.get("reserve_per_MW_vre", 0)
        m.note(f"Linearized unit commitment for {len(types)} existing plants; "
               f"spinning reserve {m.reserve_per_mw} x solar + wind capacity")


def add_water_conveyance(m):
    c = m.cfg["water_conveyance"]
    if not c.get("enabled") or m.year < c["from_year"]:
        return
    n = m.n
    hours = HOURS_PER_YEAR
    desal = c["desalination_MW"]
    pumping_total = c["energy_GWh"] * 1e3 / hours - desal
    sites = [("desalination", c["desalination_site"], desal)]
    each = pumping_total / len(c["pumping_sites"])
    sites += [(f"pumping {s['name']}", s, each) for s in c["pumping_sites"]]
    m.carrier("water conveyance")
    for label, s, mw in sites:
        bus, d = m.nearest_bus(s["lat"], s["lon"])
        name = f"AAWDCP {label}"
        n.add("Load", name, bus=bus, carrier="water conveyance",
              p_set=pd.Series(mw, index=n.snapshots))
        m.domestic_loads.append(name)
    bus, _ = m.nearest_bus(c["desalination_site"]["lat"], c["desalination_site"]["lon"])
    n.add("Generator", "AAWDCP solar", bus=bus, carrier="solar", p_nom=c["own_solar_MWp"],
          p_max_pu=m.profile_like(bus, "solar"), marginal_cost=m.cost("solar", "marginal_cost"))
    m.note(f"Water conveyance: {c['energy_GWh']:,} GWh/yr load ({desal} MW desalination at "
           f"{bus} + {pumping_total:.0f} MW pumping), own solar {c['own_solar_MWp']} MW")


def update_fleet(m):
    n, c, year = m.n, m.cfg["fleet"], m.year
    g = n.generators
    ppl = pd.read_csv(DATA / "powerplants.csv")
    ppl = ppl[ppl.grid_level.fillna("transmission") == "transmission"]
    tech = ppl.Technology.where(ppl.Fueltype == "Natural Gas", ppl.Fueltype.str.lower())
    ppl = ppl.assign(carrier=tech.replace({"lignite": "lignite"}))
    alive_2024 = ((ppl.DateOut.isna()) | (ppl.DateOut >= 2024)) & \
                 ((ppl.DateIn.isna()) | (ppl.DateIn <= 2024))
    gone = ppl.DateOut.notna() & (ppl.DateOut < year)
    max_age = c.get("retire_gas_after_years")
    if max_age:
        too_old = ppl.carrier.isin(GAS_CARRIERS) & ppl.DateIn.notna() & \
                  (year - ppl.DateIn >= max_age)
        gone |= too_old
    retire = ppl[alive_2024 & gone & ppl.carrier.isin(GAS_CARRIERS + ["lignite"])]
    total = 0.0
    for _, p in retire.iterrows():
        cand = g.index[(g.carrier == p.carrier) & (g.p_nom > 0)]
        if len(cand) == 0:
            continue
        bus, _ = m.nearest_bus(p.lat, p.lon, candidates=g.loc[cand, "bus"].unique())
        gen = g.index[(g.carrier == p.carrier) & (g.bus == bus)][0]
        cut = min(p.Capacity, g.at[gen, "p_nom"])
        g.at[gen, "p_nom"] -= cut
        total += cut
    if len(retire):
        m.note(f"Retired by {year}: {total:,.0f} MW ({', '.join(retire.Name)})")

    pmin = c.get("lignite_p_min_pu")
    if pmin:
        lig = g.index[g.carrier == "lignite"]
        g.loc[lig, "p_min_pu"] = pmin
        m.note(f"Attarat (lignite) must run at least {pmin:.0%} of the time (take-or-pay)")

    if not c.get("include_pipeline", True):
        return
    pipe = pd.read_csv(DATA / "powerplants_pipeline.csv")
    assumed = c.get("pipeline_assumed_date_in", {}) or {}
    for _, p in pipe.iterrows():
        date_in = assumed.get(p.Name, p.DateIn) if p.Name in assumed else p.DateIn
        if date_in is None or (isinstance(date_in, float) and math.isnan(date_in)) \
                or date_in > year:
            continue
        carrier = {"Wind": "onwind", "Solar": "solar"}.get(p.Fueltype, p.Technology)
        bus, d = m.nearest_bus(p.lat, p.lon)
        attrs = dict(bus=bus, carrier=carrier, p_nom=p.Capacity)
        if carrier in RE_CARRIERS:
            attrs.update(p_max_pu=m.profile_like(bus, carrier),
                         marginal_cost=m.cost(carrier, "marginal_cost"))
        else:
            attrs.update(efficiency=m.cost(carrier, "efficiency"),
                         marginal_cost=m.cost(carrier, "marginal_cost"))
        n.add("Generator", p.Name, **attrs)
        m.note(f"Pipeline plant added: {p.Name} {p.Capacity:.0f} MW {carrier} at {bus} "
               f"(from {int(date_in)})")


def add_extendable_generators(m):
    n, c = m.n, m.cfg["extendable"]
    g = n.generators
    for carrier in c["generators"]:
        if carrier in RE_CARRIERS:
            cost_tech = c["solar_cost_technology"] if carrier == "solar" else carrier
            base = g[(g.carrier == carrier) & g.bus.isin(m.grid_buses)
                     & ~g.index.str.startswith(("AAWDCP",))]
            base = base[base.index.isin(n.generators_t.p_max_pu.columns)]
            for name, r in base.iterrows():
                room = r.p_nom_max - r.p_nom if np.isfinite(r.p_nom_max) else np.inf
                if room <= 1:
                    continue
                n.add("Generator", f"{name} new", bus=r.bus, carrier=carrier,
                      p_nom_extendable=True, p_nom_max=room,
                      p_max_pu=n.generators_t.p_max_pu[name],
                      capital_cost=m.cost(cost_tech, "capital_cost"),
                      marginal_cost=m.cost(carrier, "marginal_cost"))
        else:
            if c.get("gas_at_existing_gas_nodes_only", True):
                buses = sorted(g.bus[g.carrier.isin(GAS_CARRIERS)].unique())
            else:
                buses = m.grid_buses
            for bus in buses:
                n.add("Generator", f"{bus} {carrier} new", bus=bus, carrier=carrier,
                      p_nom_extendable=True,
                      efficiency=m.cost(carrier, "efficiency"),
                      capital_cost=m.cost(carrier, "capital_cost"),
                      marginal_cost=m.cost(carrier, "marginal_cost"))
    m.note(f"May build: {', '.join(c['generators'])} "
           f"(costs {m.year}, new solar priced as '{c['solar_cost_technology']}')")


def add_storage(m):
    n = m.n
    b = m.cfg["extendable"]["battery"]
    if b.get("enabled"):
        h = b["max_hours"]
        eff = m.cost("battery inverter", "efficiency") ** 0.5
        m.carrier("battery")
        buses = m.zone_buses(b.get("zones", "all"))
        n.add("StorageUnit", buses, suffix=" battery", bus=buses,
              carrier="battery", p_nom_extendable=True, max_hours=h,
              efficiency_store=eff, efficiency_dispatch=eff, cyclic_state_of_charge=True,
              capital_cost=h * m.cost("battery storage", "capital_cost")
              + m.cost("battery inverter", "capital_cost"))
        m.note(f"May build: batteries ({h} h) at {', '.join(buses)}")
    p = m.cfg["mujib_pumped_hydro"]
    if p.get("enabled") and m.year >= p["from_year"]:
        bus, d = m.nearest_bus(p["site"]["lat"], p["site"]["lon"])
        eff = p["round_trip_efficiency"] ** 0.5
        m.carrier("PHS")
        n.add("StorageUnit", "Mujib pumped hydro", bus=bus, carrier="PHS",
              p_nom=p["p_nom_MW"], max_hours=p["max_hours"],
              efficiency_store=eff, efficiency_dispatch=eff, cyclic_state_of_charge=True)
        m.note(f"Mujib pumped hydro: {p['p_nom_MW']} MW x {p['max_hours']} h at {bus} "
               f"({d:.0f} km away)")


def add_interconnectors(m):
    n, c = m.n, m.cfg["interconnectors"]
    ic = pd.read_csv(DATA / "interconnectors.csv").set_index("name")
    m.carrier("interconnector")
    if c["mode"] == "fixed":
        hours = HOURS_PER_YEAR
        ic = ic[ic.flow_2024_GWh.fillna(0) != 0]
        for name, r in ic.iterrows():
            bus, _ = m.nearest_bus(r.jordan_lat, r.jordan_lon)
            mw = r.flow_2024_GWh * 1e3 / hours
            n.add("Load", f"interconnector {name}", bus=bus, carrier="interconnector",
                  p_set=pd.Series(mw, index=n.snapshots))
        m.note(f"Interconnectors: 2024 flows held flat ({len(ic)} links)")
        return
    for label, l in c["links"].items():
        cap = at_year(l["capacity_MW"], m.year)
        if not cap:
            continue
        r = ic.loc[l["csv_name"]]
        bus, _ = m.nearest_bus(r.jordan_lat, r.jordan_lon)
        nb = f"{label} market"
        n.add("Bus", nb, x=r.jordan_lon, y=r.jordan_lat, carrier="AC")
        # The neighbour: one price for buying and selling (ASSUMPTION).
        # p > 0 = neighbour supplies Jordan, p < 0 = Jordan sells to it.
        n.add("Generator", f"{label} market", bus=nb, carrier="interconnector",
              p_nom=cap, marginal_cost=l["price"],
              p_max_pu=0.0 if l["direction"] == "export" else 1.0,
              p_min_pu=0.0 if l["direction"] == "import" else -1.0)
        n.add("Link", f"interconnector {label}", bus0=bus, bus1=nb, carrier="interconnector",
              p_nom=cap, p_min_pu=-1.0, efficiency=1.0)
        m.note(f"Interconnector {label}: {cap:,.0f} MW at {bus}, {l['price']} EUR/MWh, "
               f"{l['direction']}")


def add_hydrogen(m):
    c = m.cfg["hydrogen"]
    if not c.get("enabled"):
        return
    n = m.n
    kt = at_year(c["production_kt"], m.year)
    hours = HOURS_PER_YEAR
    h2_mw = kt * 1e3 * H2_LHV_MWh_per_t / hours
    s, ws = c["hub_site"], c["wind_site"]
    grid_bus, _ = m.nearest_bus(s["lat"], s["lon"])
    wind_bus, _ = m.nearest_bus(ws["lat"], ws["lon"])
    for car in ["H2", "electrolysis", "H2 export"]:
        m.carrier(car)
    n.add("Bus", "Aqaba H2 hub", x=s["lon"], y=s["lat"], carrier="AC")
    n.add("Bus", "Aqaba H2", x=s["lon"], y=s["lat"], carrier="H2")
    # The hub's own solar and wind (no potential limit: ASSUMPTION, desert land).
    n.add("Generator", "Aqaba H2 hub solar", bus="Aqaba H2 hub", carrier="solar",
          p_nom_extendable=True, p_max_pu=m.profile_like(grid_bus, "solar"),
          capital_cost=m.cost(m.cfg["extendable"]["solar_cost_technology"], "capital_cost"),
          marginal_cost=m.cost("solar", "marginal_cost"))
    n.add("Generator", "Aqaba H2 hub onwind", bus="Aqaba H2 hub", carrier="onwind",
          p_nom_extendable=True, p_max_pu=m.profile_like(wind_bus, "onwind"),
          capital_cost=m.cost("onwind", "capital_cost"),
          marginal_cost=m.cost("onwind", "marginal_cost"))
    n.add("Link", "Aqaba electrolysis", bus0="Aqaba H2 hub", bus1="Aqaba H2",
          carrier="electrolysis", p_nom_extendable=True,
          efficiency=m.cost("electrolysis", "efficiency"),
          capital_cost=m.cost("electrolysis", "capital_cost"))
    n.add("Store", "Aqaba H2 tank", bus="Aqaba H2", carrier="H2", e_nom_extendable=True,
          e_cyclic=True, capital_cost=m.cost("hydrogen storage tank", "capital_cost"))
    n.add("Load", "Aqaba H2 export", bus="Aqaba H2", carrier="H2 export",
          p_set=pd.Series(h2_mw, index=n.snapshots))
    grid_max = c.get("grid_link_max_MW", 0) or 0
    if grid_max > 0:
        d = max(km(s["lat"], s["lon"], n.buses.at[grid_bus, "y"], n.buses.at[grid_bus, "x"]), 10)
        # Two-way: the hub may buy from the grid and sell its surplus solar and
        # wind to it. Over the year it must sell at least as much as it buys
        # (constraint "h2_hub_net_zero"), so every MWh it takes is replaced by
        # ADDITIONAL renewables of its own (annual matching with additionality,
        # ASSUMPTION; EU rules ask for hourly matching from 2030).
        n.add("Link", "Aqaba H2 hub grid connection", bus0=grid_bus, bus1="Aqaba H2 hub",
              carrier="AC", p_nom_extendable=True, p_nom_max=grid_max, p_min_pu=-1.0,
              capital_cost=m.cost("HVAC overhead", "capital_cost") * d)
        m.grid_to_h2_links.append("Aqaba H2 hub grid connection")
    m.note(f"Hydrogen: {kt:,.0f} kt/yr ({h2_mw:,.0f} MW H2 flat, about "
           f"{h2_mw * hours / m.cost('electrolysis', 'efficiency') / 1e6:.0f} TWh of power); "
           f"grid connection up to {grid_max:,.0f} MW")


def add_load_shedding(m):
    n = m.n
    voll = m.cfg["solving"]["load_shedding_cost"]
    m.carrier("load shedding")
    buses = [b for b in n.buses.index if b in m.grid_buses or b == "Aqaba H2"]
    # Sized to the largest load at each bus (not 1e5 MW), which keeps the
    # numbers in the solver in a sensible range.
    peak = n.loads_t.p_set.T.groupby(n.loads.bus).sum().T.max().clip(lower=0)
    p_nom = peak.reindex(buses).fillna(0).mul(1.2).add(10).round()
    n.add("Generator", buses, suffix=" load shedding", bus=buses, carrier="load shedding",
          p_nom=p_nom.values, marginal_cost=voll)


def policy_constraints(m):
    """Extra constraints (PyPSA extra_functionality, written with Linopy).

    1. Renewables share (JESS target, on JESS's basis): grid solar and wind plus
       distribution-level solar must reach the target share of grid demand plus
       distribution-level solar. Grid power used for hydrogen is added to demand.
    2. Stability limit: at every time step, grid solar and wind may supply at
       most this share of demand (plus storage charging and grid power used for
       hydrogen), like Ireland's SNSP limit.
    3. Build cap: new solar + wind (optimised, on the grid) <= rate x years.
    """
    n, pol, year = m.n, m.cfg["policy"], m.year
    g = n.generators
    w = n.snapshot_weightings.generators
    re_gens = g.index[g.carrier.isin(RE_CARRIERS) & g.bus.isin(m.grid_buses)].tolist()
    new_re = g.index[g.carrier.isin(RE_CARRIERS) & g.bus.isin(m.grid_buses)
                     & g.p_nom_extendable].tolist()
    gross_t = n.loads_t.p_set[m.domestic_loads].sum(axis=1)
    roof_t = dsol.output(n)                    # fixed distribution solar, MW
    demand_t = gross_t - roof_t                # what the grid supplies
    demand_mwh = float((demand_t * w).sum())
    dist_mwh = float((roof_t * w).sum())
    ds_cfg = m.cfg.get("distribution_solar", {})
    snsp_gross = bool(ds_cfg.get("enabled") and ds_cfg.get("in_stability_limit", True))
    if not ds_cfg.get("enabled") and ds_cfg.get("energy_GWh_2024"):
        # v0.1 method: distribution solar only as energy in the renewables share.
        growth = at_year(m.cfg["demand"]["growth_index"][m.cfg["demand"]["path"]], year)
        dist_mwh = ds_cfg["energy_GWh_2024"] * 1e3 * growth * w.sum() / HOURS_PER_YEAR

    info = {"dist_mwh": dist_mwh, "snsp_gross": snsp_gross}
    share = at_year(pol.get("re_share_min"), year)
    if share:
        info["share"] = share
        info["dist_mwh"] = dist_mwh
        grid_needed = share * (demand_mwh + dist_mwh) - dist_mwh
        m.note(f"Renewables share minimum: {share:.0%} on JESS's basis (incl. "
               f"{dist_mwh / 1e6:.1f} TWh distribution solar) = "
               f"{grid_needed / demand_mwh:.0%} of grid demand from grid solar and wind")
    snsp = at_year(pol.get("max_instant_vre_share"), year)
    if snsp:
        info["snsp"] = snsp
        m.note(f"Stability limit: solar + wind at most {snsp:.0%} of demand at any time")
    cap = None
    rate = m.cfg["extendable"].get("max_new_re_MW_per_year")
    if rate:
        cap = rate * (year - 2024)
        info["build_cap"] = cap
        m.note(f"Build cap: at most {cap:,.0f} MW of new grid solar + wind by {year} "
               f"({rate:,.0f} MW/yr from 2025)")
    if not (share or snsp or cap):
        return None, info

    su_charge = n.storage_units.index.tolist()

    def other_dim(var):
        return [d for d in var.dims if d != "snapshot"][0]   # "Generator" or "name"

    def extra(n, snapshots):
        model = n.model
        weights = xr.DataArray(w.loc[snapshots].values, coords={"snapshot": snapshots},
                               dims="snapshot")
        p = model["Generator-p"]
        re_p = p.sel({other_dim(p): re_gens}).sum(other_dim(p))
        h2 = None
        if m.grid_to_h2_links:
            lp = model["Link-p"]
            h2 = lp.sel({other_dim(lp): m.grid_to_h2_links}).sum(other_dim(lp))
        if share:
            lhs = (re_p * weights).sum()
            rhs = share * (demand_mwh + dist_mwh) - dist_mwh
            # Safety net: if the target cannot be met (for example because of
            # the build cap), the shortfall is allowed at a high penalty and
            # reported, instead of the whole solve failing.
            short = model.add_variables(lower=0, name="re_share_shortfall")
            model.objective = model.objective + pol.get("re_shortfall_penalty", 1000) * 1e3 * short
            # In GWh (divided by 1,000) so the numbers stay well scaled.
            model.add_constraints(lhs / 1e3 + short >= rhs / 1e3, name="re_share_min")
        if snsp:
            if snsp_gross:
                # All solar + wind, incl. fixed distribution solar, at most
                # snsp x gross demand. Clipped at 0: where distribution solar
                # alone exceeds the limit, grid solar + wind must be 0.
                rhs = (snsp * gross_t - roof_t).loc[snapshots].clip(lower=0)
            else:
                rhs = snsp * demand_t.loc[snapshots]
            limit = xr.DataArray(rhs.values, coords={"snapshot": snapshots}, dims="snapshot")
            lhs = re_p
            if su_charge:
                ps = model["StorageUnit-p_store"]
                lhs = lhs - snsp * ps.sel({other_dim(ps): su_charge}).sum(other_dim(ps))
            if h2 is not None:
                # Power the hub takes is treated as absorbing solar + wind;
                # power it sends to the grid counts as solar + wind.
                lhs = lhs - h2
            model.add_constraints(lhs <= limit, name="max_instant_vre_share")
        if h2 is not None:
            # The hub sells at least as much to the grid as it buys, over the year.
            model.add_constraints((h2 * weights).sum() / 1e3 <= 0, name="h2_hub_net_zero")
        if cap is not None and new_re:
            pn = model["Generator-p_nom"]
            d = other_dim(pn)
            model.add_constraints(pn.sel({d: new_re}).sum() <= cap, name="re_build_cap")

    return extra, info


def summarise(m, info):
    n = m.n
    g = n.generators
    w = n.snapshot_weightings.generators
    grid = g.bus.isin(m.grid_buses)
    rows = []
    for carrier in sorted(g.carrier.unique()):
        for where, sel in [("grid", grid), ("H2 hub", ~grid & (g.bus == "Aqaba H2 hub"))]:
            idx = g.index[sel & (g.carrier == carrier)]
            if len(idx) == 0:
                continue
            p_nom = g.loc[idx, "p_nom_opt"].sum()
            new = g.loc[idx, "p_nom_opt"].where(g.loc[idx, "p_nom_extendable"], 0).sum()
            energy = (n.generators_t.p[idx].mul(w, axis=0)).sum().sum() / 1e3
            if carrier == "load shedding":
                p_nom = new = np.nan   # a safety net, not real capacity
            rows.append(dict(kind="generator", carrier=carrier, where=where,
                             capacity_MW=p_nom, new_MW=new, energy_GWh=energy))
    su = n.storage_units
    for carrier in su.carrier.unique():
        idx = su.index[su.carrier == carrier]
        rows.append(dict(kind="storage", carrier=carrier, where="grid",
                         capacity_MW=su.loc[idx, "p_nom_opt"].sum(),
                         new_MW=su.loc[idx, "p_nom_opt"].where(su.loc[idx, "p_nom_extendable"], 0).sum(),
                         energy_GWh=(n.storage_units_t.p[idx].clip(lower=0).mul(w, axis=0)).sum().sum() / 1e3))
    for name in n.links.index[n.links.carrier == "electrolysis"]:
        rows.append(dict(kind="link", carrier="electrolysis", where="H2 hub",
                         capacity_MW=n.links.at[name, "p_nom_opt"],
                         new_MW=n.links.at[name, "p_nom_opt"],
                         energy_GWh=(n.links_t.p0[name] * w).sum() / 1e3))
    df = pd.DataFrame(rows)

    re_e = df[(df.kind == "generator") & df.carrier.isin(RE_CARRIERS) & (df["where"] == "grid")].energy_GWh.sum()
    roof_t = dsol.output(n)
    gross_t = n.loads_t.p_set[m.domestic_loads].sum(axis=1)
    dom = float(((gross_t - roof_t) * w).sum()) / 1e3   # grid demand
    shed = df[df.carrier == "load shedding"].energy_GWh.sum()
    co2 = 0.0
    if "co2_emissions" in n.carriers:
        for _, r in df[df.kind == "generator"].iterrows():
            eff = g[g.carrier == r.carrier].efficiency.mean()
            co2 += r.energy_GWh * 1e3 * n.carriers.co2_emissions.get(r.carrier, 0) / eff
    lines_added = (n.lines.s_nom_opt - n.lines.s_nom).mul(n.lines.length).sum() / 1e3
    re_grid = g.index[g.carrier.isin(RE_CARRIERS) & grid]

    def curtailment(idx):
        avail = n.generators_t.p_max_pu[idx].mul(g.loc[idx, "p_nom_opt"])
        return (avail - n.generators_t.p[idx]).clip(lower=0).mul(w, axis=0).sum().sum() / 1e3

    curtail = curtailment(re_grid)
    # Same basis as the stability limit: demand + storage charging + grid power for H2.
    charging = n.storage_units_t.p_store.sum(axis=1) if not n.storage_units.empty else 0
    h2_grid_t = n.links_t.p0[m.grid_to_h2_links].sum(axis=1) if m.grid_to_h2_links else 0
    re_t = n.generators_t.p[re_grid].sum(axis=1) - h2_grid_t
    if info.get("snsp_gross"):
        inst = ((re_t + roof_t) / (gross_t + charging)).max()
    else:
        inst = (re_t / (gross_t - roof_t + charging)).max()
    # Gross power the hub bought from the grid; its net exchange is <= 0.
    h2_grid = float((np.clip(h2_grid_t, 0, None) * w).sum()) / 1e3 if m.grid_to_h2_links else 0.0
    h2_net = float((h2_grid_t * w).sum()) / 1e3 if m.grid_to_h2_links else 0.0
    dist = info.get("dist_mwh", 0) / 1e3
    new_re = g.loc[re_grid].query("p_nom_extendable").p_nom_opt.sum()
    shortfall = 0.0
    if getattr(n, "model", None) is not None and "re_share_shortfall" in n.model.variables:
        shortfall = float(n.model["re_share_shortfall"].solution)

    # Trade: fixed flows (loads, + = export) or links to neighbour markets.
    ic_loads = n.loads.index[n.loads.carrier == "interconnector"]
    net_export = float((n.loads_t.p_set[ic_loads].sum(axis=1) * w).sum()) / 1e3
    markets = g.index[g.carrier == "interconnector"]
    trade_income = 0.0
    if len(markets):
        # market p > 0 = Jordan imports, p < 0 = Jordan exports
        flows = n.generators_t.p[markets].mul(w, axis=0)
        net_export = -float(flows.sum().sum()) / 1e3
        trade_income = -float((flows * g.loc[markets, "marginal_cost"]).sum().sum()) / 1e6
        for mk in markets:
            rows.append(dict(kind="trade", carrier="interconnector", where=mk.replace(" market", ""),
                             capacity_MW=g.at[mk, "p_nom"], new_MW=0.0,
                             energy_GWh=float(flows[mk].sum()) / 1e3))
        df = pd.DataFrame(rows)

    hub_re = g.index[g.carrier.isin(RE_CARRIERS) & (g.bus == "Aqaba H2 hub")]
    h2_out = 0.0
    if "Aqaba H2 export" in n.loads.index:
        h2_out = float((n.loads_t.p_set["Aqaba H2 export"] * w).sum()) / H2_LHV_MWh_per_t / 1e3

    cost = (n.objective - shortfall * 1e3 * m.cfg["policy"].get("re_shortfall_penalty", 1000)) / 1e6 \
        if m.objective_override is None else m.objective_override
    # Load shedding is priced at the value of lost load (100,000 EUR/MWh), so a
    # little shedding dominates the cost: report it apart.
    shed_idx = g.index[g.carrier == "load shedding"]
    shed_cost = float((n.generators_t.p[shed_idx].mul(w, axis=0)
                       * g.loc[shed_idx, "marginal_cost"]).sum().sum()) / 1e6
    # Dispatch mode: the plan's new plants are fixed, so their investment is not
    # in the objective. Add it (annualised, same cost data) to compare with the
    # expansion runs, whose objective includes what they build.
    plan_capex = 0.0
    if m.cfg.get("mode") == "dispatch":
        new_g = g.index[g.index.str.endswith(" new") & (g.p_nom > 0)]
        plan_capex = float((g.loc[new_g, "p_nom"] * g.loc[new_g, "capital_cost"]).sum())
        su = n.storage_units
        bat = su.index[(su.carrier == "battery") & (su.p_nom > 0)]
        plan_capex += float((su.loc[bat, "p_nom"] * su.loc[bat, "capital_cost"]).sum())
        plan_capex /= 1e6
    totals = {
        "system cost (million EUR/yr)": cost,
        "net trade income (million EUR/yr)": trade_income,
        "system cost excluding trade (million EUR/yr)": cost + trade_income,
        "load shedding cost (million EUR/yr)": shed_cost,
        "plan's new capacity, annualised (million EUR/yr)": plan_capex,
        # Comparable across modes: excludes trade income and load shedding,
        # includes the plan's new capacity in dispatch mode.
        "system cost, comparable (million EUR/yr)": cost + trade_income - shed_cost + plan_capex,
        "grid demand (GWh)": dom,
        "distribution solar (GWh)": dist,
        # Hub exchange is net zero or net export; its surplus sold to the grid is
        # not counted as grid renewables (conservative).
        "renewables share, JESS basis (%)": 100 * (re_e + dist) / (dom + dist),
        "renewables share minimum, JESS basis (%)": 100 * info.get("share", 0),
        "renewables target shortfall (GWh)": shortfall if m.shortfall_override is None
        else m.shortfall_override,
        "renewables share of grid demand (%)": 100 * re_e / dom,
        "highest solar+wind share in a time step (%)": 100 * inst,
        # basis of the line above: gross demand incl. distribution solar (v0.2) or grid only (v0.1)
        "stability limit (%)": 100 * info.get("snsp", 0),
        "new grid solar + wind (MW)": new_re,
        "build cap (MW)": info.get("build_cap", 0),
        "curtailment (GWh)": curtail,
        "net exports (GWh)": net_export,
        "grid power bought by H2 hub (GWh)": h2_grid,
        "H2 hub net exchange with grid (GWh, - = sells)": h2_net,
        "hydrogen output (kt)": h2_out,
        "H2 hub curtailment (GWh)": curtailment(hub_re) if len(hub_re) else 0.0,
        "load shedding (GWh)": shed,
        "CO2 (Mt/yr)": co2 / 1e6,
        "lines added (GW·km)": lines_added,
    }
    return df, totals


def dispatch_settings(cfg):
    """Dispatch mode (PyPSA-GB style): the fleet comes from a plan, so the
    rules that steer investment are switched off. The stability limit,
    reserve and load shedding stay, so the plan's weak points show up."""
    if cfg.get("mode", "expansion") != "dispatch":
        return cfg
    if cfg.get("hydrogen", {}).get("enabled"):
        raise SystemExit("Dispatch mode does not cover the hydrogen hub yet; use an expansion scenario.")
    if not cfg.get("plan"):
        raise SystemExit("Dispatch mode needs `plan:` (a plan name in data/jordan/planned_fleet.csv).")
    cfg["policy"]["re_share_min"] = None          # an outcome, not a rule
    cfg["extendable"]["max_new_re_MW_per_year"] = None
    cfg.setdefault("fleet", {})["include_pipeline"] = False   # the plan defines the fleet
    return cfg


def _spread(total, names, weights, caps):
    """Split `total` MW over `names` by `weights`, without exceeding `caps`."""
    alloc = pd.Series(0.0, index=names)
    left, free = total, pd.Series(True, index=names)
    for _ in range(len(names) + 1):
        if left <= 1e-6 or not free.any():
            break
        w = weights[free]
        w = w / w.sum() if w.sum() > 0 else pd.Series(1.0 / free.sum(), index=w.index)
        add = (w * left).clip(upper=(caps - alloc)[free])
        alloc[add.index] += add
        left = total - alloc.sum()
        free = (caps - alloc) > 1e-6
    return alloc, left


def apply_plan(m):
    """Fix every capacity to the plan in data/jordan/planned_fleet.csv (dispatch mode).

    Carrier totals (MW) from the plan; what exists after retirements is kept,
    and the rest is added:
      solar   plan total minus distribution solar (the plan counts all PV),
              spread over buses in proportion to today's grid solar there
      onwind  likewise, in proportion to today's wind
      gas     new CCGT at today's gas buses, in proportion to today's gas there
      battery split equally over the battery zones (4 h)
    ASSUMPTION: new plants go where today's plants of the same kind are; the
    plan does not say where. If existing capacity is above the plan, it is kept.
    Everything else that could be built is fixed at 0.
    """
    n, g = m.n, m.n.generators
    plan = pd.read_csv(DATA / "planned_fleet.csv")
    p = plan[(plan.plan == m.cfg["plan"]) & (plan.year == m.year)]
    if p.empty:
        have = sorted(plan.loc[plan.plan == m.cfg["plan"], "year"].unique())
        raise SystemExit(f"No '{m.cfg['plan']}' values for {m.year} in planned_fleet.csv (years: {have})")
    target = p.groupby("model_carrier").capacity_MW.sum()
    grid = g.bus.isin(m.grid_buses)
    report = []
    groups = {"solar": (["solar"], "solar"), "onwind": (["onwind"], "onwind"),
              "gas": (["CCGT", "OCGT"], "CCGT"), "lignite": (["lignite"], "lignite")}
    for key, (carriers, new_carrier) in groups.items():
        if key not in target:
            continue
        fixed = g[g.carrier.isin(carriers) & ~g.p_nom_extendable & grid]
        have = fixed.p_nom.sum()
        if key == "solar":
            have += g.loc[g.carrier == dsol.CARRIER, "p_nom"].sum()
        need = target[key] - have
        new = g[(g.carrier == new_carrier) & g.p_nom_extendable & grid]
        added = 0.0
        if need > 0 and len(new):
            weights = new.bus.map(fixed.groupby("bus").p_nom.sum()).fillna(0)
            caps = new.p_nom_max.replace(np.inf, 1e9).fillna(1e9)
            alloc, left = _spread(need, new.index, weights, caps)
            n.generators.loc[alloc.index, "p_nom"] = alloc
            added = alloc.sum()
            if left > 1:
                m.note(f"WARNING plan: {left:,.0f} MW of {key} did not fit the site limits")
        report.append(f"{key} {target[key]:,.0f} MW (existing {have:,.0f}, added {added:,.0f})")
    su = n.storage_units
    bat = su.index[(su.carrier == "battery") & su.p_nom_extendable]
    if "battery" in target and len(bat):
        n.storage_units.loc[bat, "p_nom"] = target["battery"] / len(bat)
        report.append(f"battery {target['battery']:,.0f} MW")
    if "PHS" in target:
        phs = su.loc[su.carrier == "PHS", "p_nom"].sum()
        if abs(phs - target["PHS"]) > 1:
            m.note(f"WARNING plan: pumped hydro {target['PHS']:,.0f} MW in the plan, {phs:,.0f} MW in the model")
    n.generators.loc[n.generators.p_nom_extendable, "p_nom_extendable"] = False
    n.storage_units.loc[n.storage_units.p_nom_extendable, "p_nom_extendable"] = False
    if m.cfg.get("dispatch_lines", "fixed") != "optimise":
        n.lines.loc[n.lines.s_nom_extendable, "s_nom_extendable"] = False
    n.links.loc[n.links.p_nom_extendable, "p_nom_extendable"] = False
    m.note(f"Dispatch mode, plan '{m.cfg['plan']}' {m.year}: " + "; ".join(report))


def build_model(n, cfg, year, costs):
    """Apply every scenario step to base network `n`. Returns (model, extra_functionality, info)."""
    cfg = dispatch_settings(cfg)
    m = Model(n, cfg, year, costs)
    set_lines(m)
    scale_demand(m)
    add_distribution_solar(m)
    add_water_conveyance(m)
    update_fleet(m)
    set_operations(m)
    add_extendable_generators(m)
    add_storage(m)
    add_interconnectors(m)
    add_hydrogen(m)
    if cfg.get("mode", "expansion") == "dispatch":
        apply_plan(m)
    add_load_shedding(m)
    extra, info = policy_constraints(m)
    if getattr(m, "reserve_per_mw", 0):
        policy = extra

        def extra(n, snapshots):
            if policy is not None:
                policy(n, snapshots)
            info["reserve_MW_fixed_part"] = ops.add_reserve_constraint(
                n, snapshots, ops.committed_providers(n), m.reserve_per_mw,
                grid_buses=m.grid_buses, flexible=True)
    return m, extra, info


def parse_args():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("scenario", help="file name in config/scenarios/ without .yaml")
    p.add_argument("year", type=int)
    p.add_argument("--pypsa-earth", default="~/Developer/pypsa-earth")
    p.add_argument("--run", default="JO")
    p.add_argument("--network", default=None, help="base network name; default from config")
    p.add_argument("--out", default="results/scenarios")
    p.add_argument("--dry-run", action="store_true", help="build the network but do not solve")
    p.add_argument("--summarise-only", action="store_true",
                   help="recompute the summary from the saved <year>.nc, without solving")
    p.add_argument("--quick", type=int, default=None, metavar="N",
                   help="TEST ONLY: use just the first N time steps (results not meaningful)")
    return p.parse_args()


def main():
    a = parse_args()
    pe = Path(a.pypsa_earth).expanduser()
    cfg = load_scenario(a.scenario)
    a.network = a.network or network_name()

    cost_file = pe / "resources" / a.run / f"costs_{a.year}_elec.csv"
    if not cost_file.exists() and cfg.get("mode") == "dispatch":
        # Plan years such as 2035 may have no costs file; dispatch only needs
        # fuel and running costs, so the nearest year is close enough (ASSUMPTION).
        near = sorted(pe.glob(f"resources/{a.run}/costs_20[0-9][0-9]_elec.csv"),
                      key=lambda f: abs(int(f.stem.split("_")[1]) - a.year))
        if near:
            cost_file = near[0]
            print(f"Costs: no costs_{a.year}_elec.csv; using {cost_file.name} (dispatch mode)")
    if not cost_file.exists():
        raise SystemExit(
            f"Missing {cost_file}.\nMake it in the pypsa-earth folder with:\n"
            f"  snakemake -j1 resources/{a.run}/costs_{a.year}_elec.csv")
    costs = pd.read_csv(cost_file, index_col=0)

    if a.summarise_only:
        out = Path(a.out) / a.scenario
        n = pypsa.Network(out / f"{a.year}.nc")
        m = Model.from_solved(n, cfg, a.year, costs)
        _, info = policy_constraints(m)
        old = pd.read_csv(out / f"{a.year}_totals.csv", index_col=0)["value"]
        m.objective_override = float(old["system cost (million EUR/yr)"])
        m.shortfall_override = float(old.get("renewables target shortfall (GWh)", 0))
        df, totals = summarise(m, info)
        save_and_print(n, df, totals, out, a, save_network=False)
        return

    n = pypsa.Network(pe / "networks" / a.run / f"{a.network}.nc")
    if a.quick:
        n.set_snapshots(n.snapshots[:a.quick])
        a.out = str(Path(a.out) / "quick-test")
    print(f"\n=== {a.scenario} {a.year}: {cfg.get('description', '')} ===")
    m, extra, info = build_model(n, cfg, a.year, costs)

    out = Path(a.out) / a.scenario
    out.mkdir(parents=True, exist_ok=True)
    if a.dry_run:
        print("\nDry run: network built, not solved.")
        return

    s = cfg["solving"]
    status, condition = n.optimize(solver_name=s["solver"], solver_options=s["solver_options"],
                                   extra_functionality=extra, **getattr(m, "optimize_kwargs", {}))
    if status != "ok":
        raise SystemExit(f"Solve failed ({status}, {condition}); nothing saved.")

    df, totals = summarise(m, info)
    save_and_print(n, df, totals, out, a, save_network=True)


def save_and_print(n, df, totals, out, a, save_network):
    if save_network:
        n.meta = {**(n.meta or {}), "pypsa_jo_scenario": a.scenario, "pypsa_jo_year": a.year}
        n.export_to_netcdf(out / f"{a.year}.nc")
    df.to_csv(out / f"{a.year}_summary.csv", index=False)
    pd.Series(totals).to_csv(out / f"{a.year}_totals.csv", header=["value"])
    pd.set_option("display.width", 120)
    print("\n" + df.round(1).to_string(index=False))
    print()
    for k, v in totals.items():
        print(f"  {k:45s} {v:12,.1f}")
    print(f"\nSaved {out}/{a.year}_summary.csv, {a.year}_totals.csv"
          + (f", {a.year}.nc" if save_network else ""))


if __name__ == "__main__":
    main()
