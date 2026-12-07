"""pagespeed-weekly: PageSpeed Insights scores and Core Web Vitals of a few pages, mobile and desktop, to one CSV,
plus the three fixes that would save the most time across all of them. Pure Python, no dependency.

    pagespeed-weekly https://example.com / /pricing /blog/latest --out reports/

Without a key, Google's shared keyless quota is often empty for the day (HTTP 429). Set PSI_API_KEY (free, 25,000
calls a day: https://developers.google.com/speed/docs/insights/v5/get-started) for reliable weekly runs.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

__version__ = "0.1.0"
API = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
CATEGORIES = ("performance", "accessibility", "best-practices", "seo")
FIELDS = ["page", "device", "performance", "accessibility", "best_practices", "seo", "lcp_ms", "cls", "tbt_ms", "fcp_ms", "si_ms",
          "ttfb_ms", "field_lcp_ms", "field_inp_ms", "field_cls", "field_verdict", "error"]


def run_psi(url: str, strategy: str, key: str | None = None, tries: int = 5, wait: float = 60) -> dict:
    """One PageSpeed Insights run; retries on 429 and 5xx with a growing pause."""
    q = [("url", url), ("strategy", strategy)] + [("category", c) for c in CATEGORIES] + ([("key", key)] if key else [])
    for k in range(tries):
        try:
            req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(q)}", headers={"User-Agent": f"pagespeed-weekly/{__version__}"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:300]
            if e.code == 429 and "per day" in msg and not key:
                raise RuntimeError("Google's keyless quota is empty for today: set PSI_API_KEY (free)") from None
            if e.code in (429, 500, 502, 503) and k < tries - 1:
                time.sleep(wait * (k + 1))
                continue
            raise RuntimeError(f"HTTP {e.code}: {msg}") from None
    raise RuntimeError("no answer")


def row(page: str, device: str, d: dict) -> dict:
    """The CSV row of one run: Lighthouse scores, lab metrics, and Google's field data (CrUX) when there is enough traffic."""
    lh = d.get("lighthouseResult", {})
    cats, audits = lh.get("categories", {}), lh.get("audits", {})
    score = lambda k: round(cats[k]["score"] * 100) if cats.get(k, {}).get("score") is not None else ""
    num = lambda k: audits.get(k, {}).get("numericValue")
    ms = lambda k: round(num(k)) if num(k) is not None else ""
    field = (d.get("loadingExperience") or {}).get("metrics") or {}
    pct = lambda k: field.get(k, {}).get("percentile", "")
    cls_field = pct("CUMULATIVE_LAYOUT_SHIFT_SCORE")
    return {"page": page, "device": device, "performance": score("performance"), "accessibility": score("accessibility"),
            "best_practices": score("best-practices"), "seo": score("seo"), "lcp_ms": ms("largest-contentful-paint"),
            "cls": round(num("cumulative-layout-shift"), 3) if num("cumulative-layout-shift") is not None else "",
            "tbt_ms": ms("total-blocking-time"), "fcp_ms": ms("first-contentful-paint"), "si_ms": ms("speed-index"),
            "ttfb_ms": ms("server-response-time"), "field_lcp_ms": pct("LARGEST_CONTENTFUL_PAINT_MS"),
            "field_inp_ms": pct("INTERACTION_TO_NEXT_PAINT"), "field_cls": round(cls_field / 100, 3) if cls_field != "" else "",
            "field_verdict": (d.get("loadingExperience") or {}).get("overall_category", ""), "error": ""}


def add_costs(costs: dict, page: str, device: str, d: dict) -> None:
    """Adds this run's failing audits to the running total: time saved (Lighthouse 13 metricSavings, or the older
    overallSavingsMs), bytes saved, the pages concerned and the hosts behind them."""
    for k, a in d.get("lighthouseResult", {}).get("audits", {}).items():
        if a.get("score") is None or a["score"] >= 0.9 or a.get("scoreDisplayMode") in ("informative", "notApplicable", "manual"):
            continue
        det = a.get("details") or {}
        items = [i for i in det.get("items") or [] if isinstance(i, dict)]
        gain = det.get("overallSavingsMs") or sum(v for v in (a.get("metricSavings") or {}).values() if isinstance(v, (int, float)))
        size = det.get("overallSavingsBytes") or sum(i.get("wastedBytes") or 0 for i in items)
        if gain <= 0 and size <= 0:
            continue
        c = costs.setdefault(k, {"title": a.get("title", k), "ms": 0, "bytes": 0, "runs": set(), "hosts": {}})
        c["ms"] += gain
        c["bytes"] += size
        c["runs"].add(f"{page} ({device})")
        for i in items:
            u = i.get("url")
            if isinstance(u, str) and u.startswith("http"):
                h = urllib.parse.urlparse(u).netloc
                c["hosts"][h] = c["hosts"].get(h, 0) + (i.get("total") or i.get("wastedBytes") or i.get("wastedMs") or 1)


def top_fixes(costs: dict, n: int = 3) -> list[str]:
    out = []
    for k, c in sorted(costs.items(), key=lambda kv: (kv[1]["ms"], kv[1]["bytes"]), reverse=True)[:n]:
        hosts = ", ".join(h for h, _ in sorted(c["hosts"].items(), key=lambda kv: -kv[1])[:2])
        pages = sorted({r.split(" (")[0] for r in c["runs"]})
        out.append(f"{c['title']} [{k}]: ~{c['ms'] / 1000:.1f} s saved in total, {round(c['bytes'] / 1024)} KiB, {len(c['runs'])} runs"
                   + (f"; mostly {hosts}" if hosts else "") + f"; pages: {', '.join(pages[:4])}")
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pagespeed-weekly", description=__doc__.split("\n\n")[0])
    p.add_argument("site", help="https://example.com")
    p.add_argument("pages", nargs="*", default=["/"], help="paths to test (default: /)")
    p.add_argument("--out", default=".", help="folder for pagespeed_YYYY-MM-DD.csv and the fixes file")
    p.add_argument("--pause", type=float, default=40, help="seconds between calls (default 40)")
    p.add_argument("--devices", default="mobile,desktop")
    a = p.parse_args(argv)
    key = os.environ.get("PSI_API_KEY") or None
    site = a.site.rstrip("/")
    rows, costs = [], {}
    for page in a.pages:
        for device in a.devices.split(","):
            if rows:
                time.sleep(a.pause)
            try:
                d = run_psi(site + page, device, key)
                rows.append(row(page, device, d))
                add_costs(costs, page, device, d)
                print(f"{page} {device}: performance {rows[-1]['performance']}, LCP {rows[-1]['lcp_ms']} ms", flush=True)
            except Exception as e:
                rows.append({"page": page, "device": device, "error": str(e)[:200]})
                print(f"{page} {device}: ERROR {e}", flush=True)
    os.makedirs(a.out, exist_ok=True)
    day = dt.date.today().isoformat()
    path = os.path.join(a.out, f"pagespeed_{day}.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, restval="")
        w.writeheader()
        w.writerows(rows)
    ok = [r for r in rows if not r.get("error")]
    text = [f"{site} — {day} — {len(ok)}/{len(rows)} runs", "Top fixes (nothing is applied):"] + [f"{i}. {t}" for i, t in enumerate(top_fixes(costs), 1)]
    with open(os.path.join(a.out, f"pagespeed_{day}_fixes.txt"), "w") as f:
        f.write("\n".join(text) + "\n")
    print("\n".join(text))
    print("CSV:", path)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
