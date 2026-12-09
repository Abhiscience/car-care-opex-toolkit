"""
3G + Kaizen discrete-event simulation of an ADNOC Distribution lube site (outside-in, public data only).
Extends adnoc_carcare_model.py v3. v4 (27 Nov 2026): K8 lube prompt at the pump (fuel-to-bay conversion,
prompt shown only when a bay is free). v3: ADOPTION table - each kaizen is credited only with the gap
not already in place, set from public evidence. v2: 1 bay per site (184 bays vs "over 200" lube stations),
lube ticket taken from ticket_model.py (ADNOC published price card), balk rule uses time left on the job in progress.
RNG = mulberry32, identical to the in-page JavaScript, so page and Python give the same numbers.
"""
import math, sys
from ticket_model import base_case   # lube ticket = core bill from ADNOC's published price card

M32 = 0xFFFFFFFF
def mulberry32(seed):
    s = [seed & M32]
    def imul(a, b): return (a * b) & M32
    def r():
        s[0] = (s[0] + 0x6D2B79F5) & M32
        x = s[0]
        t = imul(x ^ (x >> 15), 1 | x)
        t = ((t + imul(t ^ (t >> 7), 61 | t)) & M32) ^ t
        return ((t ^ (t >> 14)) & M32) / 4294967296
    return r

def tri(u, a, c, b):
    F = (c - a) / (b - a)
    return a + math.sqrt(u * (b - a) * (c - a)) if u < F else b - math.sqrt((1 - u) * (b - a) * (b - c))

def poisson(lam, r):
    L, k, p = math.exp(-lam), 0, 1.0
    while True:
        k += 1; p *= r()
        if p <= L: return k - 1

# ---------------------------------------------------------------- inputs
BAYS_NET = 184            # [PUBLIC: Nissan ME x ADNOC Dist MoU release, 1 May 2026]
NFR_LTM_GP = 1073         # [PUBLIC: Q3 2026 MD&A 797 + FY25 MD&A Q4 276, AED m]
BAYS_SITE = 1             # [ASSUMPTION 1, range 1-3]: 184 bays [PUBLIC] vs "over 200" lube stations [PUBLIC: adnocdistribution.ae car-care/lube-change, Nov 2026]
OPEN_H = 16               # [ASSUMPTION 16, 14-18] 06:00-22:00
# Hourly demand profile, 06:00..21:00 [ASSUMPTION: evening peak; verify Google Maps 'Popular times']
PROFILE = [2, 4, 5, 6, 6, 6, 5, 5, 5, 6, 8, 10, 11, 10, 7, 4]
# Current-state step times, minutes (mode) [ASSUMPTION: verify by stopwatch mystery shop, P7]
STEPS = [("Check-in, key & mileage", 4.0, "NVA"), ("Drive-in, position, lift", 3.0, "NNVA"),
         ("Fetch oil & filter", 3.0, "NVA"), ("Drain & change filter", 8.0, "VA"),
         ("Refill & top-ups", 4.0, "VA"), ("Inspection & advice", 3.0, "VA"),
         ("Final QC & service reset", 2.0, "NNVA"), ("Pay at cashier & handover", 3.0, "NVA")]

BASE = dict(demand=18.0,    # would-be arrivals per site per day [ASSUMPTION 14-24, calibrated to ~45% util]
            patience=15.0,  # mean customer patience, min [ASSUMPTION 8-25; verify review text 'waited']
            ticket=round(base_case()['core']),  # [PUBLIC-derived: ticket_model.py core bill, AED 207; range 180-245]
            addon=180, addon_min=6.0, attach=0.20, comeback=0.02, cb_min=20.0,
            cb_cost=150, margin=0.525, newc=0.50, chg=2.0,
            fuel_site=1005,  # fuel visits per station per day [PUBLIC-derived: 156.4 m UAE fuel txns 9M 2026 / 570 stations / 273 days]
            k8_gate=True,    # K8 prompt shown only when a bay is free
            # K8 first-visit quick check (new cars), all [ASSUMPTION low/base/high in K8_RANGES]
            k8_known=0.15, k8_fg_cov=0.30, k8_offer_fg=0.15, k8_offer_hh=0.08,
            k8_accept=0.30, k8_flag=0.40, k8_now=0.10, k8_book=0.15, k8_optin=0.70,
            k8_min_fg=2.5, k8_min_hh=3.0)
