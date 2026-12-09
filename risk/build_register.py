"""
Risk register builder - ADNOC Distribution car care 24-month growth plan (candidate POV).
Impact score = max(financial band from Monte Carlo exposure, non-financial band).
Financial band on P50 annual GP at risk (AED m): 1 <2 | 2 2-5 | 3 5-15 | 4 15-30 | 5 >30
Likelihood (24-month horizon): 1 <10% | 2 10-30% | 3 30-50% | 4 50-80% | 5 >80%
Score = L x I. RAG: >=15 Red, 8-14 Amber, <=7 Green.
Sort: score desc, then impact desc, then timing (first 90 days < Year 1 < Year 2).
"""
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

exec(open("risk_register_model.py").read())  # same seed, same draws -> metrics in `out`

P = lambda x: float(np.percentile(x, 50))
P10 = lambda x: float(np.percentile(x, 10))
P90 = lambda x: float(np.percentile(x, 90))

def band(gp):
    return 1 if gp < 2 else 2 if gp < 5 else 3 if gp < 15 else 4 if gp < 30 else 5

ex = {}
# Technician coverage gap (model B) -> GP
ex["tech"] = short_frac * upside_rev_net * margin
# Visits flat: utilisation lever (+10pp) only partly lands
ex["visits"] = util_lever * margin * tri(0.5, 0.75, 1.0)
# Change resistance: share of programme GP not scaled in the year
ex["change"] = upside_rev_net * margin * tri(0.2, 0.35, 0.5)
# Nissan direct certified-offer GP
ex["nissan"] = nissan_rev * margin
# Dealer pushback: in-warranty share of Nissan offer lost
ex["dealer"] = nissan_rev * margin * tri(0.3, 0.5, 0.7)
# AutoPro / Emarat respond: lube ticket cut + part of retention lever matched away
lube_rev = base_jobs * ticket / 1e6
ex["autopro"] = (lube_rev * tri(0.02, 0.04, 0.08) + ret_lever * tri(0.2, 0.35, 0.5)) * margin
# Public-data assumptions wrong: downside spread of upside + VIC funnel (P50 - P10 each)
assump_gap = (P(upside_rev_net * margin) - P10(upside_rev_net * margin)) + (P(vic * margin) - P10(vic * margin))
# Wash: 30k subscribers, new-to-ADNOC share 10% instead of planned 30%
ex["wash"] = (( (0.7 * gp_exist + 0.3 * gp_new) - (0.9 * gp_exist + 0.1 * gp_new)) * 12 * 30_000 / 1e6)
# Fix Mate net GP lost by M24
ex["fixmate"] = fm_gross * margin - fm_offset
# Double count of retention inside utilisation
ex["double"] = ret_lever * overlap * margin
# Congestion / balking: share of lube revenue lost to walk-aways at peak
ex["congest"] = lube_rev * tri(0.01, 0.03, 0.06) * margin
# Upsell pressure: repeat rate drops 1-4 pp on retained base
ex["upsell"] = base_jobs * 0.5 * tri(0.01, 0.02, 0.04) * changes * ticket / 1e6 * margin
# VIC funnel GP (the prize put at risk if steering is challenged)
ex["vic"] = vic * margin
# Rewards data: reminder/retention lever halted for a period
ex["privacy"] = ret_lever * margin * tri(0.1, 0.25, 0.5)
# EV / Chinese-brand mix shift: lube jobs per vehicle fall 1-4% over 24 months
ex["mix"] = lube_rev * tri(0.01, 0.02, 0.04) * margin

fin = {k: (P10(v), P(v), P90(v)) for k, v in ex.items()}
fin["assump"] = (None, assump_gap, None)

T = {"First 90 days": 0, "Year 1": 1, "Year 2": 2}

def r(x):
    return f"{x:.1f}"

def rng_txt(k):
    lo, mid, hi = fin[k]
    return f"AED {r(lo)}–{r(hi)} m GP/yr (P10–P90, P50 {r(mid)})"

