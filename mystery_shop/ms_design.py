"""
ADNOC car care mystery shop - study design (sample size, stratified site plan, 3-week schedule)
v1 - 27 Nov 2026. Companion to adnoc_carcare_model.py v3.
Run: python3 ms_design.py  -> prints sample-size tables, writes site_plan.csv
Every number is tagged [PUBLIC: source] or [ASSUMPTION: value, range, rationale].
"""
import math, datetime as dt
import numpy as np
import pandas as pd
from scipy import stats

Z90 = stats.norm.ppf(0.95)          # two-sided 90% confidence -> 1.645
E = 5.0                             # target half-width, minutes (user requirement)
SIGMA = {"low": 8, "base": 10, "high": 15}
# [ASSUMPTION: SD of lube job time 10 min, range 8-15. Rationale: model job time 30 min
#  (range 25-40) -> CV ~33%; quick-lube jobs are right-skewed (add-ons, queue for a pit)]
ICC = {"low": 0.10, "base": 0.20, "high": 0.30}
# [ASSUMPTION: intra-site correlation of job times 0.2 (0.1-0.3): jobs at one site share crew,
#  layout and staffing, so 3 jobs at one site carry less information than 3 jobs at 3 sites]
JOBS_PER_VISIT = 3                  # [ASSUMPTION: 3 observed bay jobs per visit, 2-4; 30-45 min dwell]

def n_srs(sigma, e=E, z=Z90):
    return math.ceil((z * sigma / e) ** 2)

def deff(m, icc):
    return 1 + (m - 1) * icc

print("=== 1. Sample size for +/-5 min on lube job time at 90% confidence ===")
print(f"z = {Z90:.3f}; formula n = (z*sigma/E)^2; clustered: n_jobs = n * DEFF, DEFF = 1+(m-1)*ICC, m = {JOBS_PER_VISIT}")
rows = []
for k, s in SIGMA.items():
    n0 = n_srs(s)
    for kk, r in ICC.items():
        d = deff(JOBS_PER_VISIT, r)
        nj = math.ceil(n0 * d)
        rows.append(dict(sigma=s, icc=r, n_independent_jobs=n0, deff=round(d, 2),
                         n_jobs_clustered=nj, visits_needed=math.ceil(nj / JOBS_PER_VISIT)))
ss = pd.DataFrame(rows)
print(ss.to_string(index=False))
base = ss[(ss.sigma == 10) & (ss.icc == 0.2)].iloc[0]
print(f"Base case: {base.n_independent_jobs} independent jobs -> {base.n_jobs_clustered} observed jobs "
      f"= {base.visits_needed} site visits per brand estimate\n")

print("=== 2. Precision actually achieved with the planned sample (base sigma 10, ICC 0.2) ===")
plan_n = {"ADNOC": 25, "ENOC AutoPro": 8, "Emarat Lube Express": 5}
prec = []
for b, v in plan_n.items():
    jobs = v * JOBS_PER_VISIT
    neff = jobs / deff(JOBS_PER_VISIT, 0.2)
    hw = {k: Z90 * s / math.sqrt(neff) for k, s in SIGMA.items()}
    prec.append(dict(brand=b, visits=v, jobs=jobs, n_effective=round(neff, 1),
                     halfwidth_low=round(hw["low"], 1), halfwidth_base=round(hw["base"], 1),
                     halfwidth_high=round(hw["high"], 1)))
prec = pd.DataFrame(prec)
print(prec.to_string(index=False))

# detectable difference ADNOC vs AutoPro (two-sided alpha 0.10, power 80%)
z_b = stats.norm.ppf(0.80)
for comp, n2 in [("AutoPro", 8), ("Emarat", 5)]:
    n1e = 25 * JOBS_PER_VISIT / deff(JOBS_PER_VISIT, .2); n2e = n2 * JOBS_PER_VISIT / deff(JOBS_PER_VISIT, .2)
    mdd = (Z90 + z_b) * 10 * math.sqrt(1 / n1e + 1 / n2e)
    print(f"Minimum detectable job-time difference ADNOC vs {comp}: {mdd:.1f} min (alpha .10, power .80)")

