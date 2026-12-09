"""
ADNOC Distribution - Multi-brand Car Care: public-data model
v3 - refreshed 27 Nov 2026 against the latest release: Q3 & 9M 2026 MD&A,
     results presentation and press release (all dated 9 Nov 2026).
All inputs are PUBLIC figures (tagged with source) or clearly labelled ASSUMPTIONS.
Run: python3 adnoc_carcare_model.py   -> prints tables + change log, writes charts/*.png
"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

USD_AED = 3.6725
os.makedirs("charts", exist_ok=True)

BLUE, ORANGE, AQUA, GRAY, RED = "#257de0", "#f47230", "#00b894", "#b8b8b8", "#d64545"
TXT, TXT2 = "#191919", "#666666"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#d0d0d0",
                     "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT2,
                     "axes.spines.top": False, "axes.spines.right": False})

SRC_Q3 = "ADNOC Dist Q3/9M 2026 MD&A, 9 Nov 2026"
SRC_PR = "ADNOC Dist Q3/9M 2026 results presentation, 9 Nov 2026"
SRC_FY25 = "ADNOC Dist Q4/FY 2025 MD&A, 3 Feb 2026"

# ================================================================ 1. PUBLIC FACTS
# Group financials, AED m (primary currency of the MD&A financial summary table)
fin = pd.DataFrame({
    "period":           ["9M 2025", "9M 2026"],
    "gross_profit":     [5095, 6124],      # [PUBLIC: SRC_Q3, financial summary]
    "ebitda":           [3250, 4103],      # [PUBLIC: SRC_Q3]
    "underlying_ebitda":[3051, 3467],      # [PUBLIC: SRC_Q3] excl. inventory & one-offs
    "net_profit":       [2126, 2904],      # [PUBLIC: SRC_Q3] attributable to equity holders
    "inventory_gain":   [234, 762],        # [PUBLIC: SRC_Q3] 9M26 = 568 retail + 193 commercial
}).set_index("period")
fin_usd_reported = {"ebitda": (885, 1117), "underlying_ebitda": (831, 944),
                    "net_profit": (579, 791), "gross_profit": (1387, 1667)}  # [PUBLIC: SRC_PR]

# Q3 2026 standalone, AED m [PUBLIC: SRC_Q3]
q3 = dict(ebitda=1216, underlying=1252, underlying_yoy=0.133, net_profit=818, net_profit_q3_25=811,
          inventory_gain=0)  # Q3 26: +40 retail gains offset by -40 commercial losses

# Non-fuel retail (NFR), AED m [PUBLIC: SRC_Q3 segment tables; FY25 from SRC_FY25]
nfr = dict(gp_9m26=797, gp_9m25=709, gp_q3_26=275, gp_q4_25=276,
           rev_9m26=1417, rev_9m25=1283, rev_q3_26=490, rev_q4_25=500,
           cstore_gp_9m26=306, cstore_gp_9m25=281,       # GCC convenience-store GP (Oasis)
           cstore_rev_9m26=812,                           # GCC convenience-store revenue
           basket_uae_aed=22.7,                           # UAE avg basket (net), 9M26
           nonfuel_txn_9m26_m=40.3, nonfuel_txn_9m25_m=39.6)  # UAE; c-store + car wash + lube

# Network & car-care assets [PUBLIC: SRC_Q3 unless noted]
net = dict(stations_total=1081, stations_uae=570, stations_ksa=264, stations_egypt=247,
           cstores_uae=389, rewards_members_m=2.90, rewards_yoy=0.148,
           vic_centres=37, vic_fresh_tests_9m26_k=1047, vic_fresh_tests_9m25_k=970,
           rental_units=1168, ev_points=433, hubs=8, car_wash_tunnels=8,
           auto_wash_upgraded_share=0.50, fixmate_outlets=4,
           americana_open=14, americana_q4_target=13,
           egypt_lube_sites=230, egypt_car_wash=130)
lube_bays = 184                 # [PUBLIC: Nissan Middle East MoU press release, 1 May 2026]

# UAE market - NOT part of the ADNOC release, carried forward unchanged
uae_parc = 4_650_000            # [PUBLIC: Salik, end Q3 2025 (Khaleej Times); verified 9 Dec 2026]
new_sales_2025 = 335_772        # [PUBLIC: bestsellingcarsblog, FY2025]
brand_share_2025 = {"Toyota": .244, "Nissan": .141, "Chinese brands (est.)": .175}
brand_share_9m26 = {"Toyota": .209, "Nissan": .129}   # [PUBLIC: ZigWheels, 9M 2026]
aftermarket_usd_bn = 7.3        # [PUBLIC: IMARC, 2024]

# ================================================================ 2. PROFIT BRIDGE (AED m)
b25, b26 = fin.loc["9M 2025"], fin.loc["9M 2026"]
d_ebitda = b26.ebitda - b25.ebitda
d_under = b26.underlying_ebitda - b25.underlying_ebitda
d_nonunder = d_ebitda - d_under
d_inv = b26.inventory_gain - b25.inventory_gain
oneoff_25 = (b25.ebitda - b25.underlying_ebitda) - b25.inventory_gain   # derived
oneoff_26 = (b26.ebitda - b26.underlying_ebitda) - b26.inventory_gain
d_oneoff = oneoff_26 - oneoff_25
print("=== 1. EBITDA bridge 9M25 -> 9M26 (AED m) ===")
print(f"Reported EBITDA change      : +{d_ebitda:.0f}  ({d_ebitda/b25.ebitda:.1%})")
print(f"  Underlying (operations)   : +{d_under:.0f}  ({d_under/d_ebitda:.0%} of the change)")
print(f"  Inventory gains delta     : +{d_inv:.0f}")
print(f"  Other one-offs delta      : {d_oneoff:+.0f}  (derived: 9M25 {oneoff_25:+.0f}, 9M26 {oneoff_26:+.0f})")
print(f"  Non-underlying total      : +{d_nonunder:.0f}  ({d_nonunder/d_ebitda:.0%})")
print(f"Underlying EBITDA growth {d_under/b25.underlying_ebitda:.1%} vs reported {d_ebitda/b25.ebitda:.1%}")
print(f"Q3 26 alone: underlying EBITDA AED {q3['underlying']:,} m (+{q3['underlying_yoy']:.1%}, record); "
      f"net profit AED {q3['net_profit']} m vs {q3['net_profit_q3_25']} m (+{q3['net_profit']/q3['net_profit_q3_25']-1:.1%}); "
      f"zero net inventory gain\n")

fig, ax = plt.subplots(figsize=(7.4, 3.8))
base0 = b25.ebitda
steps = [("9M 2025\nEBITDA", base0, 0, GRAY),
         ("Underlying\ngrowth", d_under, base0, BLUE),
         ("Inventory\ngains", d_inv, base0 + d_under, ORANGE),
         ("Other\none-offs", d_oneoff, base0 + d_under + d_inv, RED),
         ("9M 2026\nEBITDA", b26.ebitda, 0, GRAY)]
for i, (lab, h, base, c) in enumerate(steps):
    ax.bar(i, h, bottom=base, color=c, width=0.6, edgecolor="white", linewidth=2)
    top = base + max(h, 0)
    ax.text(i, top + 40, f"{h:+,.0f}" if base else f"{h:,.0f}", ha="center", color=TXT, fontsize=10)
ax.set_xticks(range(len(steps)), [s[0] for s in steps]); ax.set_ylabel("AED million")
ax.set_ylim(0, b26.ebitda * 1.12); ax.yaxis.grid(True, color="#eeeeee"); ax.set_axisbelow(True)
ax.set_title(f"Half of the 9M EBITDA jump is inventory gains; operations add +{d_under/b25.underlying_ebitda:.1%}",
             loc="left", color=TXT, fontsize=11)
fig.text(0.01, 0.01, "Source: ADNOC Distribution Q3/9M 2026 MD&A (9 Nov 2026); one-offs derived as residual",
         fontsize=8, color=TXT2)
fig.tight_layout(rect=(0, .03, 1, 1)); fig.savefig("charts/1_ebitda_bridge.png", dpi=180); plt.close()

# ================================================================ 3. NFR SPLIT (AED m)
nfr_margin_9m = nfr["gp_9m26"] / nfr["rev_9m26"]
nfr_ltm_gp = nfr["gp_9m26"] + nfr["gp_q4_25"]            # Q4 25 + 9M 26
nfr_ltm_rev = nfr["rev_9m26"] + nfr["rev_q4_25"]
oasis_share = nfr["cstore_gp_9m26"] / nfr["gp_9m26"]
rest_26 = nfr["gp_9m26"] - nfr["cstore_gp_9m26"]
rest_25 = nfr["gp_9m25"] - nfr["cstore_gp_9m25"]
print("=== 2. Non-fuel retail 9M 2026 (AED m) ===")
print(f"NFR GP {nfr['gp_9m26']} (+{nfr['gp_9m26']/nfr['gp_9m25']-1:.1%}) on revenue {nfr['rev_9m26']:,} -> gross margin {nfr_margin_9m:.1%}")
print(f"LTM (Q4 25 + 9M 26): GP {nfr_ltm_gp:,} | revenue {nfr_ltm_rev:,}")
print(f"Oasis (GCC c-store) GP {nfr['cstore_gp_9m26']} = {oasis_share:.1%} of NFR GP (+{nfr['cstore_gp_9m26']/nfr['cstore_gp_9m25']-1:.1%})")
print(f"Property + car care + VIC + other GP: {rest_26} vs {rest_25} -> +{rest_26/rest_25-1:.1%} (derived)")
print("Car care is still NOT disclosed separately.\n")

# Derived: UAE car wash + lube transactions = non-fuel txns - c-store txns
# c-store txns ~ GCC c-store revenue / UAE basket. GCC includes 15 KSA stores, so the UAE share of
# revenue is bracketed at 96-100% [ASSUMPTION: 15 of 404 GCC stores, likely lower-volume].
cs_txn_hi = nfr["cstore_rev_9m26"] / nfr["basket_uae_aed"]
cs_txn_lo = cs_txn_hi * 0.96
cc_txn = (nfr["nonfuel_txn_9m26_m"] - cs_txn_hi, nfr["nonfuel_txn_9m26_m"] - cs_txn_lo)
print("=== 3. Derived car-care transaction count (UAE) ===")
print(f"C-store transactions 9M26 ≈ {cs_txn_lo:.1f}-{cs_txn_hi:.1f} m -> car wash + lube ≈ "
      f"{cc_txn[0]:.1f}-{cc_txn[1]:.1f} m in 9M (≈ {cc_txn[0]/0.75:.1f}-{cc_txn[1]/0.75:.1f} m a year)")
print(f"Non-fuel transactions grew only +{nfr['nonfuel_txn_9m26_m']/nfr['nonfuel_txn_9m25_m']-1:.1%} "
      f"vs NFR GP +{nfr['gp_9m26']/nfr['gp_9m25']-1:.1%}: growth is mix/price/property, not footfall")
print(f"VIC fresh tests {net['vic_fresh_tests_9m26_k']:,}k in 9M (+{net['vic_fresh_tests_9m26_k']/net['vic_fresh_tests_9m25_k']-1:.1%}) "
      f"≈ {net['vic_fresh_tests_9m26_k']/0.75/1e3:.2f} m a year run-rate\n")

# ================================================================ 4. CAR CARE SIZING (ASSUMPTIONS)
A = dict(
    oil_changes_per_vehicle_yr=2.1,  # PUBLIC-derived: ~20,800 km/yr (Caltex: 103,900 km on a 5-year-old GCC car) / 10,000 km interval (Toyota, PitStop Arabia); range 1.5-2.5
    ticket_aed=207,                  # PUBLIC-derived: ADNOC lube price card (oil AED 79-231/4 L + AED 25 service) + filter; ticket_model.py; range 180-245
    op_hours=16,                     # ASSUMPTION 14-24: bay operating hours/day (site visit)
    job_minutes=30,                  # ASSUMPTION 25-40: lube job incl. handover (mystery shop, P7)
)
market_jobs = uae_parc * A["oil_changes_per_vehicle_yr"]
bay_capacity = A["op_hours"] * 60 / A["job_minutes"]
print("=== 4. UAE quick-lube market & ADNOC capacity (illustrative) ===")
print(f"Market lube jobs/yr ≈ {market_jobs/1e6:.1f} m ≈ AED {market_jobs*A['ticket_aed']/1e9:.1f} bn")
print(f"Aftermarket (IMARC 2024) ≈ AED {aftermarket_usd_bn*USD_AED:.1f} bn ≈ AED {aftermarket_usd_bn*USD_AED*1e9/uae_parc:,.0f} per vehicle/yr")
rows = []
for util in [0.35, 0.45, 0.55, 0.65, 0.75]:
    jobs = lube_bays * bay_capacity * util * 365
    rows.append({"utilisation": f"{util:.0%}", "jobs_per_bay_day": round(bay_capacity*util, 1),
                 "jobs_yr_k": round(jobs/1e3), "market_share": f"{jobs/market_jobs:.1%}",
                 "lube_revenue_aed_m": round(jobs*A["ticket_aed"]/1e6),
                 "share_of_LTM_NFR_rev": f"{jobs*A['ticket_aed']/1e6/nfr_ltm_rev:.0%}"})
cap = pd.DataFrame(rows)
print(cap.to_string(index=False))
per10 = lube_bays * bay_capacity * 0.10 * 365 * A["ticket_aed"] / 1e6
print(f"=> Every +10 pp bay utilisation on {lube_bays} bays ≈ AED {per10:.0f} m revenue/yr (lube only)\n")

fig, ax = plt.subplots(figsize=(7, 3.4))
ax.bar(cap["utilisation"], cap["lube_revenue_aed_m"], color=BLUE, width=0.55, edgecolor="white", linewidth=2)
for i, v in enumerate(cap["lube_revenue_aed_m"]):
    ax.text(i, v + 5, f"AED {v}m", ha="center", fontsize=9, color=TXT)
ax.set_xlabel(f"Bay utilisation ({lube_bays} lube bays)"); ax.set_ylabel("Lube revenue, AED m / yr")
ax.yaxis.grid(True, color="#eeeeee"); ax.set_axisbelow(True)
ax.set_title(f"Each +10 pp of bay utilisation ≈ AED {per10:.0f}m a year", loc="left", color=TXT, fontsize=11)
fig.text(0.01, 0.01, "Illustrative: 16 h/day, 30-min job, AED 207 ticket (ADNOC price card; hours and job time to validate)", fontsize=8, color=TXT2)
fig.tight_layout(rect=(0, .03, 1, 1)); fig.savefig("charts/2_bay_utilisation.png", dpi=180); plt.close()

# ================================================================ 5. ATTACH-RATE LEVER
attach = pd.DataFrame({"attach_rate": [0.10, 0.20, 0.30], "addon_ticket_aed": [180]*3})  # ASSUMPTION
base_jobs = lube_bays * bay_capacity * 0.55 * 365
attach["addon_revenue_aed_m"] = (base_jobs * attach.attach_rate * attach.addon_ticket_aed / 1e6).round()
print("=== 5. Attach-rate lever at 55% utilisation (add-on AED 180) ===")
print(attach.to_string(index=False), "\n")

# ================================================================ 6. RETENTION LEVER
ret = {}
for r0, r1 in [(0.45, 0.60), (0.45, 0.70)]:   # ASSUMPTION baseline repeat rate 45%
    cohort = base_jobs * 0.5                   # ASSUMPTION half of jobs are first-time customers
    ret[r1] = cohort * (r1 - r0) * A["oil_changes_per_vehicle_yr"] * A["ticket_aed"] / 1e6
    print(f"=== 6. Retention {r0:.0%} -> {r1:.0%}: ≈ AED {ret[r1]:.0f} m extra lube revenue/yr")
print()

# ================================================================ 7. COMBINED UPSIDE vs NFR
upside_rev = per10 + attach.loc[1, "addon_revenue_aed_m"] + ret[0.60]
margins = {"low": 0.45, "base": round(nfr_margin_9m, 3), "high": 0.60}  # base = public 9M26 NFR margin
print("=== 7. Combined illustrative upside (util +10pp, attach 20%, retention 45->60%) ===")
print(f"Revenue ≈ AED {upside_rev:.0f} m/yr")
for k, m in margins.items():
    gp = upside_rev * m
    print(f"  {k:4s} margin {m:.0%}: GP ≈ AED {gp:.0f} m = {gp/nfr_ltm_gp:.1%} of LTM NFR GP (AED {nfr_ltm_gp:,} m)")
print()

# ================================================================ 8. OEM PARTNER PRIORITISATION
oem = pd.DataFrame({
    "brand": ["Toyota", "Nissan (signed MoU)", "Chinese brands (combined est.)"],
    "share_2025": [.244, .141, .175],
    "dealer_network_depth": [5, 4, 2],   # ASSUMPTION 1-5
    "parc_growth": [2, 1, 5],            # ASSUMPTION 1-5
})
oem["new_units_2025"] = (oem.share_2025 * new_sales_2025).round()
oem["partner_fit_score"] = (oem.share_2025/oem.share_2025.max()*5*0.4 + (6-oem.dealer_network_depth)*0.3 + oem.parc_growth*0.3).round(2)
print("=== 8. OEM partnership prioritisation (score 0-5, weights 40/30/30) ===")
print(oem.sort_values("partner_fit_score", ascending=False).to_string(index=False))

fig, ax = plt.subplots(figsize=(7, 3.2))
brands = ["Toyota", "Nissan"]; x = np.arange(2)
ax.bar(x-0.17, [brand_share_2025[b]*100 for b in brands], 0.32, color=GRAY, label="2025", edgecolor="white", linewidth=2)
ax.bar(x+0.17, [brand_share_9m26[b]*100 for b in brands], 0.32, color=BLUE, label="9M 2026", edgecolor="white", linewidth=2)
for xi, b in zip(x, brands):
    ax.text(xi-0.17, brand_share_2025[b]*100+0.4, f"{brand_share_2025[b]:.1%}", ha="center", fontsize=9)
    ax.text(xi+0.17, brand_share_9m26[b]*100+0.4, f"{brand_share_9m26[b]:.1%}", ha="center", fontsize=9)
ax.set_xticks(x, brands); ax.set_ylabel("New-car market share, %"); ax.legend(frameon=False)
ax.set_title("Legacy leaders lose share; Chinese brands (~17.5% in H1 2025) gain", loc="left", color=TXT, fontsize=11)
fig.text(0.01, 0.01, "Sources: bestsellingcarsblog, ZigWheels (9M 2026), Al-Futtaim via ArabGT", fontsize=8, color=TXT2)
fig.tight_layout(rect=(0, .03, 1, 1)); fig.savefig("charts/3_brand_share.png", dpi=180); plt.close()

# ================================================================ 9. NFR composition chart (new)
fig, ax = plt.subplots(figsize=(7, 3.6))
cats =["9M 2025", "9M 2026"]
cs = [nfr["cstore_gp_9m25"], nfr["cstore_gp_9m26"]]; rs = [rest_25, rest_26]
ax.barh(cats, cs, color=BLUE, label="Oasis c-stores (GCC)", edgecolor="white", linewidth=2)
ax.barh(cats, rs, left=cs, color=AQUA, label="Property, car care, VIC, other", edgecolor="white", linewidth=2)
for i in range(2):
    ax.text(cs[i]/2, i, f"{cs[i]}", ha="center", va="center", color="white", fontsize=10)
    ax.text(cs[i]+rs[i]/2, i, f"{rs[i]}", ha="center", va="center", color="white", fontsize=10)
    ax.text(cs[i]+rs[i]+10, i, f"{cs[i]+rs[i]}", va="center", color=TXT, fontsize=10)
ax.set_xlabel("NFR gross profit, AED m"); ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=2, fontsize=8)
ax.set_xlim(0, 900); ax.invert_yaxis()
ax.set_title(f"Non-store NFR lines grew +{rest_26/rest_25-1:.0%}, faster than Oasis (+{nfr['cstore_gp_9m26']/nfr['cstore_gp_9m25']-1:.0%})",
             loc="left", color=TXT, fontsize=11)
fig.text(0.01, 0.01, "Source: ADNOC Distribution Q3/9M 2026 MD&A; non-store = NFR GP minus GCC c-store GP (derived)", fontsize=8, color=TXT2)
fig.tight_layout(rect=(0, .04, 1, 1)); fig.savefig("charts/4_nfr_split.png", dpi=180); plt.close()
print("\nCharts written to ./charts/")

# ================================================================ 10. CHANGE LOG vs v2 (27 Nov 2026 AM)
changes = pd.DataFrame([
    # figure, old value, old source, new value, new source, status
    ("NFR GP 9M26 (AED m)", "797 (H1 522 + Q3 275, summed)", "H1 MD&A + Enterprise", "797", "Q3 MD&A, direct", "Confirmed, now direct"),
    ("Oasis share of NFR GP", ">40% (≥319)", "FAB 2Q26 note", f"{oasis_share:.1%} (306, GCC c-store GP)", "Q3 MD&A", "REVISED down"),
    ("Non-store NFR GP 9M26", "≤478", "derived from FAB", f"{rest_26} (+{rest_26/rest_25-1:.1%} YoY)", "Q3 MD&A, derived", "REVISED up"),
    ("NFR margin", "~56% (Q3 only)", "Enterprise", f"{nfr_margin_9m:.1%} (9M)", "Q3 MD&A", "Confirmed"),
    ("NFR GP denominator", "1,063 (9M ÷ 0.75)", "annualised", f"{nfr_ltm_gp:,} (LTM)", "Q3 + FY25 MD&A", "REVISED method"),
    ("ADNOC Rewards members", "2.8 m (+15%)", "FAB 2Q26 note", "2.90 m (+14.8%)", "Q3 MD&A", "UPDATED"),
    ("Stations UAE / KSA / Egypt", "~569 / 231 / 245", "H1 2026", "570 / 264 / 247 (1,081)", "Q3 MD&A", "UPDATED"),
    ("Vehicle inspections", "~800k/yr (2022)", "old", f"{net['vic_fresh_tests_9m26_k']:,}k fresh tests in 9M (+7.8%), ~1.4 m/yr", "Q3 MD&A", "UPDATED, +75%"),
    ("Rental units", "1,181", "H1 2026", "1,168 occupied/awarded", "Q3 MD&A", "UPDATED"),
    ("EV charge points", "402 (end-2025)", "FY25", "433 (+17.7%)", "Q3 MD&A", "UPDATED"),
    ("The Hub sites", "6 + 5 planned", "FY25", "8 operational, 30 by 2030", "Q3 MD&A", "UPDATED"),
    ("Americana QSRs", "up to 200", "May 2026 PR", "14 open, 13 in Q4", "Q3 MD&A", "UPDATED"),
    ("Car wash tunnels", "n/a", "-", "8; ~50% auto washes upgraded", "Q3 MD&A / pres.", "NEW"),
    ("Fix Mate car care brand", "n/a", "-", "4 outlets (tenant)", "Q3 MD&A", "NEW"),
    ("Non-fuel txns UAE", "n/a", "-", "40.3 m 9M (+1.9%)", "Q3 MD&A", "NEW"),
    ("Car wash + lube txns UAE", "n/a", "-", f"{cc_txn[0]:.1f}-{cc_txn[1]:.1f} m 9M (derived)", "Q3 MD&A, derived", "NEW"),
    ("EBITDA / underlying / NP 9M", "885 / 944 / 791 USD m", "9M PR", "4,103 / 3,467 / 2,904 AED m", "Q3 MD&A", "Confirmed (now AED)"),
    ("Inventory gains 9M", "234 → 762 AED m", "Enterprise", "234 → 762", "Q3 MD&A", "Confirmed"),
    ("Other one-offs (residual)", "not split", "-", f"{oneoff_25:+.0f} → {oneoff_26:+.0f} AED m", "Q3 MD&A, derived", "NEW"),
], columns=["figure", "was", "was_source", "now", "now_source", "status"])
changes.to_csv("change_log_q3_2026.csv", index=False)
print("\n=== 10. Change log vs previous model version ===")
print(changes[["figure", "was", "now", "status"]].to_string(index=False))