K8_RANGES = dict(k8_known=(0.05, 0.15, 0.30), k8_fg_cov=(0.05, 0.30, 1.0), k8_offer_fg=(0.08, 0.15, 0.25),
                 k8_offer_hh=(0.04, 0.08, 0.15), k8_accept=(0.20, 0.30, 0.45), k8_flag=(0.30, 0.40, 0.55),
                 k8_now=(0.05, 0.10, 0.20), k8_book=(0.10, 0.15, 0.25), k8_optin=(0.5, 0.7, 0.85))
OFFPEAK = [h for h, w in enumerate(PROFILE) if w <= sum(PROFILE) / len(PROFILE)]   # booked check-ups go off-peak

KAIZEN = {  # id: (name, step-time overrides {idx: new mode}, full effects)
 "K1": ("5S + pre-kitted oil/filter by model", {2: 0.5}, {}),
 "K2": ("Digital check-in (Rewards app / plate read)", {0: 1.5}, {}),
 "K3": ("Pit-and-top choreography (2 techs in parallel)", {4: 2.5, 5: 1.5}, {}),
 "K4": ("Pay-at-bay handheld POS", {7: 1.0}, {}),
 "K5": ("Standard digital 10-point check with photos", {}, {"attach": +0.08}),
 "K6": ("Poka-yoke QC checklist (plug torque, level, cap)", {}, {"comeback": 0.005}),
 "K7": ("Booking slots + Rewards service reminders", {}, {"booked": 0.25, "flatten": 0.25, "ret": 0.08}),
 "K8": ("Lube prompt + first-visit oil check at the pump", {}, {"conv": 0.0025}),
 # K9: Engage by ADNOC used for ADNOC's own car care offers. 0.93 extra would-be lube cars a site-day =
 # P50 62.5k extra lube jobs/yr from engage_model.py / (184 sites x 365). Off by default; not in the K1-K8 headline.
 "K9": ("Engage targeted car care offers (Rewards app, pump screens)", {}, {"engage": 0.93}),
}
CORE = [k for k in KAIZEN if k != "K9"]   # headline programme K1-K8

# How much of each kaizen ADNOC already has in place, as a share of the full effect (0-1).
# [ASSUMPTION low, base, high] set from the public evidence; verify on the gemba walk / mystery shop.
ADOPTION = {
 "K1": ((0.00, 0.25, 0.50), "Unknown", "Nothing public; shop-floor practice. Check: does the tech walk to a store?"),
 "K2": ((0.00, 0.15, 0.40), "Exists for fuel", "Fill & Go plate recognition (13 stations, national rollout planned end-2024) "
        "[PUBLIC: Gulf Business]; Magnati terminals read plates [PUBLIC: Magnati]. Not seen at the lube bay."),
 "K3": ((0.00, 0.20, 0.50), "Unknown", "Nothing public. Check: one or two techs per car at peak?"),
 "K4": ((0.20, 0.40, 0.70), "Partly done", "ADNOC Wallet pays by Emirates ID, RFID tag, phone [PUBLIC: App Store]. "
        "Check: pay at the bay or walk to the cashier?"),
 "K5": ((0.30, 0.50, 0.70), "Partly done", "Free 12-point check + computer diagnosis with every lube change "
        "[PUBLIC: ADNOC lube-change page]; photo/digital report not seen."),
 "K6": ((0.10, 0.30, 0.60), "Coming via Nissan", "Nissan ME MoU to certify 184 bays to OEM standards [PUBLIC: 1 May 2026]."),
 "K8": ((0.00, 0.10, 0.25), "Built for shop & wash, not lube",
        "Fill & Go recognises cars and shows Oasis offers on forecourt screens [PUBLIC: Khaleej Times / Gulf News 2023]; "
        "fuel-to-wash offers exist (4th wash free, FLEX receipt discount); no lube prompt seen."),
 "K9": ((0.00, 0.10, 0.30), "Platform live, car care use not seen",
        "Engage by ADNOC retail media network launched 29 Jul 2026 [PUBLIC: WAM / ADNOC Dist release]; "
        "car wash re-engagement campaigns [PUBLIC: Q3 2026 presentation]; no lube offer seen."),
 "K7": ((0.00, 0.15, 0.30), "Started for car wash", "Targeted re-engagement campaigns for car wash [PUBLIC: Q3 2026 presentation]; "
        "app finds lube workshops but no lube booking listed [PUBLIC: App Store]."),
}