# proportions (Y/N items) - per-visit, no clustering
for b, v in plan_n.items():
    print(f"{b}: a Y/N rate near 50% is known to +/-{Z90*math.sqrt(.25/v)*100:.0f} pp (90% CI)")
print()

# ================================================================ 3. STRATIFIED SITE PLAN
# Allocation [ASSUMPTION]: ADNOC weighted to its Abu Dhabi-heavy network with >=3 visits per
# emirate stratum so each stratum can be estimated; benchmarks placed where those brands operate
# [PUBLIC: AutoPro in Dubai, Sharjah, RAK (+Abu Dhabi entry) - dubizzle/DubiCars; Emarat across the
#  northern emirates - emarat.ae]. Named sites come from public press releases; "LOCATOR" rows are
# drawn at random from the public station locator (P4) with seed 2026 inside the stratum.
S = []
def add(brand, emirate, fmt, site, src, n=1):
    for _ in range(n):
        S.append(dict(brand=brand, emirate=emirate, format=fmt, site=site, site_source=src))

# ADNOC - 25
add("ADNOC", "Abu Dhabi", "The Hub", "The Hub by ADNOC - Shawamekh", "PUBLIC: WAM/Gulf Business, 21-24 Nov 2025")
add("ADNOC", "Abu Dhabi", "The Hub", "The Hub by ADNOC - Saadiyat Island", "PUBLIC: Aletihad, 10 Feb 2026 (LuLu Daily)")
add("ADNOC", "Abu Dhabi", "The Hub", "The Hub by ADNOC - EV Megahub (commuter Hub)", "PUBLIC: WAM, 12 Jan 2026")
add("ADNOC", "Abu Dhabi", "Autoserv", "Autoserv Sea Palace (Al Masaood-operated, VIC)", "PUBLIC: ADNOC Dist release 2018")
add("ADNOC", "Abu Dhabi", "Autoserv", "Autoserv Rabdan station, Al Mushrif", "PUBLIC: ADNOC Dist / Zawya, Dec 2016")
add("ADNOC", "Abu Dhabi", "Autoserv", "Autoserv Khalifa Park or Yas Island (pick one open)", "PUBLIC: Zawya, Dec 2016")
add("ADNOC", "Abu Dhabi", "Standard", "LOCATOR draw - Abu Dhabi island", "P4 station locator", 2)
add("ADNOC", "Abu Dhabi", "Standard", "LOCATOR draw - Abu Dhabi mainland (Khalifa City/MBZ/Shakhbout)", "P4 station locator")
add("ADNOC", "Al Ain", "Autoserv", "Autoserv / car care near Al Bateen VIC", "PUBLIC: ADNOC Dist release (Al Bateen VIC)")
add("ADNOC", "Al Ain", "Standard", "LOCATOR draw - Al Ain", "P4 station locator", 2)
add("ADNOC", "Al Ain", "The Hub", "The Hub by ADNOC in Al Ain if listed, else LOCATOR draw", "P4 station locator")
add("ADNOC", "Dubai", "Standard", "LOCATOR draw - Dubai (paired with AutoPro/Emarat catchments)", "P4 station locator", 5)
add("ADNOC", "Sharjah", "Standard", "LOCATOR draw - Sharjah (paired with Maliha Rd / Muwafjah)", "P4 station locator", 4)
add("ADNOC", "Northern Emirates", "Standard", "LOCATOR draw - Ajman", "P4 station locator")
add("ADNOC", "Northern Emirates", "Standard", "LOCATOR draw - Ras Al Khaimah", "P4 station locator")
add("ADNOC", "Northern Emirates", "Standard", "LOCATOR draw - Fujairah / Umm Al Quwain", "P4 station locator")
# ENOC AutoPro - 8
add("ENOC AutoPro", "Dubai", "AutoPro", "AutoPro Jumeirah Rd (opp. Sunset Mall)", "PUBLIC: dubizzle AutoPro guide")
add("ENOC AutoPro", "Dubai", "AutoPro", "AutoPro beside Al Khail Mall", "PUBLIC: dubizzle AutoPro guide")
add("ENOC AutoPro", "Dubai", "AutoPro", "AutoPro Al Mizhar 1 (Aswaq)", "PUBLIC: dubizzle AutoPro guide")
add("ENOC AutoPro", "Dubai", "AutoPro", "AutoPro Al Khawaneej (50th site)", "PUBLIC: Dubai Media Office, Jun 2023")
add("ENOC AutoPro", "Dubai", "AutoPro", "AutoPro Dubai Academic City", "PUBLIC: dubizzle AutoPro guide")
add("ENOC AutoPro", "Sharjah", "AutoPro", "AutoPro Maliha Road", "PUBLIC: Michelin dealer locator")
add("ENOC AutoPro", "Sharjah", "AutoPro", "AutoPro Saja'a Industrial Area", "PUBLIC: Michelin dealer locator")
add("ENOC AutoPro", "Northern Emirates", "AutoPro", "AutoPro Ras Al Khaimah (pick from AutoPro locator)", "PUBLIC: dubizzle (RAK presence)")
# Emarat Lube Express - 5
add("Emarat Lube Express", "Dubai", "Lube Express", "Emarat Al Buhaira, Barsha South (EVS bay)", "PUBLIC: Emarat release, 4 Nov 2025")
add("Emarat Lube Express", "Dubai", "Lube Express", "Emarat Nahrawan", "PUBLIC: Gulf News, Nov 2025 (EVS rollout)")
add("Emarat Lube Express", "Sharjah", "Lube Express", "Emarat Muwafjah", "PUBLIC: Gulf News, Nov 2025 (EVS rollout)")
add("Emarat Lube Express", "Northern Emirates", "Lube Express", "Emarat Ajman (pick from Emarat locator)", "emarat.ae locator")
add("Emarat Lube Express", "Northern Emirates", "Lube Express", "Emarat Fujairah (pick from Emarat locator)", "emarat.ae locator")
plan = pd.DataFrame(S)
assert (plan.brand.value_counts() == pd.Series({"ADNOC": 25, "ENOC AutoPro": 8, "Emarat Lube Express": 5})).all()

