#!/usr/bin/env python3
"""Archive a verified dashboard snapshot into 牛老师's local MR.牛资料库.

Run this only after the online dashboard has been published and verified.
The library hard-links its inputs, so we archive a fresh staging copy instead
of the live project; later dashboard updates can then never alter the archive.
The same report date is archived at most once, making retries safe.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import uuid
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LIB = Path(os.environ.get("MRNIU_LIBRARY", r"D:\DSH\library")).resolve()
STAGING_PARENT = Path(os.environ.get("MRNIU_ARCHIVE_STAGING", r"D:\DSH\.tmp-gjd"))
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))
import vault  # noqa: E402


def load_dashboard() -> dict:
    text = (ROOT / "assets" / "shares-data.js").read_text(encoding="utf-8")
    return json.loads(text[text.find("{") : text.rfind("}") + 1])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", help="report date (YYYY-MM-DD); defaults to data asOf")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    data = load_dashboard()
    asof = data.get("asOf")
    if not isinstance(asof, str) or not re.fullmatch(r"\d{8}", asof):
        raise SystemExit(f"unexpected asOf in shares-data.js: {asof!r}")
    iso = f"{asof[:4]}-{asof[4:6]}-{asof[6:]}"
    report_date = args.date or iso
    title = f"国家队宽基ETF份额看板 {report_date}"

    existing = vault.list_items(title, "", 100).get("items", [])
    duplicate = [x for x in existing if x.get("title") == title]
    if duplicate:
        hit = duplicate[0]
        print(json.dumps({"status": "already_archived", "id": hit["id"], "title": title}, ensure_ascii=False))
        return 0

    required = [ROOT / "index.html", ROOT / "README.md", ROOT / "assets",
                ROOT / "data" / "national-team-etf-shares-history.csv",
                ROOT / "data" / "national-team-etf-shares-latest.csv"]
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        raise SystemExit("missing files for archive: " + ", ".join(missing))

    s = data["summary"]
    note = (
        f"截至{iso}交易所披露的19只宽基ETF总份额：{s['latest']:,.2f}亿份；"
        f"当日{s['dailyDelta']:+,.2f}亿份（{s['dailyPct']:+.2f}%）；"
        f"近20交易日{s['d20Delta']:+,.2f}亿份（{s['d20Pct']:+.2f}%）；"
        f"年内相对2025-12-31 {s['ytdDelta']:+,.2f}亿份（{s['ytdPct']:+.2f}%）。"
        f"线上永久链接：https://paoshanniu.github.io/national-team-etf-shares/ 。"
        "口径：交易所披露的基金总份额观察，是份额净申购/净赎回的代理，"
        "不是中央汇金实际持仓，不等于已确认现金流向，也不构成投资建议。"
        f"归档为发布核验后的静态快照；最新版本以线上看板为准。"
    )
    tags = ["国家队", "ETF", "宽基", "份额", "看板", "汇金系", iso]
    if args.dry_run:
        print(json.dumps({"status": "dry_run", "title": title, "note": note}, ensure_ascii=False, indent=2))
        return 0

    STAGING_PARENT.mkdir(parents=True, exist_ok=True)
    # NB: tempfile.mkdtemp creates a private Windows ACL that the library
    # process cannot write into after hard-linking; use a normal mkdir.
    staging = STAGING_PARENT / f"library-snapshot-{uuid.uuid4().hex[:12]}"
    staging.mkdir(parents=False, exist_ok=False)
    try:
        shutil.copy2(ROOT / "index.html", staging / "index.html")
        shutil.copy2(ROOT / "README.md", staging / "README.md")
        shutil.copytree(ROOT / "assets", staging / "assets")
        (staging / "data").mkdir(parents=True)
        for name in ("national-team-etf-shares-history.csv", "national-team-etf-shares-latest.csv"):
            shutil.copy2(ROOT / "data" / name, staging / "data" / name)
        result = vault.add_bundle(
            title=title,
            paths=[staging / "index.html", staging / "assets", staging / "README.md", staging / "data"],
            kind="研究",
            source="国家队ETF份额看板 · 定时更新",
            tags=tags,
            note=note,
            entry="index.html",
            report_date=report_date,
        )
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    item = vault.get_item(result["id"])
    print(json.dumps({
        "status": "archived",
        "id": result["id"],
        "title": result["title"],
        "files": result["files"],
        "size": result["size"],
        "bundle": result["bundle"],
        "entry": result["entry"],
        "entry_exists": item.get("entry_exists"),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