def levels(on, adopt=None):
    """Current state: each kaizen at its adoption level. Future: selected kaizens at 100%."""
    a = {k: (adopt or {}).get(k, ADOPTION[k][0][1]) for k in KAIZEN}
    return a, {k: (1.0 if k in on else a[k]) for k in KAIZEN}

def build(on, adopt=None):
    """Remaining gain = (1 - already in place) x full gain.
    Step sliders = time at a site NOT yet doing the practice; the network current state is the adoption-weighted mix.
    Attach, comeback and demand inputs are today's network reality, so their kaizen effects count only the increment."""
    a, lv = levels(on, adopt)
    p = dict(BASE); p["extra"] = 0.0; p["extra_book"] = 0.0; p["engage"] = 0.0
    steps = [s[1] for s in STEPS]
    for k, (_, ov, fx) in KAIZEN.items():
        L, inc = lv[k], lv[k] - a[k]
        for i, v in ov.items():
            t = min(steps[i], v); steps[i] = steps[i] - (steps[i] - t) * L
        if "attach" in fx: p["attach"] = BASE["attach"] + fx["attach"] * inc
        if "comeback" in fx: p["comeback"] = BASE["comeback"] - (BASE["comeback"] - fx["comeback"]) * inc
        if "booked" in fx:
            p["booked"] = fx["booked"] * L; p["flatten"] = fx["flatten"] * L; p["ret"] = fx["ret"] * inc
        if "conv" in fx:   # K8: (a) known-car prompt, (b) first-visit quick check -> bay now (gated) or booked
            p.update(k8_streams(p, fx["conv"], inc))
        if "engage" in fx:   # K9: extra would-be lube cars from Engage offers (increment only)
            p["engage"] = fx["engage"] * inc
    p["steps"] = steps
    return p

def k8_streams(p, conv, inc):
    """Extra arrivals per site-day from K8. a) known cars prompted on the Fill & Go screen / app.
    b) unknown cars: camera (Fill & Go) or handheld OCR offers a free check; physical colour + viscosity
    check, sticker km; flagged cars go into the bay now (if free) or book an off-peak slot."""
    offer = p["k8_fg_cov"] * p["k8_offer_fg"] + (1 - p["k8_fg_cov"]) * p["k8_offer_hh"]
    checks = p["fuel_site"] * (1 - p["k8_known"]) * offer * p["k8_accept"]
    flagged = checks * p["k8_flag"]
    return dict(extra=(p["fuel_site"] * conv + flagged * p["k8_now"]) * inc,
                extra_book=flagged * p["k8_book"] * inc, k8_checks=checks * inc,
                k8_att_min=checks * inc * (p["k8_fg_cov"] * p["k8_min_fg"] + (1 - p["k8_fg_cov"]) * p["k8_min_hh"]))