risks = [
 dict(key="tech", risk="Technician capacity squeeze while certifying 184 bays and upskilling 600+ technicians",
  cat="People",
  cause="MoU commits to certify 184 lube bays and upskill 600+ technicians [PUBLIC: Nissan ME MoU release, 1 May 2026]. Training takes technicians off live bays, and certified technicians become poachable by AutoPro (1,500+ frontline staff) and OEM dealers [PUBLIC: AutoPro releases]. Attrition 10–30%/yr and 60–100% of the 600 certified by M18 [ASSUMPTION].",
  impact=f"Model: covering every bay on every shift needs ~{r(P(min_cert_fte)/1)} certified FTE (P10–P90 {P10(min_cert_fte):.0f}–{P90(min_cert_fte):.0f}); certified still in seat at M18 ~{P(retained):.0f} ({P10(retained):.0f}–{P90(retained):.0f}). Shortfall in {out['p_cert_shortfall']*100:.1f}% of draws. {rng_txt('tech')}; plus one-off training loss AED {r(out['training_rev_loss_oneoff']['p10'])}–{r(out['training_rev_loss_oneoff']['p90'])} m revenue. Non-financial: public MoU commitment at stake.",
  L=4, nonfin=5,
  owner="Head of Car Care Operations, with HR Learning & Development",
  mit="Run certification in waves (≤10–15% of a site's technicians off-bay at once) timed to the hourly demand trough; set the coverage rule as 1 certified lead per bay per shift rather than certifying everyone first; train-the-trainer academy; certification-linked pay step and retention bond; track coverage weekly.",
  ewi="% bay-shifts with a certified lead; cohort pass rate; monthly technician attrition (certified vs not); overtime hours; lube cycle time in training weeks vs control sites.",
  timing="Year 1"),
 dict(key="visits", risk="Growth stays price/mix-led: NFR transactions +1.9% while NFR GP +12.5%",
  cat="Customer",
  cause="9M 2026 UAE non-fuel transactions 40.3 m, +1.9%; NFR gross profit AED 797 m, +12.5% [PUBLIC: Q3 2026 MD&A, 9 Nov 2026]. GP grows ~6.6x faster than visits (implied +10.4% GP per transaction), driven by price, mix and property income.",
  impact=f"The plan's biggest lever (+10 pp bay utilisation ≈ AED 47 m revenue/yr) needs more visits, not more price. If visits stay flat: {rng_txt('visits')}. Price-led growth also pushes price-sensitive customers to Emarat and independents.",
  L=4, nonfin=3,
  owner="Head of Non-Fuel Retail (commercial), with Senior OpEx Manager",
  mit="Make car care visits a headline KPI beside GP; lead with visit-building levers (next-service reminders via ADNOC Rewards' 2.90 m members, fuel-to-service conversion offers) before any further price moves; build a public price-board map vs AutoPro/Emarat.",
  ewi="Quarterly UAE non-fuel transactions YoY (MD&A); car care jobs per site per day; repeat-visit rate; share of reviews mentioning price.",
  timing="First 90 days"),
 dict(key="change", risk="Change resistance at sites: pilot gains do not scale across ~200 car care locations",
  cat="People",
  cause="New SOPs, digital job cards, attach menus and certification land on busy forecourt teams at ~200 locations [PUBLIC: ADNOC car care footprint]; site incentives may reward fuel throughput, not service quality [ASSUMPTION]; OpEx can be seen as an audit function.",
  impact=f"20–50% of programme GP not scaled in the year [ASSUMPTION]: {rng_txt('change')}. Benefits slip 6–12 months; sponsor confidence drops.",
  L=4, nonfin=4,
  owner="Senior OpEx Manager (my role), with Regional Site Operations Managers",
  mit="Co-design SOPs with site managers in Kaizen events; pick pilot sites with willing managers and publish matched-control results; site champion network; leader standard work and a 15-minute daily huddle board; tie part of site incentives to visit, attach and review KPIs.",
  ewi="SOP adherence audit score; digital job-card adoption %; gap between pilot and non-pilot KPIs after rollout; volunteer ideas logged per site.",
  timing="Year 1"),
 dict(key="nissan", risk="Nissan MoU does not convert into a definitive agreement or a scaled programme",
  cat="Partner",
  cause="The MoU is to 'explore' a long-term partnership; local execution runs through Nissan's authorised UAE dealers [PUBLIC: Nissan ME MoU release, 1 May 2026]. Nissan new-car share fell from 14.3% to 12.9% (9M 2025 to 9M 2026) and sales fell 29.1% [PUBLIC: ZigWheels, Nov 2026].",
  impact=f"Direct Nissan-certified offer: {rng_txt('nissan')}. The larger loss is strategic: the certification standard is the template for 2–3 further OEM deals (Chinese brands score 4.13 vs Nissan 2.06 in the OEM fit model) and the rationale for the technician programme.",
  L=3, nonfin=4,
  owner="OEM Partnerships Lead (sponsor: VP Lubricants, Base Oil & Specialties)",
  mit="Agree 3 joint pilot KPIs on 10–15 certified bays; build the certification as ADNOC's own multi-brand standard so its value survives any outcome; run a Chinese-brand pipeline in parallel; describe it as an MoU until a definitive agreement is announced.",
  ewi="No joint pilot live by month 6 of the role; no definitive-agreement announcement ~12–18 months after signing; Nissan monthly UAE share trend; Nissan-owner jobs at certified bays.",
  timing="First 90 days"),
 dict(key="dealer", risk="OEM dealer pushback on warranty: dealers protect in-warranty service and prepaid maintenance",
  cat="Partner",
  cause="Dealers earn from in-warranty service and prepaid maintenance contracts [PUBLIC: dealer websites]; the MoU routes local execution through Nissan's authorised dealers, who attended the signing [PUBLIC: Nissan ME MoU release]. Customers fear voiding warranty at non-dealer sites [ASSUMPTION; verify via review mining].",
  impact=f"Certified offer confined to out-of-warranty cars: {rng_txt('dealer')}. Non-financial: strained OEM and dealer relationships slow the multi-OEM pipeline.",
  L=3, nonfin=4,
  owner="OEM Partnerships Lead",
  mit="Position ADNOC bays as a complement, not a substitute: out-of-warranty cars, highway and remote sites, fleets, dealer overflow; design referral and data-sharing flows with dealers (no assumptions about commercial terms); clear 'warranty-safe' message using OEM-approved oils and parts with a service record the dealer can see.",
  ewi="Dealer participation in pilots; share of certified jobs on in-warranty cars; customer questions and reviews mentioning 'warranty'.",
  timing="Year 1"),
 dict(key="assump", risk="Public-data assumptions prove wrong and priorities are mis-ranked",
  cat="Data",
  cause="Car care is not disclosed separately [PUBLIC: Q3 2026 MD&A]; ticket, cycle time, bay hours, utilisation and VIC fail-to-repair rates are all assumptions in this POV [ASSUMPTION ranges in model].",
  impact=f"Upside spread P90/P10 = {out['upside_p90_p10_ratio']:.2f}x; VIC funnel P90/P10 = {out['vic_p90_p10_ratio']:.1f}x. Downside gap (P50 to P10) ≈ AED {r(assump_gap)} m GP/yr. Risk of sequencing levers wrongly and losing credibility with sponsors.",
  L=4, nonfin=3,
  owner="Senior OpEx Manager (my role)",
  mit="In the first 90 days replace the five most sensitive assumptions with measured data (internal data once in role, plus a 25-site mystery shop); rank validation by sensitivity; tag every number; re-baseline after each quarterly release.",
  ewi="% of model inputs validated; gap between assumed and measured values; quarterly MD&A changes to NFR metrics.",
  timing="First 90 days"),
 dict(key="autopro", risk="AutoPro / Emarat competitive response (price, loyalty, warranty matching)",
  cat="Commercial",
  cause="AutoPro: transactions +18% in 2024, car wash sales +10% in H1 2025, engine and extended warranty, mobile 800 Van, pick-and-drop, Tabby instalments [PUBLIC: ENOC AutoPro release, Oct 2025]. Emarat: free oil change after 6 paid services [PUBLIC: Emarat offer].",
  impact=f"Lube ticket cut 2–8% plus part of the retention lever matched away [ASSUMPTION]: {rng_txt('autopro')}.",
  L=4, nonfin=3,
  owner="Car Care Marketing & Pricing Lead",
  mit="Compete on network convenience and OEM-certified trust, not price; monthly price-board and mystery-shop tracker; pre-agreed response playbook with price floors; differentiate with a warranty-safe certified service.",
  ewi="Competitor price boards and promotions; AutoPro new sites; Google rating gap vs AutoPro; ADNOC repeat rate at sites near competitors.",
  timing="Year 1"),
 dict(key="vic", risk="Inspection-to-repair funnel seen as a conflict of interest",
  cat="Operational",
  cause="37 VICs ran 1,047k first-time tests in 9M 2026 [PUBLIC: Q3 2026 MD&A]. Steering failed cars to own repair bays could be seen as self-dealing by the regulator or customers [ASSUMPTION].",
  impact=f"Funnel prize at risk: {rng_txt('vic')}. Non-financial: regulator action on inspection licences, national-media risk.",
  L=2, nonfin=5,
  owner="Head of Vehicle Inspection, with Legal & Compliance",
  mit="Confirm regulator rules before any design; customer opt-in referral with free choice of garage; strict separation of inspection and repair staff and incentives; SPC on fail rates by centre to detect drift.",
  ewi="Regulator feedback; fail-rate shifts by centre (SPC); complaints mentioning inspection results.",
  timing="First 90 days"),
 dict(key="wash", risk="Car wash subscription cannibalises existing pay-per-wash revenue",
  cat="Commercial",
  cause="Subscriptions are a stated strategy option [PUBLIC: ADNOC Distribution investor page]. Unlimited plans attract the heaviest existing washers first (self-selection) [ASSUMPTION].",
  impact=f"Existing customer who subscribes adds only ~AED {r(out['wash_exist_gp_per_sub_m']['p50'])}/month GP (P10 {r(out['wash_exist_gp_per_sub_m']['p10'])}). At 30k subscribers, if only 10% are new to ADNOC wash instead of 30%: ~AED {r(fin['wash'][1])} m GP/yr lost vs plan; P(net negative) rises to {out['wash_p_negative_newshare_10']*100:.0f}%. Adds 150k–290k washes/yr per 10k subscribers to tunnel load.",
  L=3, nonfin=3,
  owner="Car Wash Category Manager",
  mit="Pilot at matched-control sites; target non-washers and lapsed washers through Rewards data; fair-use cap and off-peak incentives; go/no-go gate of ≥30% subscribers new to ADNOC wash.",
  ewi="Share of subscribers new to ADNOC wash; pay-per-wash revenue at pilot vs control sites; washes per subscriber per month; tunnel queue time.",
  timing="Year 1"),
 dict(key="double", risk="Benefits double-counted across levers (utilisation, retention, attach)",
  cat="Data",
  cause="Retention jobs partly sit inside the +10 pp utilisation lever (20–50% overlap) [ASSUMPTION]; several teams may claim the same uplift.",
  impact=f"Double count AED {r(out['double_count_aed_m']['p10'])}–{r(out['double_count_aed_m']['p90'])} m revenue/yr: {rng_txt('double')}. Credibility with Finance and sponsors.",
  L=3, nonfin=3,
  owner="Senior OpEx Manager (my role), with Finance Business Partner",
  mit="One benefits register signed off by Finance; matched control sites for every pilot; written attribution rules per lever.",
  ewi="Sum of claimed benefits vs reported movement in NFR gross profit; share of benefits with a control group.",
  timing="Year 1"),
 dict(key="congest", risk="Bay and tunnel congestion: longer waits as visit-building works",
  cat="Operational",
  cause="More traffic from reminders, subscriptions, Americana QSRs (14 open, 13 planned for Q4 2026) and The Hub sites [PUBLIC: Q3 2026 MD&A / presentation] into fixed bays and 8 tunnels [PUBLIC: ADNOC car care pages].",
  impact=f"Walk-aways at peak 1–6% of lube revenue [ASSUMPTION]: {rng_txt('congest')}. Wait-time complaints hit ratings and NPS.",
  L=3, nonfin=3,
  owner="Head of Car Care Operations",
  mit="Queueing model per site before demand campaigns; appointment slots in the app; off-peak offers; SMED on lube cycle time; licence-plate recognition to cut check-in.",
  ewi="Mystery-shop wait time; queue length at peak; reviews mentioning 'wait'.",
  timing="Year 1"),
 dict(key="upsell", risk="Attach-rate targets turn into pushy upselling and erode trust",
  cat="Customer",
  cause="A 20% attach target (tyres, batteries, filters, AC) gives frontline staff an incentive to oversell [ASSUMPTION].",
  impact=f"Repeat rate drops 1–4 pp [ASSUMPTION]: {rng_txt('upsell')}. Non-financial: negative reviews and consumer complaints.",
  L=3, nonfin=3,
  owner="Customer Experience Lead",
  mit="Digital vehicle inspection with photos ('show, don't sell'); pair the attach KPI with a complaint/refund guardrail; SPC on attach rate by technician to spot outliers.",
  ewi="Review sentiment on upselling; refund and complaint rate; attach-rate outliers by technician.",
  timing="Year 1"),
 dict(key="privacy", risk="Rewards data use for reminders breaches consent or privacy expectations",
  cat="Data",
  cause="Reminders and win-back use ADNOC Rewards data (2.90 m members) [PUBLIC: Q3 2026 MD&A]; UAE personal data protection law applies [PUBLIC: UAE PDPL].",
  impact=f"Retention campaigns paused for a period: {rng_txt('privacy')}. Non-financial: regulatory and brand risk.",
  L=2, nonfin=4,
  owner="ADNOC Rewards Lead, with Data Protection Officer",
  mit="Privacy-by-design review before launch; explicit opt-in for service reminders; frequency caps; consent audit.",
  ewi="Opt-out and unsubscribe rate; consent coverage of target list; complaints about messages.",
  timing="First 90 days"),
 dict(key="fixmate", risk="Fix Mate: tenant that grows network services, or competitor inside the network",
  cat="Partner",
  cause="Fix Mate runs 4 car care outlets on ADNOC sites as a tenant [PUBLIC: Q3 2026 MD&A]; overlapping services on the same forecourt can split demand and confuse customers.",
  impact=f"If it scales to 4–20 outlets and displaces 2–12 ADNOC jobs/day each [ASSUMPTION]: {rng_txt('fixmate')} by month 24, net of tenant income.",
  L=4, nonfin=2,
  owner="Head of Property Management, with Car Care Commercial Lead",
  mit="In the first 90 days, map service overlap at host sites; agree a carve-out (Fix Mate takes services ADNOC does not offer, ADNOC keeps lube, wash and tyres); compare ADNOC jobs at host vs matched control sites.",
  ewi="ADNOC lube jobs/day at Fix Mate host sites vs control (difference-in-differences); Fix Mate outlet count in each MD&A; price-board overlap.",
  timing="First 90 days"),
 dict(key="mix", risk="Parc shift to Chinese brands and EVs reduces lube demand per vehicle",
  cat="Commercial",
  cause="Chinese brands ~17.5% of new sales in H1 2025; Jetour +21.3% and BYD into the top 5 in 2026 [PUBLIC: ArabGT; ZigWheels]; E2GO 433 charge points [PUBLIC: Q3 2026 MD&A].",
  impact=f"Lube jobs per vehicle fall 1–4% over 24 months [ASSUMPTION]: {rng_txt('mix')}.",
  L=3, nonfin=2,
  owner="Strategy / OEM Partnerships Lead",
  mit="Sign Chinese-brand OEM partners next; build EV-safe services (tyres, AC, wash, battery health checks) at E2GO sites.",
  ewi="Monthly brand share; EV share of new registrations; jobs per vehicle at sites near E2GO chargers.",
  timing="Year 2"),
]

