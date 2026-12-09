# Car Care OpEx Toolkit

An outside-in operational excellence toolkit for a fuel-retail car care network, built from public data (Q3/9M 2026 disclosures). Not affiliated with or endorsed by ADNOC Distribution.

## What's inside

| Folder | Contents |
|---|---|
| `models/` | `adnoc_carcare_model.py` (v3 base financial model), `ticket_model.py`, `kaizen_sim.py` (Kaizen bay simulator twin, K1–K9), `engage_model.py` (Engage demand) |
| `simulators/` | Standalone HTML: 3G + Kaizen Bay Simulator and Car Care Scenario Simulator |
| `risk/` | `risk_register_model.py`, `build_register.py` (15-risk register and 5x5 heat map) |
| `mystery_shop/` | Mystery-shop programme design and analysis, site plan, scoring template |
| `scorecard/` | Standalone network scorecard (HTML), sample data generator, KPI dictionary |
| `backup_data/` | `public_sources_register.csv` (every public figure with source and date), model and risk outputs, charts, change log |

## Run

Open any `.html` file in a browser. For the Python models, run from the script's own folder:

```bash
pip install numpy pandas scipy matplotlib
python3 models/adnoc_carcare_model.py
```

Author: Abhinav Sharma
