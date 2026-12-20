# ETF macro risk dashboard MVP

## Goal

Give a long-term QQQ / SPY holder one page that answers: "Is this drawdown likely to become a deep, recession-driven bear market?"
The page pulls a small set of macro indicators from FRED and scores each against fixed thresholds. It combines the scores into one of three states:

- 🟢 Green: normal
- 🟡 Yellow: warning, one or more stress signals
- 🔴 Red: defensive, deterioration confirmed across dimensions

The page also shows the position-discipline actions for the current state.

Non-goal: predicting short-term direction or giving buy/sell timing. It is a risk-exposure discipline tool.

## Background

- Greenfield repo: no commits and no app code. `.trellis/spec/` frontend/backend guides are unfilled templates, so there are no project conventions to inherit.
- Indicator framework comes from the prior conversation. Data facts are in `research/fred-data.md`: series IDs, frequencies, no CORS on the FRED API, and which indicators are unavailable.

## Key Decisions

- D1 Tech form: a Python fetch-and-score script writes `snapshot.json`, and a static HTML/JS page renders it. A GitHub Actions daily cron runs the script and deploys to GitHub Pages. `FRED_API_KEY` is stored as a repo secret. There is no server and no on-page parameter editing.
- D2 Thresholds, composite rule, and action text are adopted as drafted below. All of them live in one config file.
- D3 Target allocation (70/30) and the equity range lower bound (55%) are set in config only.
- D4 Implementation notes from 2026-12-20:
  - pandas is dropped and plain Python is used instead, leaving 2 runtime deps.
  - Monthly series use a 100-day staleness limit instead of 75. They are dated the 1st and published 7–8 weeks later, so 75 days would falsely mark core PCE stale before each release.
  - `FRED_API_KEY` is required in practice. The keyless fredgraph.csv fallback is kept but returned 403 in testing.

## Requirements

### R1 Data

Fetch these FRED series and compute the derived values:

- `BAMLH0A0HYM2`, `T10Y3M`, `SAHMREALTIME`, `ICSA`, `DFII10`, `PCEPILFE`, `NFCI`
- Derived values: YoY, n-month change, 4-week average, % above the 52-week low, and whether the curve was inverted within the past 24 months.

### R2 Indicator scoring

Each indicator scores 0 = Green, 1 = Yellow, 2 = Red. A dimension's score is the max of its indicators' scores.

| Dimension | Indicator | Green | Yellow | Red |
|---|---|---|---|---|
| Credit | HY OAS `BAMLH0A0HYM2` | < 4.5% and 3-month change < +100bp | 4.5–6.0% or 3-month change ≥ +100bp | > 6.0% or 3-month change ≥ +200bp |
| Curve | 10Y–3M `T10Y3M` | > 0 and no inversion in past 24 months | currently < 0 | inverted within past 24 months, now > 0, and ≥ +75bp above its 6-month low |
| Labor | Sahm `SAHMREALTIME` | < 0.30 | 0.30–0.49 | ≥ 0.50 |
| Labor | `ICSA` 4-week avg vs. 52-week low | < +15% | +15% to +30% | ≥ +30% |
| Real rates | `DFII10` 6-month change | < +75bp | +75bp to +125bp | ≥ +125bp |
| Inflation | Core PCE YoY (`PCEPILFE`) | < 2.75% | 2.75–3.5% | > 3.5% |
| Fin. conditions | `NFCI` | < −0.20 and 3-month rise < 0.25 | ≥ −0.20 or 3-month rise ≥ 0.25 | > 0 |

Boundary convention: a value exactly at a threshold falls into the worse band.

Curve edge case: the curve sits above 0 with an inversion in the past 24 months, but the Red steepening condition is not met. This scores Yellow, because the post-inversion window is itself a warning.

### R3 Composite state

The composite state is evaluated top-down:

- **Red**: ≥ 2 Red dimensions, or ≥ 4 dimensions at Yellow-or-worse with Credit or Labor at Red.
- **Yellow**: ≥ 2 Yellow-or-worse dimensions, or ≥ 1 Red dimension.
- **Green**: otherwise, meaning no Red dimension and at most 1 Yellow dimension.

Anti-flapping:

- Raising the state takes effect immediately.
- Lowering the state requires the lower raw state on 2 consecutive refreshes.
- The previous state history is read from the last published snapshot.

### R4 Missing data

- An indicator whose fetch fails, or whose latest observation is older than its staleness limit, is marked "stale".
- A stale indicator is excluded from scoring.
- If a whole dimension has no usable indicator, the page shows a data warning. The composite is computed from the remaining dimensions.

### R5 Page

- A large composite light with a one-line reason, for example "Credit Red + Labor Yellow".
- One card per dimension showing the latest value, the threshold bands, the light, and the data date. Stale data is flagged.
- An action and position-discipline checklist for the current state, plus a collapsed view of the other two states' actions.
- Last-updated timestamp and a "not investment advice" disclaimer.
- Usable on mobile width (≥ 360px).

### R6 Config

`config.yaml` holds:

- all thresholds
- the composite rule numbers
- staleness limits
- the allocation numbers
- the action text, in Chinese

No threshold appears in code.

### R7 Action text, adopted

- **Green**: keep the target allocation (70/30 stocks/bonds). Regular DCA continues. Rebalance on the calendar or when drift exceeds 5pp.
- **Yellow**: add no new leverage. Rebalance back to target. Confirm a cash reserve of 6–12 months of living expenses. Don't raise the QQQ share. DCA continues.
- **Red**:
  - Cut equity in tranches to the lower bound of its range (70% → 55%).
  - Bring leverage to zero. Don't go all-cash.
  - Re-entry condition: Credit is back to Yellow or better, and the composite has been Yellow or better for N weeks (N set in config, default 4).

## Acceptance Criteria

- [ ] AC1 `python -m macrodash.refresh` with a valid key writes `site/snapshot.json` from live FRED data, covering every indicator, its score, every dimension, the composite, and the reason.
- [ ] AC2 Unit tests cover:
  - each indicator's Green/Yellow boundary and Yellow/Red boundary
  - the curve un-inversion logic
  - every composite branch: Green, Yellow via 2 Yellow, Yellow via 1 Red, Red via 2 Red, Red via the Credit/Labor clause
  - anti-flapping, both the immediate raise and the 2-refresh lowering
  - stale-data exclusion

  The tests use fixtures and need no network.
- [ ] AC3 Opening `site/index.html` over a local static server shows the composite light, 6 dimension cards, and the actions for the current state, with no console errors.
- [ ] AC4 Changing a threshold in `config.yaml` and re-running the refresh changes the result, with no code edits.
- [ ] AC5 A GitHub Actions workflow runs on a daily cron and on manual dispatch, then publishes `site/` to Pages. This is verified by YAML review. A live run needs the user's repo and secret.
- [ ] AC6 A README documents setup: getting a FRED key, the repo secret, enabling Pages, and how to adjust config.

## Out of Scope (MVP)

- ISM PMI, forward EPS revisions, CAPE / ERP. None has a free API, so this is deferred. A later version may add them as manual inputs.
- Historical backtest or charts, alerts and notifications, brokerage integration, accounts, and on-page parameter editing.
