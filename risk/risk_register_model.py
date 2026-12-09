"""
ADNOC Distribution car care programme - risk exposure model (v1, 27 Nov 2026)
Extends adnoc_carcare_model.py v3. Public figures from ADNOC Dist Q3/9M 2026 MD&A (9 Nov 2026)
and the Nissan Middle East MoU release (1 May 2026). Everything else is a labelled ASSUMPTION
drawn from a triangular (low, base, high) distribution. 50,000 Monte Carlo draws, seed 42.
"""
import json
import numpy as np

rng = np.random.default_rng(42)
N = 50_000
tri = lambda lo, mode, hi: rng.triangular(lo, mode, hi, N)
pct = lambda x: {k: float(np.percentile(x, p)) for k, p in [("p10", 10), ("p50", 50), ("p90", 90)]}

# ---------------- PUBLIC
BAYS = 184                     # [PUBLIC: Nissan ME MoU release, 1 May 2026]
CERT_TARGET = 600              # [PUBLIC: same - "600+ technicians"]
VIC_TESTS_YR = 1047e3 / 0.75   # [PUBLIC: Q3 MD&A 1,047k fresh tests 9M26] annualised
NFR_LTM_GP = 797 + 276         # [PUBLIC: Q3 MD&A + FY25 MD&A] = 1,073
NFR_MARGIN = 797 / 1417        # [PUBLIC: Q3 MD&A] 56.2%
UAE_PARC = 4.65e6              # [PUBLIC: Salik, end Q3 2025; verified 9 Dec 2026]
FIXMATE_OUTLETS = 4            # [PUBLIC: Q3 MD&A]

out = {}

# ---------------- A. Programme upside (D6) under uncertainty
ticket = tri(180, 207, 245)          # PUBLIC-derived base: ADNOC lube price card (ticket_model.py); range ASSUMPTION
changes = tri(1.5, 2.0, 2.5)         # ASSUMPTION oil changes / vehicle / yr
job_min = tri(25, 30, 40)            # ASSUMPTION job time
op_h = tri(14, 16, 24)               # ASSUMPTION bay hours / day
addon = tri(150, 180, 220)           # ASSUMPTION add-on ticket
margin = tri(0.45, NFR_MARGIN, 0.60) # ASSUMPTION car care GP margin, base = public NFR margin
cap_jobs_day = op_h * 60 / job_min
util_lever = BAYS * cap_jobs_day * 0.10 * 365 * ticket / 1e6
base_jobs = BAYS * cap_jobs_day * 0.55 * 365
attach_lever = base_jobs * 0.20 * addon / 1e6
ret_lever = base_jobs * 0.5 * 0.15 * changes * ticket / 1e6
upside_rev = util_lever + attach_lever + ret_lever
overlap = tri(0.2, 0.35, 0.5)        # ASSUMPTION share of retention jobs already inside the +10pp utilisation
upside_rev_net = upside_rev - ret_lever * overlap
out["upside_rev"] = pct(upside_rev)
out["upside_rev_net_overlap"] = pct(upside_rev_net)
out["upside_gp_net"] = pct(upside_rev_net * margin)
out["double_count_aed_m"] = pct(ret_lever * overlap)
out["upside_gp_share_nfr"] = pct(upside_rev_net * margin / NFR_LTM_GP)
out["upside_p90_p10_ratio"] = float(np.percentile(upside_rev_net, 90) / np.percentile(upside_rev_net, 10))

# ---------------- B. Certified-technician coverage (MoU: 184 bays, 600+ techs)
shifts = op_h / 8                    # 8-h shifts needed per bay-day
work_days = tri(260, 280, 300)       # ASSUMPTION days worked / FTE / yr (rest, leave, training)
min_cert_fte = BAYS * shifts * 365 / work_days        # >=1 certified tech per bay per shift
delivered = CERT_TARGET * tri(0.6, 0.85, 1.0)         # ASSUMPTION share of 600 certified by M18
attrition = tri(0.10, 0.18, 0.30)                     # ASSUMPTION annual attrition (AutoPro/dealers poach)
retained = delivered * (1 - attrition) ** 1.5         # pool still in seat at M18
gap = np.maximum(min_cert_fte - retained, 0)
short_frac = gap / min_cert_fte
out["min_cert_fte"] = pct(min_cert_fte)
out["cert_retained_m18"] = pct(retained)
out["p_cert_shortfall"] = float((gap > 0).mean())
out["cert_gap_fte"] = pct(gap)
out["tech_rev_at_risk"] = pct(short_frac * upside_rev_net)
# training pulls technicians off bays (one-off)
train_h = tri(24, 40, 80)            # ASSUMPTION hours per technician
crew = tri(1.0, 1.5, 2.0)            # ASSUMPTION technicians per job
lost_jobs = CERT_TARGET * train_h / (job_min / 60 * crew)
out["training_rev_loss_oneoff"] = pct(lost_jobs * ticket / 1e6)

