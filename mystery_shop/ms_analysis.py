"""
ADNOC car care mystery shop - analysis of field data (DMAIC Measure baseline)
v1 - 27 Nov 2026. Reads mystery_shop_data.csv (columns = mystery_shop_template.csv).
Run:  python3 ms_analysis.py mystery_shop_data.csv
Demo: python3 ms_analysis.py --demo      (SYNTHETIC data, only to test the code - never report it)
Outputs: ms_out/ (charts, site_scores.csv, brand_summary.csv, tests.csv, pareto.csv,
         model_inputs_observed.json) + console summary.
"""
import sys, os, json, math
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "ms_out"; os.makedirs(OUT, exist_ok=True)
BRANDS = ["ADNOC", "ENOC AutoPro", "Emarat Lube Express"]
COL = {"ADNOC": "#257de0", "ENOC AutoPro": "#f47230", "Emarat Lube Express": "#00b894"}
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#d0d0d0"})

# ---------------------------------------------------------------- model v3 inputs being replaced
MODEL_V3 = dict(ticket_aed=220, job_minutes=30, op_hours=16, attach_rate=0.20, addon_ticket_aed=180,
                lube_bays=184)   # [ASSUMPTION x5 in adnoc_carcare_model.py v3]; 184 bays [PUBLIC: Nissan MoU PR, 1 May 2026]
GRADE_MIX = {"mineral": 0.2, "semi": 0.4, "synth": 0.4}
# [ASSUMPTION: grade mix 20/40/40 (range: synth 25-60%) - UAE parc is young and many OEMs specify
#  synthetic 0W/5W; verify by asking "which oil do most customers take?" is NOT allowed (staff data) -
#  instead re-weight with the grade the menu promotes as default]
UPSELL_CONVERSION = {"low": 0.20, "base": 0.35, "high": 0.50}
# [ASSUMPTION: share of upsell offers that turn into a sale; not observable as one customer]
FILTER_DEFAULT_AED = 35   # [ASSUMPTION: AED 25-50 when filter not included and not priced on the board]

TEMPLATE_COLS = [
 "visit_id","date","brand","site_name","emirate","format","slot","visit_mode","shopper",
 "arrival_time","queue_cars","service_start_time","service_end_time","exit_time",
 "greet_1min","menu_displayed","prices_displayed","menu_photo_ref",
 "price_oil_mineral","price_oil_semi","price_oil_synth","filter_included","price_filter",
 "price_wash_exterior","price_wash_full","price_wash_premium",
 "upsell_offered","upsell_items","upsell_relevant","digital_payment","rewards_asked",
 "oem_cert_visible","cleanliness_1_5","waiting_area_1_5","explained_work",
 "total_paid_aed","items_bought","paid_matches_board","csat_0_10",
 "lube_bays_total","lube_bays_open","cars_in_lube_bays","wash_bays_total","wash_bays_open","cars_in_wash",
 "fixmate_present","carcare_hours_posted","obs_start","obs_end","obs_lube_started","obs_wash_started",
 "obs_job1_in","obs_job1_out","obs_job2_in","obs_job2_out","obs_job3_in","obs_job3_out",
 "critical_fail","notes"]

# ================================================================ helpers
def tmin(s):
    """'HH:MM' -> minutes since midnight (NaN if blank)."""
    if pd.isna(s) or str(s).strip() == "": return np.nan
    h, m = str(s).strip().split(":")[:2]; return int(h) * 60 + int(m)

def dur(a, b):
    x, y = tmin(a), tmin(b)
    if np.isnan(x) or np.isnan(y): return np.nan
    return (y - x) % 1440

def yn(s):
    s = str(s).strip().upper()
    return 1.0 if s in ("Y", "YES", "1", "TRUE") else 0.0 if s in ("N", "NO", "0", "FALSE") else np.nan

def hours_open(s):
    """'24h' or '07:00-23:00' -> hours/day."""
    if pd.isna(s) or str(s).strip() == "": return np.nan
    s = str(s).lower().replace(" ", "")
    if s.startswith("24"): return 24.0
    a, b = s.split("-"); return dur(a, b) / 60 or 24.0

