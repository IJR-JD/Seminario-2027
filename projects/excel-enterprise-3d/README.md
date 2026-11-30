# Excel Enterprise 3D / M0
Prototype for IJR Seminario 2027. Real Excel files control a shared hypothetical factory turn. No personal data.

## Run locally (Windows or Linux)
Install Python 3.10+; from this directory:
```
python -m pip install -r requirements.txt
python server.py
```
Open http://127.0.0.1:8765. For trusted classroom LAN use `python server.py --host 0.0.0.0` and open http://SERVER-IP:8765 on each client; configure firewall if necessary. Do not expose this prototype to public internet. Three.js is loaded from a pinned CDN, or copy the official `three.module.js` from three@0.160.1 into this directory for offline operation.

## Play
Each participant joins the same room code, selects Finance, Operations or Sales, downloads the current XLSX, edits cells B2:B4 as applicable in Excel, saves and uploads it. Data is synchronized by one-second HTTP polling. Download again after a conflict. Use a different room for another team. Only one person should take each role. For example Operations B2=5, B3=`=B2*2`, B4=100; Sales B3=90. Production becomes 100, sales 90, stock 10, cash 13000, profit 3000. Machines and staff count, stock crates, truck count and status light follow the shared state. Inputs are integers within maximums; formula subset supports arithmetic and same-sheet B references, not full Excel. Formula caches are not trusted.

## Model
One hypothetical turn, recalculated from scratch per upload. Production=min(20*machines,10*workers,materials); sold=min(production,demand); costs=700*machines+wage*workers+15*materials; cash=budget-costs+revenue. Currency is fictional. No real business data. No accumulation between revisions. Budget overrun triggers warning, not rejection. One crate per started 10 unsold units; truck per started 20 sold units.

## QA
`python -m unittest -v test_server` runs six tests with real generated XLSX files, formula evaluation, invalid inputs, HTTP uploads, department updates, stale revision, room isolation, and financial alert. Optional `pip install playwright` and `playwright install chromium`, then `python test_browser.py` for two independent browser sessions. In the authoring sandbox Chromium blocked localhost navigation (ERR_BLOCKED_BY_ADMINISTRATOR), and the CDN was unavailable. Browser/WebGL acceptance remains unverified. This is local-server software, not a complete GitHub Pages multiplayer app. No authentication, persistence, private roles or teacher dashboard yet. Room codes are not security credentials. Restart clears sessions; uploads must be repeated to see edits. Test only with synthetic data.
