"""SAMPLE data for the car care network scorecard (illustrative, NOT ADNOC data).
184 single-bay lube sites x 12 months (Dec 2025 - Nov 2026), calibrated to the public-data
model: 3G + Kaizen Bay Simulator / kaizen_sim.py current state (12.6 jobs per site-day,
42.5% bay use, 27.6 min cycle, 28.7% walk-offs, 20% attach, AED 207 ticket, 2% comebacks,
~1,005 fuel visits per station-day). Site names are codes, not real stations.
Run: python3 make_sample.py -> sites_monthly.csv, kpi_dictionary.csv
"""
import csv, calendar
import numpy as np

rng = np.random.default_rng(20261127)
REGIONS = [("Abu Dhabi city", "AUH", 52), ("Al Ain", "AAN", 22), ("Al Dhafra", "ADF", 12),
           ("Dubai", "DXB", 44), ("Sharjah", "SHJ", 30), ("Northern Emirates", "NOR", 24)]   # 184 sites
MONTHS = [(2025, 12)] + [(2026, m) for m in range(1, 12)]
SEASON = {1: 1.03, 2: 1.02, 3: 1.00, 4: 0.99, 5: 0.98, 6: 0.94, 7: 0.90, 8: 0.91, 9: 0.98, 10: 1.02, 11: 1.04, 12: 1.05}

sites = []
for region, code, n in REGIONS:
    for i in range(1, n + 1):
        fmt = "Highway" if code in ("ADF", "AAN") and rng.random() < 0.35 else ("The Hub" if rng.random() < 0.045 else "Standard")
        sites.append(dict(site=f"{code}-{i:03d}", region=region, format=fmt,
                          fillgo="Yes" if rng.random() < (0.45 if code in ("AUH", "DXB") else 0.15) else "No",
                          fuel=float(np.clip(rng.lognormal(np.log(1005), 0.28), 450, 2400)),
                          conv=float(np.clip(rng.lognormal(0, 0.22), 0.6, 1.7)),
                          eff=float(np.clip(rng.normal(1.0, 0.09), 0.8, 1.3)),
                          qual=float(np.clip(rng.normal(1.0, 0.12), 0.65, 1.35)),
                          sell=float(np.clip(rng.normal(1.0, 0.22), 0.5, 1.6)),
                          mix=float(np.clip(rng.normal(1.0, 0.06), 0.85, 1.2))))
for s in rng.choice(len(sites), 9, replace=False):      # a few struggling sites for the league table
    sites[s]["qual"] *= 0.78; sites[s]["eff"] *= 1.12

rows = []
for t, (y, m) in enumerate(MONTHS):
    days = calendar.monthrange(y, m)[1]; trend = 1 - 0.004 * t            # slow improvement over the year
    for s in sites:
        fuel = s["fuel"] * days * SEASON[m] * rng.normal(1, 0.03)
        jobs = fuel * 0.0112 * s["conv"] * rng.normal(1, 0.06)
        cycle = 27.6 * s["eff"] * trend * rng.normal(1, 0.03)
        attach = float(np.clip(0.20 * s["sell"] * rng.normal(1, 0.08), 0.04, 0.45))
        cb = float(np.clip(0.02 / s["qual"] ** 2 * rng.normal(1, 0.15), 0.003, 0.06))
        busy_h = (jobs * (cycle + attach * 6) + jobs * cb * 20) / 60
        bay_h = 16 * days
        util = busy_h / bay_h
        walk = float(np.clip(0.255 * (util / 0.40) ** 1.1 * (1.15 - 0.15 * s["qual"]) * rng.normal(1, 0.07), 0.05, 0.6))
        walkoffs = jobs * walk / (1 - walk)
        ticket = 207 * s["mix"] * rng.normal(1, 0.01)
        rev = jobs * ticket + jobs * attach * 180
        comebacks = jobs * cb
        gp = rev * 0.525 - comebacks * 150
        nps = float(np.clip(45 + 40 * (s["qual"] - 1) - 60 * (walk - 0.287) + rng.normal(0, 4) + 0.3 * t, -20, 85))
        complaints = rng.poisson(max(0.1, jobs / 1000 * 6 * (2 - s["qual"]) * (1 + 1.5 * (walk - 0.287))))
        audit = float(np.clip(82 + 25 * (s["qual"] - 1) + rng.normal(0, 3) + 0.2 * t, 50, 99))
        raised = rng.poisson(4 * (2 - s["qual"]))
        closed_ot = int(rng.binomial(raised, float(np.clip(0.78 + 0.3 * (s["qual"] - 1) + 0.008 * t, 0.3, 0.99)))) if raised else 0
        hse = rng.poisson(0.015 * (2 - s["qual"]))
        rows.append(dict(month=f"{y}-{m:02d}", site=s["site"], region=s["region"], format=s["format"], fillgo=s["fillgo"],
                         days=days, fuel_visits=round(fuel), lube_jobs=round(jobs), walkoffs=round(walkoffs),
                         bay_hours=bay_h, busy_hours=round(busy_h, 1), cycle_min=round(cycle, 1),
                         attach_jobs=round(jobs * attach), comebacks=round(comebacks, 1),
                         revenue_aed=round(rev), gp_aed=round(gp), nps=round(nps, 1), complaints=int(complaints),
                         audit_score=round(audit, 1), findings_raised=int(raised), findings_closed_ontime=closed_ot,
                         hse_incidents=int(hse)))