def boot_ci(x, groups=None, stat=np.mean, B=4000, seed=1):
    """Percentile bootstrap; resamples whole sites (clusters) when groups is given."""
    rng = np.random.default_rng(seed); x = np.asarray(x, float)
    if len(x) < 2: return (np.nan, np.nan)
    if groups is None:
        bs = [stat(rng.choice(x, len(x))) for _ in range(B)]
    else:
        g = pd.Series(x).groupby(np.asarray(groups)).apply(list).tolist()
        bs = [stat(np.concatenate([g[i] for i in rng.integers(0, len(g), len(g))])) for _ in range(B)]
    return tuple(np.percentile(bs, [5, 95]))      # 90% CI

# ================================================================ scoring rubric (0-100)
WEIGHTS = {  # [ASSUMPTION: weights agreed with the sponsor before fieldwork; sum = 100]
    "wait_to_start": 10, "service_time": 10, "handover": 5,          # Speed 25
    "greet_1min": 8, "explained_work": 7,                               # Conduct 15
    "menu_displayed": 8, "prices_displayed": 4, "paid_matches_board": 3,# Transparency 15
    "upsell_offered": 7, "upsell_relevant": 3, "rewards_asked": 5,      # Commercial 15
    "cleanliness": 8, "waiting_area": 7,                                # Environment 15
    "digital_payment": 5,                                               # Digital 5
    "csat": 10}                                                         # Outcome 10
assert sum(WEIGHTS.values()) == 100
STD = {"oil": 30, "wash": 15}        # service standard, min [ASSUMPTION: model job time 30; wash 15 (10-20)]

def item_points(r):
    p = {}
    w = r.wait_min
    p["wait_to_start"] = np.nan if np.isnan(w) else (1 if w <= 5 else .5 if w <= 10 else 0)
    std = STD["oil"] if r.visit_mode.startswith("oil") else STD["wash"] if r.visit_mode == "wash" else None
    s = r.service_min
    p["service_time"] = np.nan if (std is None or np.isnan(s)) else (1 if s <= std else .5 if s <= std * 1.33 else 0)
    h = r.handover_min
    p["handover"] = np.nan if np.isnan(h) else (1 if h <= 5 else .5 if h <= 10 else 0)
    for k in ["greet_1min", "explained_work", "menu_displayed", "prices_displayed", "paid_matches_board",
              "upsell_offered", "upsell_relevant", "rewards_asked", "digital_payment"]:
        p[k] = yn(r[k])
    if r.visit_mode == "enquiry+observe":           # items a non-buyer cannot judge
        for k in ["explained_work", "paid_matches_board", "digital_payment"]: p[k] = np.nan
    p["cleanliness"] = (r.cleanliness_1_5 - 1) / 4 if not pd.isna(r.cleanliness_1_5) else np.nan
    p["waiting_area"] = (r.waiting_area_1_5 - 1) / 4 if not pd.isna(r.waiting_area_1_5) else np.nan
    p["csat"] = r.csat_0_10 / 10 if not pd.isna(r.csat_0_10) else np.nan
    return p

def score_row(r):
    p = item_points(r)
    app = {k: WEIGHTS[k] for k, v in p.items() if not np.isnan(v)}
    earned = sum(WEIGHTS[k] * p[k] for k in app)
    cov = sum(app.values())
    sc = 100 * earned / cov if cov else np.nan
    rag = "Red" if (yn(r.critical_fail) == 1 or sc < 65) else "Amber" if sc < 80 else "Green"
    # RAG thresholds [ASSUMPTION: Green >=80, Amber 65-79, Red <65 or any critical fail]
    return pd.Series({"score": round(sc, 1), "weight_covered": cov, "rag": rag,
                      "partial": cov < 60, **{f"pt_{k}": v for k, v in p.items()}})

