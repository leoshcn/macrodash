# FRED data notes

## API

- Endpoint: `https://api.stlouisfed.org/fred/series/observations?series_id=<ID>&api_key=<KEY>&file_type=json&observation_start=<YYYY-MM-DD>`
- A free key is required (register at fred.stlouisfed.org).
- Missing values come back as the string `"."` and must be skipped.
- The API sends no CORS headers, so it cannot be called from the browser. Fetch it in the Python job instead.

## Series used

| ID | Meaning | Freq | Units | Staleness limit (days) |
|---|---|---|---|---|
| BAMLH0A0HYM2 | ICE BofA US High Yield OAS | daily | percent | 10 |
| T10Y3M | 10Y minus 3M Treasury | daily | percent | 10 |
| SAHMREALTIME | Real-time Sahm rule | monthly | pct points | 100 |
| ICSA | Initial jobless claims, SA | weekly (Thu) | count | 21 |
| DFII10 | 10Y TIPS real yield | daily | percent | 10 |
| PCEPILFE | Core PCE price index | monthly | index → compute YoY | 100 |
| NFCI | Chicago Fed National Financial Conditions | weekly | index (0 = avg) | 21 |

Fetch about 3 years of history. That covers the 24-month inversion lookback, the 52-week claims low, and the 12-month YoY.

## Not available for free (deferred)

- ISM PMI: removed from FRED.
- Forward EPS revisions: FactSet.
- Shiller CAPE: on multpl.com and Shiller's site, but there is no stable API.

Monthly series are dated the 1st of the reference month and published about 7–8 weeks later. A 75-day limit would wrongly mark core PCE as stale just before each release, so monthly series use 100 days.