for x in risks:
    x["fin_band"] = band(fin[x["key"]][1])
    x["I"] = max(x["fin_band"], x["nonfin"])
    x["score"] = x["L"] * x["I"]
    x["rag"] = "Red" if x["score"] >= 15 else "Amber" if x["score"] >= 8 else "Green"

risks.sort(key=lambda x: (-x["score"], -x["I"], T[x["timing"]], -x["L"]))
for i, x in enumerate(risks, 1):
    x["id"] = f"R{i:02d}"

for x in risks:
    print(x["id"], x["key"], "L", x["L"], "I", x["I"], f"(fin {x['fin_band']} / non-fin {x['nonfin']})",
          "P50 GP", round(fin[x["key"]][1], 1), "->", x["score"], x["rag"], x["timing"])

json.dump([{k: v for k, v in x.items()} for x in risks], open("register.json", "w"), indent=1)
json.dump({k: [None if v is None else round(v, 2) for v in t] for k, t in fin.items()},
          open("exposures.json", "w"), indent=1)

# ---------------- 5x5 heat map
STATUS = {"Red": "#dc3c3d", "Amber": "#fbb315", "Green": "#0aac23"}
TEXT, TEXT2 = "#191919", "#666666"
fig, ax = plt.subplots(figsize=(11, 8.2), dpi=200)
for L_ in range(1, 6):
    for I_ in range(1, 6):
        s = L_ * I_
        rag = "Red" if s >= 15 else "Amber" if s >= 8 else "Green"
        ax.add_patch(Rectangle((L_ - 0.5 + 0.02, I_ - 0.5 + 0.02), 0.96, 0.96,
                               facecolor=STATUS[rag], alpha=0.16, edgecolor="white", linewidth=2))
        ax.text(L_ + 0.44, I_ - 0.44, str(s), ha="right", va="bottom", fontsize=8, color=TEXT2)