# ================================================================ load + derive
def load(path):
    df = pd.read_csv(path, dtype=str).replace({"": np.nan})
    miss = [c for c in TEMPLATE_COLS if c not in df.columns]
    if miss: raise SystemExit(f"Missing columns: {miss}")
    num = ["queue_cars","price_oil_mineral","price_oil_semi","price_oil_synth","price_filter",
           "price_wash_exterior","price_wash_full","price_wash_premium","cleanliness_1_5","waiting_area_1_5",
           "total_paid_aed","csat_0_10","lube_bays_total","lube_bays_open","cars_in_lube_bays",
           "wash_bays_total","wash_bays_open","cars_in_wash","obs_lube_started","obs_wash_started"]
    for c in num: df[c] = pd.to_numeric(df[c], errors="coerce")
    df["wait_min"] = [dur(a, b) for a, b in zip(df.arrival_time, df.service_start_time)]
    df["service_min"] = [dur(a, b) for a, b in zip(df.service_start_time, df.service_end_time)]
    df["handover_min"] = [dur(a, b) for a, b in zip(df.service_end_time, df.exit_time)]
    df["total_min"] = [dur(a, b) for a, b in zip(df.arrival_time, df.exit_time)]
    df["obs_window_min"] = [dur(a, b) for a, b in zip(df.obs_start, df.obs_end)]
    df["hours_day"] = df.carcare_hours_posted.map(hours_open)
    # quality gates
    bad = df[(df.cleanliness_1_5 > 5) | (df.csat_0_10 > 10) | (df.total_min > 240)]
    if len(bad): print(f"WARNING: {len(bad)} rows fail range checks: {bad.visit_id.tolist()}")
    return df

def observed_jobs(df):
    rows = []
    for _, r in df.iterrows():
        for j in (1, 2, 3):
            m = dur(r[f"obs_job{j}_in"], r[f"obs_job{j}_out"])
            if not np.isnan(m): rows.append(dict(visit_id=r.visit_id, brand=r.brand, site=r.site_name,
                                                 slot=r.slot, source="observed", job_min=m))
        if str(r.visit_mode).startswith("oil") and not np.isnan(r.service_min):
            rows.append(dict(visit_id=r.visit_id, brand=r.brand, site=r.site_name, slot=r.slot,
                             source="own", job_min=r.service_min))
    return pd.DataFrame(rows)