# time slots: balanced within brand, rotated within emirate so no emirate gets only one slot
SLOTS = ["WD_peak", "WD_offpeak", "WE"]
rng = np.random.default_rng(2026)
plan["slot"] = ""
for b, g in plan.groupby("brand"):
    idx = list(g.sort_values(["emirate", "format"]).index)
    start = int(rng.integers(0, 3))
    for i, ix in enumerate(idx):
        plan.at[ix, "slot"] = SLOTS[(i + start) % 3]

# visit mode: buy only what is genuinely needed [ASSUMPTION: <=2 oil changes and <=6 washes in 3 weeks]
plan["visit_mode"] = "enquiry+observe"
oil_targets = {"ADNOC": 1, "ENOC AutoPro": 1}          # only if the car is due; else enquiry
wash_targets = {"ADNOC": 4, "ENOC AutoPro": 1, "Emarat Lube Express": 1}
for b, k in oil_targets.items():
    for ix in plan[(plan.brand == b) & (plan.visit_mode == "enquiry+observe")].index[:k]:
        plan.at[ix, "visit_mode"] = "oil_change_if_due"
for b, k in wash_targets.items():
    cand = plan[(plan.brand == b) & (plan.visit_mode == "enquiry+observe")].index
    for ix in rng.choice(cand, size=k, replace=False):
        plan.at[ix, "visit_mode"] = "wash"