def sim_day(p, r, r2=None):
    W = sum(PROFILE); mean_p = W / len(PROFILE)
    prof = [(1 - p["flatten"]) * w + p["flatten"] * mean_p for w in PROFILE]
    D = p["demand"] * (1 + p["newc"] * p["ret"] * p["chg"])   # retained customers return
    arr = []
    for h in range(OPEN_H):
        for _ in range(poisson(D * prof[h] / W, r)):
            arr.append(h * 60 + r() * 60)
    prm = [0] * len(arr)   # 0 walk-in, 1 K8 prompted now (gated), 2 K8 booked off-peak
    if p.get("extra", 0) > 0:   # own random stream: common random numbers
        for _ in range(poisson(p["extra"], r2)):
            arr.append(r2() * OPEN_H * 60); prm.append(1)
    if p.get("extra_book", 0) > 0:
        for _ in range(poisson(p["extra_book"], r2)):
            h = OFFPEAK[min(len(OFFPEAK) - 1, int(r2() * len(OFFPEAK)))]
            arr.append(h * 60 + r2() * 60); prm.append(2)
    if p.get("engage", 0) > 0:   # K9 Engage offers: steered to quiet hours if booking (K7) is live, else follow the day
        for _ in range(poisson(p["engage"], r2)):
            if p["booked"] >= 0.2:
                h = OFFPEAK[min(len(OFFPEAK) - 1, int(r2() * len(OFFPEAK)))]
            else:
                u = r2() * sum(prof); h = 0
                while h < OPEN_H - 1 and u > prof[h]: u -= prof[h]; h += 1
            arr.append(h * 60 + r2() * 60); prm.append(3)
    order = sorted(range(len(arr)), key=lambda i: arr[i])
    arr = [arr[i] for i in order]; prm = [prm[i] for i in order]
    mean_svc = sum(p["steps"]) + p["attach"] * p["addon_min"] + p["comeback"] * p["cb_min"]
    free = [0.0] * BAYS_SITE; starts = []
    o = dict(arrivals=len(arr), served=0, balked=0, attached=0, comebacks=0, busy=0.0, wait=0.0,
             wait10=0, qmin=[0.0] * OPEN_H, bh=[0] * OPEN_H, sh=[0] * OPEN_H, prompted=0)
    for a, pr in zip(arr, prm):
        q = r2 if pr else r
        pat = -p["patience"] * math.log(1 - q())
        svc = sum(tri(q(), 0.85 * m, m, 1.5 * m) for m in p["steps"])
        att = q() < p["attach"]; cb = q() < p["comeback"]; bk = q() < p["booked"] or pr == 2
        if att: svc += p["addon_min"]
        if cb: svc += p["cb_min"]
        j = min(range(BAYS_SITE), key=lambda i: free[i])
        if pr == 1 and p["k8_gate"] and free[j] > a:   # prompt is only shown when a bay is free
            o["arrivals"] -= 1; continue
        if free[j] <= a:
            st = a
        else:
            nq = sum(1 for s in starts if s > a)
            if not bk and (free[j] - a) + nq * mean_svc / BAYS_SITE > pat:   # sees the job in progress + queue ahead
                o["balked"] += 1; o["bh"][int(a // 60)] += 1; continue
            st = free[j]
        free[j] = st + svc; starts.append(st)
        o["served"] += 1; o["prompted"] += pr > 0; o["sh"][min(OPEN_H - 1, int(st // 60))] += 1; o["attached"] += att; o["comebacks"] += cb; o["busy"] += svc
        w = st - a; o["wait"] += w; o["wait10"] += w > 10
        for h in range(OPEN_H):   # minutes spent queuing in each hour
            ov = min(st, (h + 1) * 60) - max(a, h * 60)
            if ov > 0: o["qmin"][h] += ov
    return o

def run(on, days=400, seed=20261127, adopt=None):
    p = build(on, adopt); r = mulberry32(seed); r2 = mulberry32(seed + 7919)
    T = None
    for _ in range(days):
        o = sim_day(p, r, r2)
        if T is None: T = {k: (list(v) if isinstance(v, list) else v) for k, v in o.items()}
        else:
            for k, v in o.items():
                if isinstance(v, list): T[k] = [x + y for x, y in zip(T[k], v)]
                else: T[k] += v
    n = days; sites = BAYS_NET / BAYS_SITE
    s = T["served"] / n
    rev_site = (T["served"] * p["ticket"] + T["attached"] * p["addon"]) / n
    res = dict(cycle=sum(p["steps"]), arrivals=T["arrivals"] / n, served=s, balk=T["balked"] / T["arrivals"],
               util=T["busy"] / n / (BAYS_SITE * OPEN_H * 60), wait=T["wait"] / T["served"],
               wait10=T["wait10"] / T["served"], attach=T["attached"] / T["served"],
               cb=T["comebacks"] / n, queue=[q / n / 60 for q in T["qmin"]], bh=[b / n for b in T["bh"]], sh=[x / n for x in T["sh"]], prompted=T["prompted"] / n)
    res["rev"] = rev_site * sites * 365 / 1e6
    res["gp"] = res["rev"] * p["margin"] - T["comebacks"] / n * p["cb_cost"] * sites * 365 / 1e6
    res["jobs_yr"] = s * sites * 365
    res["k8_checks"] = p.get("k8_checks", 0.0); res["k8_att_h"] = p.get("k8_att_min", 0.0) / 60
    return res

if __name__ == "__main__":
    ALL = CORE
    cur, fut = run([]), run(ALL)
    def show(t, r_):
        print(f"{t:8s} cycle {r_['cycle']:.1f} min | arrivals {r_['arrivals']:.1f}/site-day | served {r_['served']:.1f} | "
              f"balk {r_['balk']:.1%} | util {r_['util']:.1%} | wait {r_['wait']:.1f} min | >10min {r_['wait10']:.1%} | "
              f"attach {r_['attach']:.1%} | rev AED {r_['rev']:.1f} m | GP AED {r_['gp']:.1f} m")
    show("Current", cur); show("Future", fut)
    d = fut["gp"] - cur["gp"]
    print(f"GP uplift AED {d:.1f} m/yr = {d/NFR_LTM_GP:.1%} of LTM NFR GP; jobs +{fut['jobs_yr']-cur['jobs_yr']:,.0f}/yr")
    print("\nWaterfall (added cumulatively in order K1..K8):")
    prev, on = cur, []
    for k in ALL:
        on.append(k); r_ = run(on)
        print(f"  {k} {KAIZEN[k][0]:48s} +AED {r_['gp']-prev['gp']:5.1f} m  (cycle {r_['cycle']:.1f}, balk {r_['balk']:.1%})")
        prev = r_
    print("\nStand-alone (each kaizen alone vs current):")
    for k in ALL:
        print(f"  {k} +AED {run([k])['gp']-cur['gp']:5.1f} m")
    print("\nSensitivity (demand, patience) -> full-kaizen GP uplift:")
    for dem in (14, 18, 24):
        for pat in (8, 15, 25):
            BASE.update(demand=dem, patience=pat)
            c, f = run([]), run(ALL)
            print(f"  demand {dem} patience {pat}: current util {c['util']:.0%} balk {c['balk']:.0%} -> +AED {f['gp']-c['gp']:.1f} m")
    BASE.update(demand=18.0, patience=15.0)
    print("\nAlready-in-place check (all kaizens; adoption set to low / base / high together):")
    for j, lab in enumerate(["low (little in place)", "base", "high (much in place)"]):
        ad = {k: v[0][j] for k, v in ADOPTION.items()}
        c, f = run([], adopt=ad), run(ALL, adopt=ad)
        print(f"  {lab:22s} current cycle {c['cycle']:.1f} min, balk {c['balk']:.0%} -> +AED {f['gp']-c['gp']:.1f} m")
    ad0 = {k: 0.0 for k in KAIZEN}
    c, f = run([], adopt=ad0), run(ALL, adopt=ad0)
    print(f"  {'nothing in place':22s} current cycle {c['cycle']:.1f} min, balk {c['balk']:.0%} -> +AED {f['gp']-c['gp']:.1f} m  (previous version)")

    print("\nPlaybook value tables: each kaizen on its own, AED m GP/yr (rows: already in place none/base/high; cols: demand 14/18/24)")
    base_ad = {k: v[0][1] for k, v in ADOPTION.items()}
    for k in ALL:
        print(f"  {k} {KAIZEN[k][0]}  [{ADOPTION[k][1]}]")
        for lab, a in (("none", 0.0), ("base", ADOPTION[k][0][1]), ("high", ADOPTION[k][0][2])):
            ad = dict(base_ad, **{k: a}); row = []
            for dem in (14, 18, 24):
                BASE.update(demand=dem)
                row.append(run([k], adopt=ad)["gp"] - run([], adopt=ad)["gp"])
            print(f"     {lab:5s} {a:4.0%}: " + "  ".join(f"{v:5.1f}" for v in row))
    BASE.update(demand=18.0)

    print("\nK8 impact for ADNOC (on its own vs today's network, base 'already in place' 10%):")
    c = run([])
    save = KAIZEN["K8"][2]["conv"]
    def k8(conv=save, now=True, book=True):
        KAIZEN["K8"][2]["conv"] = conv
        keep = (BASE["k8_now"], BASE["k8_book"])
        if not now: BASE["k8_now"] = 0.0
        if not book: BASE["k8_book"] = 0.0
        f = run(["K8"]); BASE["k8_now"], BASE["k8_book"] = keep; KAIZEN["K8"][2]["conv"] = save
        return f
    a = k8(now=False, book=False); b = k8(book=False); full = k8()
    sites = BAYS_NET / BAYS_SITE
    print(f"  a) known-car prompt only           +AED {a['gp']-c['gp']:5.1f} m  (+{a['served']-c['served']:.2f} jobs/site-day)")
    print(f"  b) + first-visit check, bay now    +AED {b['gp']-a['gp']:5.1f} m")
    print(f"  c) + first-visit check, booked     +AED {full['gp']-b['gp']:5.1f} m")
    print(f"  K8 total                           +AED {full['gp']-c['gp']:5.1f} m GP, +AED {full['rev']-c['rev']:.1f} m revenue, "
          f"+{(full['jobs_yr']-c['jobs_yr'])/1e3:.0f}k jobs/yr")
    print(f"  checks {full['k8_checks']:.1f}/site-day, attendant {full['k8_att_h']:.2f} h/site-day, "
          f"opted-in cars ~{full['k8_checks']*BASE['k8_optin']*sites*30/1e3:.0f}k/month at start (falls as the database fills)")
    import random
    rnd = random.Random(20261127); keep = {k: BASE[k] for k in K8_RANGES}; out = []
    c200 = run([], days=200)
    for _ in range(150):   # Monte Carlo over the funnel assumptions (triangular), 200 days each
        BASE.update({k: rnd.triangular(lo, hi, md) for k, (lo, md, hi) in K8_RANGES.items()})
        out.append(run(["K8"], days=200)["gp"] - c200["gp"])
    BASE.update(keep); out.sort()
    q = lambda x: out[int(x * (len(out) - 1))]
    print(f"  Monte Carlo (150 draws): P10 +AED {q(.1):.1f} m | P50 +AED {q(.5):.1f} m | P90 +AED {q(.9):.1f} m")

    print("\nK9 Engage offers (not in the K1-K8 headline):")
    c = run([]); k9 = run(["K9"]); k7 = run(["K7"]); both = run(["K7", "K9"])
    print(f"  K9 alone (offers follow the normal day)  +AED {k9['gp']-c['gp']:5.1f} m, balk {c['balk']:.1%} -> {k9['balk']:.1%}")
    print(f"  K9 on top of K7 (steered to quiet hours) +AED {both['gp']-k7['gp']:5.1f} m, balk {k7['balk']:.1%} -> {both['balk']:.1%}")
    fullp = run(CORE + ["K9"])
    print(f"  K1-K8 + K9                               +AED {fullp['gp']-c['gp']:5.1f} m (K1-K8 alone +AED {run(CORE)['gp']-c['gp']:.1f} m)")
