# Testing and verifying changes

**Tests:** `python3 tests/run.py [name filter]` – regression tests of the data rules below (the agreed examples:
formats, Classified texts, countries/towns, dedupe incl. the Connecticut case, faction merging, Nemesis decklists,
each source's W/D/L/placings on an in-memory database). Plain `assert` functions `test_*` in `tests/test_*.py`,
no framework, no internet, no `data/` – they run on the production Python 3.6 too. Run them after every rule change;
when the user agrees a new rule or example, add it as a test. The git pre-commit hook `hooks/pre-commit` (on via
`git config core.hooksPath hooks`) runs the tests and the `node --check` of both scripts before every commit. A test fixture must be realistic (e.g. every card
copy has its own code, as in UnderworldsDB). There is no linter. Also verify changes by running `generate.py` (it prints event counts per
source, formats, excluded events and every removed duplicate) and checking syntax of the dashboard
with `node --check template/app.js && node --check template/i18n.js` (`node --check` checks only its first file). To look at a dashboard in a browser, serve
`dashboards/` with `python3 -m http.server`; the browser caches `app.js`/`style.css` aggressively – `generate.write_index` therefore adds `?v=<content hash>` to every script,
stylesheet and `favicon.ico` (one icon for every game, 16–64 px PNGs in an ICO) in `index.html` (a template-only change must be regenerated, not just copied, to reach browsers).