# ================================================================ 4. 3-WEEK SCHEDULE
PILOT = [dt.date(2026, 11, 30), dt.date(2026, 12, 1)]
HOLIDAY = {dt.date(2026, 12, 2), dt.date(2026, 12, 3), dt.date(2026, 12, 4)}  # [PUBLIC: MoHRE/FAHR, 13 Nov 2026]
BREAK_START = dt.date(2026, 12, 14)   # [PUBLIC: MoE 2026-27 calendar - school winter break 14 Dec-3 Jan]
days = [dt.date(2026, 12, 7) + dt.timedelta(d) for d in range(21)]   # Mon 7 Dec - Sun 27 Dec
REGION_DAY = {  # one region per day keeps driving low; each region appears in every week
    0: "Abu Dhabi", 1: "Dubai", 2: "Al Ain", 3: "Sharjah", 4: "Northern Emirates",
    5: "Abu Dhabi", 6: "Dubai"}
SLOT_TIME = {"WD_peak": "07:00-09:00 or 17:00-21:00", "WD_offpeak": "10:00-15:00", "WE": "10:00-20:00 Sat/Sun"}
# [ASSUMPTION: peak windows = commute hours; verify with Google Maps 'popular times' per site]

CLUSTER = {"Abu Dhabi": "AD", "Al Ain": "AA", "Dubai": "N", "Sharjah": "N", "Northern Emirates": "N"}
# [ASSUMPTION: one driving cluster per day - Abu Dhabi, Al Ain, or Dubai/Sharjah/Northern Emirates]
CAP = {"WD_peak": 2, "WD_offpeak": 1, "WE": 3}   # per day: am + pm peak, one midday, 3 on weekend days
day_cluster, day_load = {}, {(d, s): 0 for d in days for s in CAP}
brand_week = {}
target = plan.brand.value_counts() / 3
order = plan.sample(frac=1, random_state=2026).sort_values("brand", key=lambda s: s.map(plan.brand.value_counts()), ascending=True)
plan["date"] = None
for ix, r in order.iterrows():
    cl = CLUSTER[r.emirate]
    cands = [d for d in days if ((d.weekday() >= 5) == (r.slot == "WE"))
             and day_load[(d, r.slot)] < CAP[r.slot] and day_cluster.get(d, cl) == cl]
    def cost(d):
        w = days.index(d) // 7
        bw = brand_week.get((r.brand, w), 0)
        tot = sum(day_load[(d, s)] for s in CAP)
        return (bw - target[r.brand] + 1, 0 if d in day_cluster else 1, tot, d)
    d = min(cands, key=cost)
    plan.at[ix, "date"] = d
    day_cluster[d] = cl; day_load[(d, r.slot)] += 1
    w = days.index(d) // 7; brand_week[(r.brand, w)] = brand_week.get((r.brand, w), 0) + 1
load = {d: sum(day_load[(d, s)] for s in CAP) for d in days}
plan["weekday"] = pd.to_datetime(plan.date).dt.day_name().str[:3]
plan["school_term"] = np.where(plan.date >= BREAK_START, "winter_break", "term")
plan["slot_window"] = plan.slot.map(SLOT_TIME)
plan = plan.sort_values(["date", "slot", "brand"]).reset_index(drop=True)
plan.insert(0, "visit_id", [f"V{i+1:02d}" for i in range(len(plan))])
cols = ["visit_id", "date", "weekday", "slot", "slot_window", "brand", "emirate", "format", "site",
        "site_source", "visit_mode", "school_term"]
plan[cols].to_csv("site_plan.csv", index=False)

print("=== 3. Stratified sample (visits) ===")
print(pd.crosstab([plan.brand, plan.emirate], plan.slot, margins=True).to_string())
print("\nFormat:", plan.groupby(["brand", "format"]).size().to_dict())
print("Visit mode:", plan.visit_mode.value_counts().to_dict())
print("Term vs break by brand:\n", pd.crosstab(plan.brand, plan.school_term).to_string())
print("\nVisits per week:", plan.groupby(pd.to_datetime(plan.date).dt.isocalendar().week).size().to_dict())
print("Max visits on one day:", max(load.values()))
print(f"Pilot (calibration, not in sample): {PILOT[0]} and {PILOT[1]}; National Day holiday excluded: "
      f"{sorted(HOLIDAY)[0]} to {sorted(HOLIDAY)[-1]}")
print("site_plan.csv written")
