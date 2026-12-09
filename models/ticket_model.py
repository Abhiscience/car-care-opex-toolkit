"""What a customer pays for an ADNOC lube change, built bottom-up from ADNOC's published price card.
v2 (27 Nov 2026): adds the component breakdown and by-grade bills shown in the 3G + Kaizen simulator.
The deterministic base case here matches the simulator page exactly (AED 219 bill, AED 207 core ticket).

[PUBLIC] adnocdistribution.ae/en/lube-change-services, read 27 Nov 2026:
  Voyager Silver 10W40 AED 79/4L | Silver+Eco 5W30 112/4L | Gold 5W40 153/4L | Gold 0W40 231/4L
  Engine flush AED 239 | Lube change service charge AED 25
  Not published: oil filter price, extra-litre price, VAT treatment.
Everything else is an ASSUMPTION with a low/base/high range.
Run: python3 ticket_model.py
"""
import numpy as np

GRADES = {  # name: (AED per 4 L [PUBLIC], share of jobs [ASSUMPTION low, base, high])
    "Silver 10W40 (5k km)":      (79,  (0.15, 0.25, 0.35)),
    "Silver+Eco 5W30 (10k km)":  (112, (0.25, 0.35, 0.45)),
    "Gold 5W40 (15k km)":        (153, (0.20, 0.30, 0.40)),
    "Gold 0W40 (20k km)":        (231, (0.05, 0.10, 0.15)),
}
SUMP = {4.0: (0.45, 0.55, 0.65), 5.0: (0.20, 0.30, 0.40), 6.5: (0.10, 0.15, 0.20)}  # litres: share [ASSUMPTION]
SERVICE = 25                       # [PUBLIC]
FLUSH = 239                        # [PUBLIC]
FILTER = (20, 30, 45)              # [ASSUMPTION] AED; verify with a receipt at the bay
EXTRA_L_MARKUP = (1.0, 1.1, 1.3)   # [ASSUMPTION] litres beyond 4 L priced at the 4 L-pack rate x markup
FLUSH_ATTACH = (0.02, 0.05, 0.10)  # [ASSUMPTION] share of jobs adding an engine flush


def bill(price4, litres, filt, mk):
    """Core bill for one car: oil (4 L pack + extra litres) + filter + service charge."""
    return price4 + max(0.0, litres - 4) * price4 / 4 * mk + filt + SERVICE


def breakdown(gw, sw, filt, mk, flush):
    """Average bill split into components for a given grade mix gw and engine mix sw (both sum to 1)."""
    prices, litres = [p for p, _ in GRADES.values()], list(SUMP)
    oil4 = sum(g * p for g, p in zip(gw, prices))
    extra = sum(g * s * max(0.0, l - 4) * p / 4 * mk for g, p in zip(gw, prices) for s, l in zip(sw, litres))
    parts = {"Oil, first 4 L pack": oil4, "Extra litres (5 L+ engines)": extra, "Oil filter": filt,
             "Service charge": SERVICE, "Engine flush (attach-weighted)": flush * FLUSH}
    per_grade = {g: sum(s * bill(p, l, filt, mk) for s, l in zip(sw, litres)) for g, (p, _) in GRADES.items()}
    return parts, per_grade


def base_case():
    gw = [s[1] for _, s in GRADES.values()]; sw = [s[1] for s in SUMP.values()]
    parts, per_grade = breakdown(gw, sw, FILTER[1], EXTRA_L_MARKUP[1], FLUSH_ATTACH[1])
    total = sum(parts.values())
    return dict(parts=parts, per_grade=per_grade, total=total,
                core=total - parts["Engine flush (attach-weighted)"], gw=gw, sw=sw)


def monte_carlo(n=20000, seed=20261127):
    rng = np.random.default_rng(seed)
    tri = lambda lo, b, hi: rng.triangular(lo, b, hi, n)
    gw = np.column_stack([tri(*s) for _, s in GRADES.values()]); gw /= gw.sum(1, keepdims=True)
    sw = np.column_stack([tri(*s) for s in SUMP.values()]); sw /= sw.sum(1, keepdims=True)
    filt, mk, fl = tri(*FILTER), tri(*EXTRA_L_MARKUP), tri(*FLUSH_ATTACH)
    prices, litres = np.array([p for p, _ in GRADES.values()]), np.array(list(SUMP))
    oil4 = gw @ prices
    extra = sum(gw[:, i] * (sw * np.maximum(0, litres - 4)).sum(1) * prices[i] / 4 * mk for i in range(len(prices)))
    parts = {"Oil, first 4 L pack": oil4, "Extra litres (5 L+ engines)": extra, "Oil filter": filt,
             "Service charge": np.full(n, float(SERVICE)), "Engine flush (attach-weighted)": fl * FLUSH}
    return parts, sum(parts.values())


TAGS = ["PUBLIC price x ASSUMED grade mix", "PUBLIC price x ASSUMED engine mix", "ASSUMPTION AED 20-45",
        "PUBLIC (ADNOC)", "PUBLIC AED 239 x ASSUMED 2-10% attach"]

if __name__ == "__main__":
    b = base_case()
    print("=== 1. Bill per car, AED (oil + filter AED 30 + AED 25 service; markup x1.1) ===")
    print(f"{'Grade':28s}" + "".join(f"{f'{l:g} L sump':>12s}" for l in SUMP))
    for g, (p, _) in GRADES.items():
        print(f"{g:28s}" + "".join(f"{bill(p, l, 30, 1.1):12.0f}" for l in SUMP))

    print("\n=== 2. Base-case breakdown (matches the simulator page) ===")
    for (k, v), t in zip(b["parts"].items(), TAGS):
        print(f"  {k:32s} AED {v:6.1f}  {v / b['total']:4.0%}  {t}")
    print(f"  {'Total bill':32s} AED {b['total']:6.1f}")
    print(f"  Core ticket (excl. flush) = AED {b['core']:.1f} -> used as kaizen_sim.py lube ticket")
    pub = 1 - b["parts"]["Oil filter"] / b["total"]
    print(f"  Share of the bill priced from ADNOC's published card: {pub:.0%}")
    print("\n  Average bill by grade:")
    for (g, v), w in zip(b["per_grade"].items(), b["gw"]):
        print(f"    {g:28s} jobs {w:4.0%}  AED {v:5.0f}")

    parts, tot = monte_carlo()
    print("\n=== 3. Monte Carlo, 20,000 draws over all ranges ===")
    for (k, v), t in zip(parts.items(), TAGS):
        print(f"  {k:32s} mean {v.mean():5.0f}  P10 {np.percentile(v, 10):5.0f}  P90 {np.percentile(v, 90):5.0f}  "
              f"{v.mean() / tot.mean():4.0%}")
    p10, p50, p90 = np.percentile(tot, [10, 50, 90])
    core = tot - parts["Engine flush (attach-weighted)"]
    print(f"  Total bill: P10 AED {p10:.0f} | P50 {p50:.0f} | P90 {p90:.0f}")
    print(f"  Core ticket: P10 AED {np.percentile(core, 10):.0f} | P50 {np.percentile(core, 50):.0f} | "
          f"P90 {np.percentile(core, 90):.0f}")
    print(f"  Single-car extremes: AED {bill(79, 4, 20, 1):.0f} (Silver, 4 L, cheap filter) to "
          f"AED {bill(231, 6.5, 45, 1.3) + FLUSH:.0f} (Gold 0W40, 6.5 L, with flush)")
    print("\nSo what: oil is ~2/3 of the bill; grade mix (Silver -> Gold) moves revenue per car more than any add-on.")
