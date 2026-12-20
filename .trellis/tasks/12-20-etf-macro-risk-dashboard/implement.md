# Implementation plan

1. [ ] Scaffold the project and its configuration.
   - Add `pyproject.toml` with deps `requests`, `pyyaml` (pandas dropped, see PRD D4), and dev dep `pytest`.
   - Add the package skeleton.
   - Add `config.yaml` with every PRD R2, R3, R6, and R7 value.
2. [ ] Implement `config.py` (load and validate config) and `fred.py` (client that skips "." values, with timeout and retry).
3. [ ] Implement `indicators.py`. It computes these metrics:
   - `chg_3m_bp`
   - `chg_6m_bp`
   - `yoy`
   - 4-week average
   - `pct_above_52w_low`
   - `inverted_24m`
   - `rise_from_6m_low_bp`
4. [ ] Implement `scoring.py`: the generic rule scorer, `curve_score`, and the staleness check.
5. [ ] Implement `composite.py`: the composite rules, anti-flapping, the re-entry counter, and the reason string.
6. [ ] Implement `refresh.py`: the CLI, loading the previous snapshot, and writing `site/snapshot.json`.
7. [ ] Write the tests (AC2) with fixtures. Target every boundary and every branch.
8. [ ] Build `site/index.html`, `app.js`, and `style.css`.
   - Composite light, dimension cards, action checklist, the other two states collapsed, disclaimer.
   - Mobile layout.
9. [ ] Add `.github/workflows/refresh.yml` (AC5).
10. [ ] Write the README (AC6), in Chinese with English commands.

## Validation

- `pytest -q` passes.
- `python -m macrodash.refresh --fixtures tests/fixtures` works offline; it is the fixture mode used to check AC3 and AC4 without a key.
- With `FRED_API_KEY` set, `python -m macrodash.refresh` passes AC1.
- `python -m http.server -d site` serves the page; check it in a browser with no console errors.
- Change one threshold in config, re-run, and confirm the light changes (AC4).

## Risks

- FRED series revisions or renames: one series failing marks that indicator stale and does not crash the run.
- The calibration of the thresholds is judgement-based. Everything is in config, and the user can tune it after observing the dashboard.