with open("sites_monthly.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

# KPI dictionary: targets are the improvement plan's 12-month targets [ASSUMPTION], not ADNOC targets
K = [
 ("jobs_day", "Lube jobs per site a day", "Lube jobs served per site per calendar day", "lube_jobs / days / sites", "jobs", "higher", 14.0, 12.5, "Productivity", "Site operations manager", "Daily", "POS / job cards"),
 ("conversion", "Fuel visits converted to lube", "Share of fuel visits at lube sites that become a lube job", "lube_jobs / fuel_visits", "%", "higher", 1.40, 1.20, "Customer experience", "Rewards & digital", "Weekly", "POS + fuel transactions"),
 ("util", "Bay utilisation", "Share of open bay hours with a car in the bay", "busy_hours / bay_hours", "%", "higher", 50.0, 40.0, "Productivity", "Site operations manager", "Daily", "Job card start/end times"),
 ("cycle", "Job cycle time", "Average minutes from car in bay to handover", "sum(cycle x jobs) / jobs", "min", "lower", 25.0, 28.0, "Process", "Technical training lead", "Daily", "Job card timestamps"),
 ("walkoff", "Drivers lost to the queue", "Share of drivers who arrive, see the queue and leave", "walkoffs / (lube_jobs + walkoffs)", "%", "lower", 20.0, 27.0, "Customer experience", "Site operations manager", "Weekly", "Bay camera count / mystery shop"),
 ("attach", "Add-on attach rate", "Share of lube jobs with at least one add-on sale", "attach_jobs / lube_jobs", "%", "higher", 25.0, 18.0, "Profitability", "Car care category manager", "Weekly", "POS line items"),
 ("ticket", "Lube ticket", "Average lube bill (oil + filter + service), excl. add-ons", "lube revenue / lube_jobs", "AED", "higher", 210.0, 200.0, "Profitability", "Car care category manager", "Monthly", "POS"),
 ("gp", "Gross profit per site", "Monthly gross profit per lube site from lube jobs and add-ons, less comeback cost", "sum(gp_aed) / sites / 1000", "AED k", "higher", 52.0, 47.0, "Profitability", "Head of car care", "Monthly", "Finance P&L"),
 ("nps", "Net Promoter Score", "Promoters minus detractors, post-visit survey", "jobs-weighted NPS", "pts", "higher", 50.0, 42.0, "Customer experience", "Customer experience lead", "Weekly", "Post-visit survey"),
 ("complaints", "Complaints per 1,000 jobs", "Logged complaints per 1,000 lube jobs", "complaints / lube_jobs x 1000", "per 1k", "lower", 5.0, 7.0, "Customer experience", "Customer experience lead", "Weekly", "CRM / call centre"),
 ("comeback", "Comeback rate", "Share of jobs redone within 30 days (leak, level, wrong oil)", "comebacks / lube_jobs", "%", "lower", 1.0, 2.0, "Service quality", "Quality / HSE", "Monthly", "Job cards + CRM"),
 ("audit", "Site audit score", "Weighted score on the site audit checklist", "average audit_score", "%", "higher", 85.0, 80.0, "Audit & compliance", "OpEx manager", "Monthly", "Audit tool"),
 ("closure", "Audit findings closed on time", "Share of audit findings closed by the due date", "findings_closed_ontime / findings_raised", "%", "higher", 90.0, 80.0, "Audit & compliance", "Site operations manager", "Monthly", "Audit tool"),
 ("hse", "HSE incidents", "Recordable HSE incidents at lube bays", "sum(hse_incidents)", "count", "lower", 0.0, 2.0, "HSE", "Quality / HSE", "Monthly", "HSE system"),
]
with open("kpi_dictionary.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["kpi_id", "kpi", "definition", "formula", "unit", "better", "target", "amber_limit", "area", "owner", "frequency", "source_in_role"])
    w.writerows(K)

# sanity check against the simulator baseline (latest month, network)
import collections
last = [r for r in rows if r["month"] == "2026-11"]
S = lambda k: sum(r[k] for r in last)
print("sites", len(sites), "rows", len(rows))
print(f"Nov 2026: jobs/site-day {S('lube_jobs')/len(last)/30:.1f}, conv {S('lube_jobs')/S('fuel_visits'):.2%}, util {S('busy_hours')/S('bay_hours'):.1%}, "
      f"cycle {sum(r['cycle_min']*r['lube_jobs'] for r in last)/S('lube_jobs'):.1f}, walkoff {S('walkoffs')/(S('lube_jobs')+S('walkoffs')):.1%}, "
      f"attach {S('attach_jobs')/S('lube_jobs'):.1%}, comeback {S('comebacks')/S('lube_jobs'):.2%}, GP AED {S('gp_aed')/1e6:.2f} m, "
      f"NPS {sum(r['nps']*r['lube_jobs'] for r in last)/S('lube_jobs'):.1f}, audit {S('audit_score')/len(last):.1f}, closure {S('findings_closed_ontime')/max(1,S('findings_raised')):.1%}, HSE {S('hse_incidents')}")
yr = sum(r["gp_aed"] for r in rows) / 1e6
print(f"12-month GP AED {yr:.1f} m (simulator current state AED 105.2 m/yr)")
print(collections.Counter(s["format"] for s in sites), collections.Counter(s["fillgo"] for s in sites))
