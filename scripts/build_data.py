#!/usr/bin/env python3
"""Build the static data bundle for the national-team ETF shares dashboard.

Input: a JSON snapshot of exchange-disclosed ETF shares (in raw fund shares).
The snapshot is available from the public tracker referenced in README.md.

Usage:
    python scripts/build_data.py --cache _etf_shares_cache.json
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AS_OF = "20261222"
YTD_BASE = "20251231"

# The six baskets are reconstructed from the reference chart. Only 588000 is
# outside the 23-ETF basket described in the public tracker as Huijin's FY2025
# reported holdings; it is kept in the 科创50 basket to match the reference.
CATEGORIES = [
    {
        "id": "sse50", "name": "上证50", "en": "SSE 50", "color": "#2f6f7e", "dot": "#2f6f7e",
        "codes": ["510050", "510100"],
    },
    {
        "id": "csi300", "name": "沪深300", "en": "CSI 300", "color": "#b7863b", "dot": "#b7863b",
        "codes": ["510300", "510310", "510330", "159919"],
    },
    {
        "id": "csi500", "name": "中证500", "en": "CSI 500", "color": "#5d8c83", "dot": "#5d8c83",
        "codes": ["510500", "512500", "159922"],
    },
    {
        "id": "csi1000", "name": "中证1000", "en": "CSI 1000", "color": "#9b7651", "dot": "#9b7651",
        "codes": ["512100", "159845", "560010", "159629"],
    },
    {
        "id": "chinext", "name": "创业板", "en": "ChiNext", "color": "#c4694a", "dot": "#c4694a",
        "codes": ["159915", "159952", "159977"],
    },
    {
        "id": "star50", "name": "科创50", "en": "STAR 50", "color": "#607ba4", "dot": "#607ba4",
        "codes": ["588080", "588050", "588000"],
    },
]

ETFS = [
    ("sse50", "510050", "华夏上证50ETF", True),
    ("sse50", "510100", "易方达上证50ETF", True),
    ("csi300", "510300", "华泰柏瑞沪深300ETF", True),
    ("csi300", "510310", "易方达沪深300ETF", True),
    ("csi300", "510330", "华夏沪深300ETF", True),
    ("csi300", "159919", "嘉实沪深300ETF", True),
    ("csi500", "510500", "南方中证500ETF", True),
    ("csi500", "512500", "华夏中证500ETF", True),
    ("csi500", "159922", "嘉实中证500ETF", True),
    ("csi1000", "512100", "南方中证1000ETF", True),
    ("csi1000", "159845", "华夏中证1000ETF", True),
    ("csi1000", "560010", "广发中证1000ETF", True),
    ("csi1000", "159629", "富国中证1000ETF", True),
    ("chinext", "159915", "易方达创业板ETF", True),
    ("chinext", "159952", "广发创业板ETF", True),
    ("chinext", "159977", "天弘创业板ETF", True),
    ("star50", "588080", "易方达科创50ETF", True),
    ("star50", "588050", "工银瑞信科创50ETF", True),
    ("star50", "588000", "华夏科创50ETF", False),
]

YI = Decimal("100000000")
Q4 = Decimal("0.0001")
Q2 = Decimal("0.01")


def yi(raw) -> Decimal:
    return Decimal(str(raw)) / YI


def r4(v: Decimal) -> float:
    return float(v.quantize(Q4, rounding=ROUND_HALF_UP))


def r2(v: Decimal) -> float:
    return float(v.quantize(Q2, rounding=ROUND_HALF_UP))


def pct(new: Decimal, old: Decimal) -> float:
    if not old:
        return 0.0
    return float(((new / old - Decimal(1)) * Decimal(100)).quantize(Q2, rounding=ROUND_HALF_UP))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True, type=Path)
    args = ap.parse_args()
    raw = json.loads(args.cache.read_text(encoding="utf-8-sig"))
    shares = raw["shares"]
    days = sorted(days for days in shares if days <= AS_OF)
    if days[-1] != AS_OF:
        raise SystemExit(f"Latest date is {days[-1]}, expected {AS_OF}")
    prev_day = days[-2]
    base20 = days[-21]

    totals = {}
    for d in days:
        totals[d] = {
            c["id"]: sum((yi(shares[d].get(code, 0)) for code in c["codes"]), Decimal(0))
            for c in CATEGORIES
        }

    cat_out = []
    for c in CATEGORIES:
        cid = c["id"]
        latest = totals[AS_OF][cid]
        prev = totals[prev_day][cid]
        ybase = totals[YTD_BASE][cid]
        b20 = totals[base20][cid]
        item = dict(c)
        item.update({
            "latest": r4(latest),
            "dailyDelta": r2(latest - prev), "dailyPct": pct(latest, prev),
            "ytdDelta": r2(latest - ybase), "ytdPct": pct(latest, ybase),
            "ytdBase": r4(ybase), "d20Delta": r2(latest - b20), "d20Pct": pct(latest, b20),
            "dayBase": r4(prev), "d20Base": r4(b20),
            "values": [r4(totals[d][cid]) for d in days],
        })
        cat_out.append(item)

    etf_out = []
    for cid, code, name, legacy in ETFS:
        latest = yi(shares[AS_OF][code])
        prev = yi(shares[prev_day][code])
        ybase = yi(shares[YTD_BASE][code])
        b20 = yi(shares[base20][code])
        etf_out.append({
            "indexId": cid, "code": code, "name": name,
            "legacy": legacy,
            "latest": r2(latest),
            "dailyDelta": r2(latest - prev), "dailyPct": pct(latest, prev),
            "ytdDelta": r2(latest - ybase), "ytdPct": pct(latest, ybase),
            "d20Delta": r2(latest - b20), "d20Pct": pct(latest, b20),
        })

    grand = {d: sum(totals[d].values(), Decimal(0)) for d in days}
    total_now = grand[AS_OF]
    total_prev = grand[prev_day]
    total_ytd = grand[YTD_BASE]
    total_b20 = grand[base20]
    summary = {
        "asOf": AS_OF,
        "prev": prev_day,
        "ytdBase": YTD_BASE,
        "base20": base20,
        "first": days[0],
        "tradingDays": len(days),
        "latest": r4(total_now),
        "dailyDelta": r2(total_now - total_prev), "dailyPct": pct(total_now, total_prev),
        "ytdDelta": r2(total_now - total_ytd), "ytdPct": pct(total_now, total_ytd),
        "ytdBaseValue": r4(total_ytd),
        "d20Delta": r2(total_now - total_b20), "d20Pct": pct(total_now, total_b20),
        "d20BaseValue": r4(total_b20),
        "totalValues": [r4(grand[d]) for d in days],
    }

    meta = {
        "asOf": AS_OF,
        "generated": date.today().isoformat(),
        "range": [days[0], days[-1]],
        "dates": [f"{d[:4]}-{d[4:6]}-{d[6:]}" for d in days],
        "categories": cat_out,
        "etfs": etf_out,
        "summary": summary,
        "totalValues": summary.pop("totalValues"),
    }
    out = ROOT / "assets" / "shares-data.js"
    out.write_text(
        "/* Generated by scripts/build_data.py — exchange-disclosed ETF shares, 亿份. */\n"
        "window.NT_DATA = " + json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )

    # History CSV
    hist = ROOT / "data" / "national-team-etf-shares-history.csv"
    with hist.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["日期"] + [c["name"] + "(亿份)" for c in CATEGORIES] + ["六类合计(亿份)"])
        for d in days:
            iso = f"{d[:4]}-{d[4:6]}-{d[6:]}"
            w.writerow([iso] + [f"{totals[d][c['id']]:.4f}" for c in CATEGORIES] + [f"{grand[d]:.4f}"])

    # Latest snapshot CSV (19 ETFs)
    snap = ROOT / "data" / "national-team-etf-shares-latest.csv"
    with snap.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["指数", "基金代码", "ETF简称", "最新份额(亿份)", "单日变动(亿份)", "单日(%)",
                    "近20日变动(亿份)", "近20日(%)", "年内变动(亿份)", "年内(%)", "口径标签"])
        names = {c["id"]: c["name"] for c in CATEGORIES}
        for e in etf_out:
            w.writerow([names[e["indexId"]], e["code"], e["name"], f"{e['latest']:.2f}",
                        f"{e['dailyDelta']:.2f}", f"{e['dailyPct']:.2f}",
                        f"{e['d20Delta']:.2f}", f"{e['d20Pct']:.2f}",
                        f"{e['ytdDelta']:.2f}", f"{e['ytdPct']:.2f}",
                        "2025年报重仓" if e["legacy"] else "2026.10新增观察"])
    print(f"Built {out.relative_to(ROOT)}: {len(days)} dates, {len(cat_out)} categories, {len(etf_out)} ETFs")
    print(f"Summary: {json.dumps({k: v for k, v in summary.items() if not isinstance(v, list)}, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
