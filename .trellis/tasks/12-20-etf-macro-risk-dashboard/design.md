# Design: ETF macro risk dashboard MVP

## Layout

```
macrodash/                 # Python package (3.11+)
  config.py                # load + validate config.yaml
  fred.py                  # FRED client (requests), returns pandas Series
  indicators.py            # pure: raw series -> IndicatorValue (value, derived, as_of)
  scoring.py               # pure: IndicatorValue + config -> score 0/1/2
  composite.py             # pure: dimension scores + prev history -> state, reason
  refresh.py               # CLI entry: fetch -> compute -> write site/snapshot.json
config.yaml                # all thresholds, rules, staleness, allocation, action text
site/
  index.html, app.js, style.css   # vanilla JS, no build step
  snapshot.json            # generated (committed only on gh-pages)
tests/
  fixtures/                # canned series JSON
  test_scoring.py, test_composite.py, test_indicators.py
.github/workflows/refresh.yml
pyproject.toml, README.md
```

Dependencies: `requests`, `pandas`, `pyyaml`, `pytest`. The frontend uses no framework, so there is nothing to build.

## Data flow

1. `refresh.py` loads the config.
2. For each indicator, `fred.fetch(id, start=today-3y)` runs. On error, the result is marked stale, and the job continues.
3. `indicators.compute(id, series)` produces an `IndicatorValue`:
   - `value`: the latest raw value
   - `metrics`: a dict of derived values, for example `chg_3m_bp`, `pct_above_52w_low`, `yoy`, `inverted_24m`, `rise_from_6m_low_bp`
   - `as_of`: the date of the latest observation
4. `scoring.score(indicator, metrics, cfg)` returns 0, 1, or 2 and a short reason string. Staleness is checked against `as_of`.
5. Dimension score = max over non-stale indicators. A dimension with every indicator stale gets `null`.
6. `composite.evaluate(dim_scores, history, cfg)` returns `raw_state`, `state`, `reason`, and the updated `history`.
7. The `snapshot.json` contract:
   - `generated_at`
   - `state`, `raw_state`, `reason`
   - `history`: the last N raw states, used for anti-flapping and re-entry weeks
   - `dimensions[]`: `{id, name, score, indicators[{id, name, value, unit, metrics, score, as_of, stale, bands}]}`
   - `actions`: the text for all three states, copied from config
   - `allocation`

   `index.html` fetches `snapshot.json` and renders it. All logic stays in Python, and JS only displays.

## Scoring encoding (config-driven)

Most indicators follow a simple rule of the form "worse if value ≥ threshold". They are configured as a list of rules:

```yaml
credit_hy_oas:
  series: BAMLH0A0HYM2
  dimension: credit
  rules:   # any rule hit -> that level; take max
    - {metric: value, yellow: 4.5, red: 6.0}
    - {metric: chg_3m_bp, yellow: 100, red: 200}
```

The direction is higher = worse, and a value at a threshold is the worse band. NFCI Red is `value > 0`; it is encoded as `red: 0.0` with `red_strict: true` (a per-rule strict flag).

The yield curve has custom logic in `scoring.py` (`curve_score`). Its thresholds come from config:

- `inversion_lookback_months: 24`
- `steepen_red_bp: 75`
- `steepen_window_months: 6`

## Anti-flapping and history

- `history` is a list of `{date, raw_state}` and keeps the last 60 entries.
- The previous snapshot is fetched in CI from the published Pages URL. Locally it is read from `site/snapshot.json` if present.
- If no previous snapshot exists, the state is the raw state.
- Lowering the state requires the last `downgrade_confirmations` (2) raw states to both be ≤ the new level.
- The re-entry hint shows how many weeks Credit has been ≤ Yellow and the composite has been ≤ Yellow, compared with `reentry_weeks` (4).

## CI

`refresh.yml`:

- Triggers: `schedule` daily at 22:00 UTC, after US data releases, plus `workflow_dispatch`.
- Steps:
  1. Set up Python.
  2. Run `pytest`.
  3. Download the previous snapshot from Pages; this step is allowed to fail.
  4. Run `python -m macrodash.refresh`.
  5. Upload `site/` with `actions/upload-pages-artifact`, then `actions/deploy-pages`.

There are no commits back to the repo, so git history stays clean.

## Trade-offs

- Keeping all logic in Python, with JS only rendering, keeps one source of truth and makes it testable. The cost is that the page can't tune parameters live, which was accepted in D1.
- Carrying history inside the published snapshot avoids a database. If a deploy is lost, the history resets, and the only effect is that anti-flapping restarts.
- Single-threshold rules generalise most indicators. The curve gets a bespoke function rather than a complex DSL.

## Rollback

The project is greenfield. Pages serves the last successful deploy, so a failed run leaves the previous dashboard in place.