# ================================================================ main analysis
def analyse(df):
    sc = df.join(df.apply(score_row, axis=1))
    sc.to_csv(f"{OUT}/site_scores.csv", index=False)
    jobs = observed_jobs(df)

    # ---------- 1. descriptive stats by brand
    def brand_block(g):
        j = jobs[jobs.brand == g.name]
        lo, hi = boot_ci(j.job_min, j.site) if len(j) > 2 else (np.nan, np.nan)
        return pd.Series({
            "visits": len(g), "site_score_mean": g.score.mean(), "site_score_median": g.score.median(),
            "green_%": (g.rag == "Green").mean() * 100, "red_%": (g.rag == "Red").mean() * 100,
            "job_min_mean": j.job_min.mean(), "job_min_ci90": f"{lo:.1f}-{hi:.1f}", "jobs_n": len(j),
            "job_min_p90": j.job_min.quantile(.9) if len(j) else np.nan,
            "wait_min_median": g.wait_min.median(), "queue_cars_mean": g.queue_cars.mean(),
            "oil_semi_median": g.price_oil_semi.median(), "oil_synth_median": g.price_oil_synth.median(),
            "wash_ext_median": g.price_wash_exterior.median(),
            "greet_%": g.greet_1min.map(yn).mean() * 100, "menu_%": g.menu_displayed.map(yn).mean() * 100,
            "upsell_offered_%": g.upsell_offered.map(yn).mean() * 100,
            "rewards_asked_%": g.rewards_asked.map(yn).mean() * 100,
            "cleanliness_mean": g.cleanliness_1_5.mean(), "csat_mean": g.csat_0_10.mean(),
            "lube_bays_open_%": (g.lube_bays_open.sum() / g.lube_bays_total.sum()) * 100,
            "lube_bay_occupancy_%": (g.cars_in_lube_bays.sum() / g.lube_bays_open.sum()) * 100,
            "hours_day_median": g.hours_day.median()})
    summ = sc.groupby("brand").apply(brand_block).reindex(BRANDS)
    summ.round(1).to_csv(f"{OUT}/brand_summary.csv")
    print("=== 1. Brand summary (90% CIs on job time are site-cluster bootstraps) ===")
    print(summ.T.round(1).to_string())

    # ---------- 2. significance tests (site-level to respect clustering)
    tests = []
    site_jobs = jobs.groupby(["brand", "visit_id"]).job_min.mean().reset_index()
    metrics = {"site score": sc[["brand", "score"]].rename(columns={"score": "v"}),
               "job time (site mean)": site_jobs.rename(columns={"job_min": "v"}),
               "wait to start": sc[["brand", "wait_min"]].rename(columns={"wait_min": "v"}),
               "CSAT": sc[["brand", "csat_0_10"]].rename(columns={"csat_0_10": "v"}),
               "oil price synth": sc[["brand", "price_oil_synth"]].rename(columns={"price_oil_synth": "v"})}
    for name, d in metrics.items():
        d = d.dropna(); grp = [d[d.brand == b].v.values for b in BRANDS]
        if all(len(x) >= 2 for x in grp):
            h, p = stats.kruskal(*grp)
            tests.append(dict(metric=name, test="Kruskal-Wallis (3 brands)", stat=h, p=p, effect=np.nan))
        for b in BRANDS[1:]:
            a, c = d[d.brand == "ADNOC"].v.values, d[d.brand == b].v.values
            if len(a) >= 2 and len(c) >= 2:
                u, p = stats.mannwhitneyu(a, c, alternative="two-sided")
                t, pw = stats.ttest_ind(a, c, equal_var=False)
                rbc = 1 - 2 * u / (len(a) * len(c))            # rank-biserial effect size
                tests.append(dict(metric=name, test=f"ADNOC vs {b}: Mann-Whitney", stat=u, p=p, effect=-rbc,
                                  diff_mean=a.mean() - c.mean(), welch_p=pw))
    for k in ["greet_1min", "menu_displayed", "upsell_offered", "rewards_asked", "digital_payment", "explained_work"]:
        for b in BRANDS[1:]:
            a, c = sc[sc.brand == "ADNOC"][k].map(yn).dropna(), sc[sc.brand == b][k].map(yn).dropna()
            if len(a) and len(c):
                tab = [[a.sum(), len(a) - a.sum()], [c.sum(), len(c) - c.sum()]]
                _, p = stats.fisher_exact(tab)
                tests.append(dict(metric=k, test=f"ADNOC vs {b}: Fisher exact", stat=np.nan, p=p,
                                  diff_mean=(a.mean() - c.mean()) * 100))
    tests = pd.DataFrame(tests)
    if len(tests):   # Holm correction within each comparison family
        tests["p_holm"] = np.nan
        for fam, g in tests.groupby(tests.test.str.split(":").str[0]):
            o = g.p.sort_values(); m = len(o)
            adj = np.maximum.accumulate([min(1, (m - i) * pv) for i, pv in enumerate(o)])
            tests.loc[o.index, "p_holm"] = adj
        tests["signif_10%"] = tests.p_holm < 0.10
    tests.round(4).to_csv(f"{OUT}/tests.csv", index=False)
    print("\n=== 2. ADNOC vs benchmarks (site-level; Holm-adjusted p; n is small - read as directional) ===")
    print(tests[["metric", "test", "diff_mean", "p", "p_holm", "signif_10%"]].round(3).to_string(index=False))

    # ---------- 3. Pareto of ADNOC failure points
    ad = sc[sc.brand == "ADNOC"]
    fails = {
        "No greeting within 1 min": (ad.greet_1min.map(yn) == 0),
        "Menu/prices not displayed": (ad.menu_displayed.map(yn) == 0) | (ad.prices_displayed.map(yn) == 0),
        "No upsell offered": (ad.upsell_offered.map(yn) == 0),
        "Rewards not asked": (ad.rewards_asked.map(yn) == 0),
        "Wait to start >5 min": (ad.wait_min > 5),
        "Service over standard": ad.pt_service_time.lt(1) & ad.pt_service_time.notna(),
        "Work not explained": (ad.explained_work.map(yn) == 0),
        "Cleanliness <=2": (ad.cleanliness_1_5 <= 2),
        "Waiting area <=2": (ad.waiting_area_1_5 <= 2),
        "No digital payment": (ad.digital_payment.map(yn) == 0),
        "Bays closed (>25% shut)": (ad.lube_bays_open / ad.lube_bays_total < .75),
        "Paid > board price": (ad.paid_matches_board.map(yn) == 0)}
    par = pd.Series({k: int(v.sum()) for k, v in fails.items()}).sort_values(ascending=False)
    par = par[par > 0]
    pareto = pd.DataFrame({"failures": par, "share_%": par / par.sum() * 100,
                           "cum_%": par.cumsum() / par.sum() * 100,
                           "visits_affected_%": par / len(ad) * 100})
    pareto.round(1).to_csv(f"{OUT}/pareto.csv")
    print("\n=== 3. Pareto of ADNOC failure points ===")
    print(pareto.round(1).to_string())
    vital = pareto[pareto["cum_%"].shift(fill_value=0) < 80].index.tolist()
    print(f"Vital few (to 80%): {vital}")

    # ---------- 4. update model inputs
    adj = jobs[jobs.brand == "ADNOC"]
    job_b = adj.job_min.mean(); job_lo, job_hi = boot_ci(adj.job_min, adj.site)
    ad_hours = ad.hours_day.dropna()
    board = []
    for _, r in ad.iterrows():
        oil = sum(GRADE_MIX[g] * r[f"price_oil_{g}"] for g in GRADE_MIX if not pd.isna(r[f"price_oil_{g}"]))
        wsum = sum(GRADE_MIX[g] for g in GRADE_MIX if not pd.isna(r[f"price_oil_{g}"]))
        if wsum == 0: continue
        oil /= wsum
        filt = 0 if yn(r.filter_included) == 1 else (r.price_filter if not pd.isna(r.price_filter) else FILTER_DEFAULT_AED)
        board.append(oil + filt)
    board = np.array(board)
    paid = ad[ad.visit_mode.str.startswith("oil")].total_paid_aed.dropna()
    offer = ad[ad.visit_mode != "enquiry+observe"].upsell_offered.map(yn).dropna()
    offer = offer if len(offer) >= 3 else ad.upsell_offered.map(yn).dropna()
    off_rate = offer.mean()
    attach = {k: off_rate * v for k, v in UPSELL_CONVERSION.items()}
    lube_obs, wash_obs = ad.obs_lube_started.sum(), ad.obs_wash_started.sum()
    occ = ad.cars_in_lube_bays.sum() / ad.lube_bays_open.sum()
    obs_util = ad.obs_lube_started.sum() * job_b / (ad.lube_bays_open * ad.obs_window_min).sum()

    new = {
        "job_minutes": dict(low=job_lo, base=job_b, high=job_hi, n=len(adj), method="mean bay-in->bay-out, site-cluster bootstrap 90% CI"),
        "ticket_aed": dict(low=np.percentile(board, 25) if len(board) else np.nan,
                           base=np.median(board) if len(board) else np.nan,
                           high=np.percentile(board, 75) if len(board) else np.nan,
                           paid_median=paid.median() if len(paid) else None, n=len(board),
                           method=f"price-board oil (grade mix {GRADE_MIX}) + filter; IQR as range"),
        "op_hours": dict(low=ad_hours.quantile(.25), base=ad_hours.median(), high=ad_hours.quantile(.75),
                         n=len(ad_hours), method="posted car-care hours"),
        "attach_rate": dict(**attach, upsell_offer_rate=off_rate, n=len(offer),
                            method="observed offer rate x conversion assumption 20/35/50%"),
        "wash_share_of_carcare_visits": dict(base=wash_obs / (wash_obs + lube_obs) if (wash_obs + lube_obs) else np.nan,
                                             washes=int(wash_obs), lube_jobs=int(lube_obs),
                                             method="vehicles starting service during observation windows"),
        "bay_utilisation_snapshot": dict(occupancy_of_open_bays=occ, flow_based=obs_util,
                                         bays_open_share=ad.lube_bays_open.sum() / ad.lube_bays_total.sum(),
                                         method="cars in open bays / open bays; flow = jobs x job time / bay-minutes"),
    }
    def f(x): return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 3) if isinstance(x, (float, np.floating, int, np.integer)) else x
    new = {k: {kk: f(vv) for kk, vv in v.items()} for k, v in new.items()}
    json.dump(new, open(f"{OUT}/model_inputs_observed.json", "w"), indent=2)

    print("\n=== 4. Model input update (ADNOC only) ===")
    upd = pd.DataFrame([
        ("ticket_aed", MODEL_V3["ticket_aed"], new["ticket_aed"]["base"], f'{new["ticket_aed"]["low"]}-{new["ticket_aed"]["high"]}'),
        ("job_minutes", MODEL_V3["job_minutes"], new["job_minutes"]["base"], f'{new["job_minutes"]["low"]}-{new["job_minutes"]["high"]}'),
        ("op_hours", MODEL_V3["op_hours"], new["op_hours"]["base"], f'{new["op_hours"]["low"]}-{new["op_hours"]["high"]}'),
        ("attach_rate", MODEL_V3["attach_rate"], new["attach_rate"]["base"], f'{new["attach_rate"]["low"]}-{new["attach_rate"]["high"]}'),
        ("wash share of visits", "unknown", new["wash_share_of_carcare_visits"]["base"], "-"),
        ("bay occupancy (snapshot)", "35-75% range", new["bay_utilisation_snapshot"]["occupancy_of_open_bays"], "-"),
    ], columns=["input", "model_v3", "observed_base", "observed_range"])
    print(upd.to_string(index=False))

    # re-run the model's key sensitivity with observed inputs (same formula as adnoc_carcare_model.py s.4)
    def per10(t, h, j): return MODEL_V3["lube_bays"] * h * 60 / j * 0.10 * 365 * t / 1e6
    v3 = per10(MODEL_V3["ticket_aed"], MODEL_V3["op_hours"], MODEL_V3["job_minutes"])
    ob = per10(new["ticket_aed"]["base"], new["op_hours"]["base"], new["job_minutes"]["base"])
    lo = per10(new["ticket_aed"]["low"], new["op_hours"]["low"], new["job_minutes"]["high"])
    hi = per10(new["ticket_aed"]["high"], new["op_hours"]["high"], new["job_minutes"]["low"])
    print(f"\n'+10 pp utilisation' lever: model v3 AED {v3:.0f} m/yr -> observed AED {ob:.0f} m (range {lo:.0f}-{hi:.0f})")
    print("Patch adnoc_carcare_model.py section 4, dict A, with the observed_base values and move each tag\n"
          "from [ASSUMPTION] to [OBSERVED: mystery shop Dec 2026, n=..]; keep ranges as the sensitivity.")

    # ---------- 5. charts
    fig, ax = plt.subplots(1, 3, figsize=(12, 3.8))
    for i, b in enumerate(BRANDS):
        s = sc[sc.brand == b].score.dropna()
        ax[0].scatter(np.full(len(s), i) + np.random.default_rng(i).uniform(-.12, .12, len(s)), s, color=COL[b], alpha=.8)
        ax[0].hlines(s.mean(), i - .25, i + .25, color="#191919")
    ax[0].axhspan(80, 100, color="#00b894", alpha=.08); ax[0].axhspan(0, 65, color="#d64545", alpha=.06)
    ax[0].set_xticks(range(3), ["ADNOC", "AutoPro", "Emarat"]); ax[0].set_title("Site score (0-100)", loc="left")
    data = [jobs[jobs.brand == b].job_min.values for b in BRANDS]
    bp = ax[1].boxplot(data, patch_artist=True, widths=.5)
    for p, b in zip(bp["boxes"], BRANDS): p.set_facecolor(COL[b]); p.set_alpha(.6)
    ax[1].axhline(MODEL_V3["job_minutes"], ls="--", color="#666", lw=1); ax[1].text(3.4, MODEL_V3["job_minutes"], "model 30", fontsize=8, va="center")
    ax[1].set_xticks([1, 2, 3], ["ADNOC", "AutoPro", "Emarat"]); ax[1].set_title("Lube job time, min", loc="left")
    ax[2].bar(range(len(pareto)), pareto.failures, color="#257de0")
    a2 = ax[2].twinx(); a2.plot(range(len(pareto)), pareto["cum_%"], color="#f47230", marker="o"); a2.set_ylim(0, 105)
    a2.axhline(80, ls=":", color="#999"); a2.spines["top"].set_visible(False)
    ax[2].set_xticks(range(len(pareto)), pareto.index, rotation=60, ha="right", fontsize=7)
    ax[2].set_title("ADNOC failure points (Pareto)", loc="left")
    fig.tight_layout(); fig.savefig(f"{OUT}/ms_dashboard.png", dpi=170); plt.close()
    print(f"\nOutputs in ./{OUT}/")
    return sc, summ, tests, pareto, new

