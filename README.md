# pagespeed-weekly

**Your site's speed, every week, in one CSV: PageSpeed scores and Core Web Vitals, mobile and desktop, plus the 3 fixes that would save the most time.**
Pure Python, no dependency, works from cron, launchd or GitHub Actions.

[![Tests](https://github.com/AxelSportsAI/pagespeed-weekly/actions/workflows/tests.yml/badge.svg)](https://github.com/AxelSportsAI/pagespeed-weekly/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

```text
$ pagespeed-weekly https://axelai.net / /athletes /athlete/carlos-alcaraz /results /press --out reports/
/ mobile: performance 97, LCP 2565 ms
/ desktop: performance 85, LCP 572 ms
/athletes mobile: performance 100, LCP 950 ms
/athlete/carlos-alcaraz mobile: performance 66, LCP 927 ms
...
Top fixes (nothing is applied):
1. Minimize main-thread work [mainthread-work-breakdown]: ~7.2 s saved in total, 0 KiB, 6 runs; pages: /athlete/...
2. Reduce JavaScript execution time [bootup-time]: ~6.6 s saved in total, 0 KiB, 6 runs; mostly www.youtube.com, axelai.net; pages: /athlete/...
3. Render-blocking requests [render-blocking-insight]: ~1.9 s saved in total, 0 KiB, 8 runs; mostly axelai.net; pages: /, /athlete/...
CSV: reports/pagespeed_2026-12-06.csv
```
<sub>A real run on our own site, 6 December 2026 (8 pages, 16 runs; shortened).</sub>

<p align="center">
  🎾⚽🏀 Made for <a href="https://axelai.net/?src=github"><b>Axel Sports AI</b></a>, the AI-powered social network for sports.
  Its first run on our own site (16 runs, 8 pages) found the real culprit on athlete pages in one line:
  embedded video players loaded at page open, ~3 s of JavaScript. That is what the « top fixes » are for.
</p>

## What you get

`pagespeed_YYYY-MM-DD.csv`, one row per page and device:

| column | meaning |
|---|---|
| `performance`, `accessibility`, `best_practices`, `seo` | Lighthouse scores, 0–100 |
| `lcp_ms`, `cls`, `tbt_ms`, `fcp_ms`, `si_ms`, `ttfb_ms` | lab metrics of this run |
| `field_lcp_ms`, `field_inp_ms`, `field_cls`, `field_verdict` | Google's real-user data (CrUX, 75th percentile), when the page has enough traffic |
| `error` | why a run failed, if it did |

`pagespeed_YYYY-MM-DD_fixes.txt`: the three Lighthouse audits that would save the most time **summed over every page**, with the hosts behind them (your own domain, a video embed, an ad script…) and the pages concerned.
It reads Lighthouse 13's `metricSavings` (the newer « insights » audits), not only the older `overallSavingsMs`.

## Install

```bash
pip install git+https://github.com/AxelSportsAI/pagespeed-weekly
```

## A key (free)

Without a key, Google's **shared** keyless quota is often already empty for the day (HTTP 429, « Queries per day »).
Create a free API key for the PageSpeed Insights API (25,000 calls a day,
[how](https://developers.google.com/speed/docs/insights/v5/get-started)) and set `PSI_API_KEY`.
The tool waits 40 s between calls and retries on 429/5xx.

## Every Monday with GitHub Actions

```yaml
# .github/workflows/pagespeed.yml
name: PageSpeed weekly
on:
  schedule: [{ cron: "40 6 * * 1" }]   # Mondays 06:40 UTC
  workflow_dispatch:
jobs:
  speed:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/setup-python@v6
        with: { python-version: "3.12" }
      - run: pip install git+https://github.com/AxelSportsAI/pagespeed-weekly
      - run: pagespeed-weekly https://example.com / /pricing /blog --out reports
        env: { PSI_API_KEY: "${{ secrets.PSI_API_KEY }}" }
      - uses: actions/upload-artifact@v4
        with: { name: pagespeed, path: reports }
```

Or with cron: `40 7 * * 1 PSI_API_KEY=... pagespeed-weekly https://example.com / /pricing --out ~/reports`.

## Tests

```bash
pip install -e ".[test]" && pytest -q
```
The tests run offline on a trimmed real PageSpeed answer (`tests/psi_sample.json`).

## License

MIT © Tennis AI LLC (Axel Sports AI). Issues and pull requests welcome.