# ---------------- C. Wash subscription cannibalisation (per 10,000 subscribers, per year)
p_wash = tri(25, 35, 50)             # ASSUMPTION pay-per-wash price (verify: price boards P3)
vc = tri(5, 8, 12)                   # ASSUMPTION variable cost per wash (water, chemicals, power, labour)
sub = tri(99, 129, 149)              # ASSUMPTION monthly unlimited price
exist_share = tri(0.5, 0.7, 0.9)     # ASSUMPTION share of subscribers who already wash at ADNOC
f0_raw = tri(1.5, 2.5, 4.0)          # ASSUMPTION prior washes / month of existing customers
# Self-selection: an existing customer subscribes only if the plan roughly pays for itself,
# so their prior spend is at least k x the plan price (k<1 = convenience premium accepted)
k = tri(0.8, 0.9, 1.0)               # ASSUMPTION
f0 = np.maximum(f0_raw, k * sub / p_wash)
uplift = tri(1.1, 1.3, 1.6)          # ASSUMPTION frequency increase after subscribing
f_new = tri(1.5, 2.5, 4.0) * uplift
gp_exist = sub - vc * f0 * uplift - f0 * (p_wash - vc)   # incremental GP vs status quo
gp_new = sub - vc * f_new
net_per_sub_m = exist_share * gp_exist + (1 - exist_share) * gp_new
net_10k_yr = net_per_sub_m * 12 * 10_000 / 1e6
out["wash_net_gp_10k_subs"] = pct(net_10k_yr)
out["p_wash_net_negative"] = float((net_10k_yr < 0).mean())
out["wash_exist_gp_per_sub_m"] = pct(gp_exist)
# Lever the programme controls: share of subscribers who are NEW to ADNOC wash.
# Find the new-customer share at which the plan breaks even (median draw, other inputs at base).
for ns in [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]:
    v = (1 - ns) * gp_exist + ns * gp_new
    out[f"wash_net_gp_10k_newshare_{int(ns*100)}"] = pct(v * 12 * 10_000 / 1e6)
    out[f"wash_p_negative_newshare_{int(ns*100)}"] = float((v < 0).mean())
# extra tunnel load from frequency uplift (congestion driver)
out["wash_extra_washes_10k_yr"] = pct(10_000 * 12 * (exist_share * f0 * (uplift - 1) + (1 - exist_share) * f_new))

# ---------------- D. Nissan MoU stalls or narrows
nissan_parc = tri(0.12, 0.15, 0.18)  # ASSUMPTION Nissan share of UAE parc (new-sales share 12.9-14.1%, older parc heavier)
capture = tri(0.005, 0.01, 0.03)     # ASSUMPTION incremental Nissan owners won through certified offer
nissan_rev = UAE_PARC * nissan_parc * capture * changes * ticket / 1e6
out["nissan_rev_at_risk"] = pct(nissan_rev)
out["nissan_share_drop_effect"] = pct(nissan_rev * (1 - 0.129 / 0.141))  # [PUBLIC ZigWheels share 14.1%->12.9%]

# ---------------- E. Fix Mate cannibalisation
disp = tri(2, 6, 12)                 # ASSUMPTION ADNOC-brand jobs/day displaced per Fix Mate outlet
outlets_m24 = tri(4, 10, 20)         # ASSUMPTION outlets by M24 if it keeps scaling
rev_share = tri(0.05, 0.10, 0.15)    # ASSUMPTION rent / revenue share retained by ADNOC (MD&A: moving to rev-share)
fm_ticket = tri(180, 250, 350)       # ASSUMPTION Fix Mate ticket
fm_gross = disp * 365 * outlets_m24 * ticket / 1e6
fm_offset = disp * 365 * outlets_m24 * fm_ticket * rev_share / 1e6
out["fixmate_gross_rev_lost_m24"] = pct(fm_gross)
out["fixmate_net_gp_lost_m24"] = pct(fm_gross * margin - fm_offset)
out["fixmate_today_gross"] = pct(disp * 365 * FIXMATE_OUTLETS * ticket / 1e6)

# ---------------- F. VIC fail-to-repair funnel (data gap)
fail = tri(0.05, 0.10, 0.20)         # ASSUMPTION first-test fail rate (verify: mystery shop P7)
conv = tri(0.05, 0.15, 0.30)         # ASSUMPTION share of fails repaired on ADNOC site
rep_t = tri(250, 450, 800)           # ASSUMPTION repair ticket
vic = VIC_TESTS_YR * fail * conv * rep_t / 1e6
out["vic_funnel_rev"] = pct(vic)
out["vic_p90_p10_ratio"] = float(np.percentile(vic, 90) / np.percentile(vic, 10))

json.dump(out, open("risk_metrics.json", "w"), indent=1)
for k, v in out.items():
    print(f"{k:32s}", {a: round(b, 2) for a, b in v.items()} if isinstance(v, dict) else round(v, 3))