# ================================================================ synthetic demo (testing only)
def make_demo(path="demo_SYNTHETIC.csv", seed=7):
    rng = np.random.default_rng(seed)
    plan = pd.read_csv("site_plan.csv")
    rows = []
    for _, p in plan.iterrows():
        b = p.brand; base = {"ADNOC": 33, "ENOC AutoPro": 28, "Emarat Lube Express": 30}[b]
        arr = int(rng.integers(8 * 60, 20 * 60)); wait = max(0, rng.normal(6, 4)); svc = max(8, rng.normal(base if p.visit_mode.startswith("oil") else 14, 6))
        t = lambda m: f"{int(m)//60 % 24:02d}:{int(m)%60:02d}"
        buy = p.visit_mode != "enquiry+observe"
        r = {c: "" for c in TEMPLATE_COLS}
        r.update(visit_id=p.visit_id, date=p.date, brand=b, site_name=p.site, emirate=p.emirate, format=p.format,
                 slot=p.slot, visit_mode=p.visit_mode, shopper="DEMO", arrival_time=t(arr), queue_cars=int(rng.poisson(1.5)),
                 greet_1min=rng.choice(["Y", "N"], p=[.7, .3]), menu_displayed=rng.choice(["Y", "N"], p=[.75, .25]),
                 prices_displayed=rng.choice(["Y", "N"], p=[.7, .3]),
                 price_oil_mineral=round(rng.normal(120, 10)), price_oil_semi=round(rng.normal(170, 15)),
                 price_oil_synth=round(rng.normal(250, 25)), filter_included=rng.choice(["Y", "N"]), price_filter=round(rng.normal(35, 5)),
                 price_wash_exterior=round(rng.normal(30, 5)), price_wash_full=round(rng.normal(55, 8)), price_wash_premium=round(rng.normal(90, 10)),
                 upsell_offered=rng.choice(["Y", "N"], p=[.5 if b == "ADNOC" else .7, .5 if b == "ADNOC" else .3]),
                 upsell_items="air filter;wipers", upsell_relevant="Y", rewards_asked=rng.choice(["Y", "N"], p=[.4, .6]) if b == "ADNOC" else "N",
                 oem_cert_visible="None", cleanliness_1_5=int(rng.integers(2, 6)), waiting_area_1_5=int(rng.integers(1, 6)),
                 csat_0_10=int(rng.integers(5, 11)), lube_bays_total=4, lube_bays_open=int(rng.integers(2, 5)),
                 cars_in_lube_bays=int(rng.integers(0, 4)), wash_bays_total=2, wash_bays_open=2, cars_in_wash=int(rng.integers(0, 3)),
                 fixmate_present="N", carcare_hours_posted=rng.choice(["07:00-23:00", "24h", "08:00-22:00"]),
                 obs_start=t(arr), obs_end=t(arr + 40), obs_lube_started=int(rng.integers(1, 5)), obs_wash_started=int(rng.integers(1, 7)),
                 critical_fail="N")
        if buy:
            r.update(service_start_time=t(arr + wait), service_end_time=t(arr + wait + svc), exit_time=t(arr + wait + svc + rng.integers(2, 8)),
                     explained_work=rng.choice(["Y", "N"]), digital_payment="Y", paid_matches_board="Y",
                     total_paid_aed=round(rng.normal(240 if p.visit_mode.startswith("oil") else 35, 10)))
        for j in (1, 2, 3):
            s = arr + rng.integers(0, 15) + 10 * j
            r[f"obs_job{j}_in"] = t(s); r[f"obs_job{j}_out"] = t(s + max(10, rng.normal(base, 9)))
        rows.append(r)
    pd.DataFrame(rows, columns=TEMPLATE_COLS).to_csv(path, index=False)
    return path

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--demo":
        OUT = "ms_out_DEMO"; os.makedirs(OUT, exist_ok=True)
        print("*** SYNTHETIC DEMO DATA - tests the code only, numbers mean nothing ***\n")
        analyse(load(make_demo()))
    elif len(sys.argv) > 1:
        analyse(load(sys.argv[1]))
    else:
        pd.DataFrame(columns=TEMPLATE_COLS).to_csv("mystery_shop_template.csv", index=False)
        print("Wrote blank mystery_shop_template.csv; run with a data file or --demo")