cells = {}
for x in risks:
    cells.setdefault((x["L"], x["I"]), []).append(x)
for (L_, I_), xs in cells.items():
    n = len(xs)
    cols = 2 if n > 2 else n
    rows = int(np.ceil(n / cols))
    for j, x in enumerate(xs):
        cx = L_ + (j % cols - (cols - 1) / 2) * 0.42
        cy = I_ + ((rows - 1) / 2 - j // cols) * 0.27
        ax.add_patch(Rectangle((cx - 0.19, cy - 0.11), 0.38, 0.22, facecolor="white",
                               edgecolor=STATUS[x["rag"]], linewidth=2, zorder=3))
        ax.text(cx, cy, x["id"], ha="center", va="center", fontsize=10, fontweight="bold", color=TEXT, zorder=4)
ax.set_xlim(0.5, 5.5); ax.set_ylim(0.5, 5.5)
ax.set_xticks(range(1, 6)); ax.set_yticks(range(1, 6))
ax.set_xticklabels(["1\nRare\n<10%", "2\nUnlikely\n10–30%", "3\nPossible\n30–50%", "4\nLikely\n50–80%", "5\nAlmost certain\n>80%"], fontsize=9, color=TEXT)
ax.set_yticklabels(["1  <AED 2 m", "2  AED 2–5 m", "3  AED 5–15 m", "4  AED 15–30 m", "5  >AED 30 m"], fontsize=9, color=TEXT)
ax.set_xlabel("Likelihood over 24 months", fontsize=10, color=TEXT)
ax.set_ylabel("Impact (annual GP at risk, or non-financial equivalent)", fontsize=10, color=TEXT)
for s in ax.spines.values(): s.set_visible(False)
ax.tick_params(length=0)
fig.suptitle("Car care growth plan: risks I would manage in the role", x=0.06, ha="left", fontsize=15, color=TEXT, y=0.985)
ax.set_title("15 risks, scored Likelihood × Impact. Public data only; impact anchored to Monte Carlo exposure (50,000 draws).",
             loc="left", fontsize=9.5, color=TEXT2, pad=10)
# legend with labels (status never colour alone)
from matplotlib.patches import Patch
handles = [Patch(facecolor="white", edgecolor=STATUS["Red"], linewidth=2, label="Red  score ≥15"),
           Patch(facecolor="white", edgecolor=STATUS["Amber"], linewidth=2, label="Amber  8–14"),
           Patch(facecolor="white", edgecolor=STATUS["Green"], linewidth=2, label="Green  ≤7")]
ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False, fontsize=9)
SHORT={'tech': 'Technician capacity during certification', 'visits': 'Visits flat (+1.9%) vs GP (+12.5%)', 'change': 'Change resistance at sites', 'nissan': 'Nissan MoU not converting', 'dealer': 'OEM dealer pushback on warranty', 'assump': 'Public-data assumptions wrong', 'autopro': 'AutoPro / Emarat response', 'vic': 'VIC-to-repair conflict of interest', 'wash': 'Wash subscription cannibalisation', 'double': 'Benefits double-counted', 'congest': 'Bay / tunnel congestion', 'upsell': 'Pushy upselling erodes trust', 'privacy': 'Rewards data consent / privacy', 'fixmate': 'Fix Mate: tenant vs competitor', 'mix': 'Chinese-brand / EV parc shift'}
key = "\n".join(f"{x['id']}  {SHORT[x['key']]}" for x in risks)
ax.text(1.02, 0.80, key, transform=ax.transAxes, fontsize=8.6, va="top", ha="left", color=TEXT, linespacing=1.55)
fig.text(0.06, 0.012, "Sources: ADNOC Distribution Q3/9M 2026 MD&A (9 Nov 2026); Nissan Middle East MoU release (1 May 2026); ENOC AutoPro release (Oct 2025); ZigWheels (Nov 2026). "
         "Independent candidate view, not ADNOC data.", fontsize=7, color=TEXT2)
plt.subplots_adjust(left=0.12, right=0.60, top=0.90, bottom=0.12)
plt.savefig("risk_heatmap_5x5.png", facecolor="white")
print("saved")
