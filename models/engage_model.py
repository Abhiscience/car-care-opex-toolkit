"""Engage by ADNOC -> car care demand. Public figures tagged; rest are triangular assumptions. 20,000 draws, seed 7."""
import numpy as np
rng=np.random.default_rng(7); N=20000
tri=lambda a,b,c: rng.triangular(a,b,c,N)
P=lambda x:np.percentile(x,[10,50,90]).round(2)

# PUBLIC
NF_TXN_9M=40.3; NF_TXN_9M_PRIOR=39.6        # m, Q3 2026 MD&A
CS_REV_9M=812; BASKET=22.7                  # AED m, AED - Q3 2026 MD&A
REWARDS=2.90e6                               # Q3 2026 MD&A
BAYS=184                                     # Nissan MoU release
ENGAGE_GP_5Y_USD=25e6                        # Engage launch release, Jul 2026 (">$25m cumulative GP, 5 yrs")
AED=3.6725
nf_txn_yr=NF_TXN_9M/0.75
cc_lo=(NF_TXN_9M-CS_REV_9M/BASKET)/0.75; cc_hi=(NF_TXN_9M-0.96*CS_REV_9M/BASKET)/0.75
print(f"Non-fuel txns/yr ~{nf_txn_yr:.1f} m; car wash+lube txns/yr ~{cc_lo:.1f}-{cc_hi:.1f} m (derived)")
gap=nf_txn_yr*(0.10-0.019)
print(f"1.9% -> 10% growth = +{gap:.2f} m extra transactions/yr; car care alone would have to grow {gap/cc_hi:.0%}-{gap/cc_lo:.0%}")
print(f"Company target 'double NFR transactions by 2030' (WAM, May 2026) = {2**(1/5)-1:.1%} a year over 5 years\n")

# ASSUMPTIONS - Engage used for ADNOC's OWN car care offers (first-party media)
active=tri(0.40,0.55,0.70)        # share of Rewards members active monthly
not_lube=tri(0.70,0.80,0.90)      # share who don't change oil at ADNOC today
lube_lift=tri(0.01,0.02,0.04)     # incremental share converted per year by targeted 'due for service' ads
changes=tri(1.5,2.0,2.5)          # oil changes / yr
wash_lift=tri(0.02,0.04,0.08)     # incremental members who start washing at ADNOC
washes=tri(4,6,10)                # washes / yr for converted members
nonmem_reach=tri(0.5,1.0,2.0)*1e6 # unique non-member drivers reached via pump screens (m)
nonmem_lift=tri(0.002,0.005,0.01) # share who try a wash or lube
ticket=tri(190,207,230)           # lube ticket (ticket_model.py base 207)
wash_t=tri(25,35,50)              # wash ticket
margin=tri(0.45,0.525,0.60)
# capacity: lube bays 16 h, 30 min job, today 45% used -> cap extra at 75%
cap_extra=BAYS*32*(0.75-0.45)*365
lube=np.minimum(REWARDS*active*not_lube*lube_lift*changes + nonmem_reach*nonmem_lift*0.4*changes, cap_extra)
wash=REWARDS*active*wash_lift*washes + nonmem_reach*nonmem_lift*0.6*washes
txn=lube+wash
rev=(lube*ticket+wash*wash_t)/1e6
gp=rev*margin
# car-care advertisers inside Engage (tyre, battery, insurer, OEM brands)
ad_share=tri(0.10,0.20,0.30)
ad_gp=ENGAGE_GP_5Y_USD*AED/5/1e6*ad_share
print("Engage-driven car care (per year)  P10 / P50 / P90")
print(" extra lube jobs (k) ",P(lube/1e3)); print(" extra washes (k)    ",P(wash/1e3))
print(" extra txns (m)      ",P(txn/1e6)); print(" revenue AED m       ",P(rev)); print(" GP AED m            ",P(gp))
print(" + car-care ad GP AED m",P(ad_gp), f"(Engage avg ~AED {ENGAGE_GP_5Y_USD*AED/5/1e6:.0f} m GP/yr total)")
print(" NFR txn growth added (pp)",P(txn/1e6/nf_txn_yr*100))
# what else is needed to reach 10%
rest=gap*1e6-txn
print(" still to find for 10% (m txns)",P(rest/1e6))
