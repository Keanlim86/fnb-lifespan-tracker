"""Monthly ACRA F&B (SSIC 56) closure tracker.

Downloads data.gov.sg's "ACRA Information on Corporate Entities" collection (27 CSVs),
compares it with last month's list of live F&B businesses (data/snapshot.json), and
appends that month's closures by age to data/monthly_closures_by_age.csv (+ .xlsx).
"""
import csv, io, json, os, sys, time
from datetime import datetime
import requests

COLLECTION = "https://api-production.data.gov.sg/v2/public/api/collections/2/metadata"
META = "https://api-production.data.gov.sg/v2/public/api/datasets/{}/metadata"
DL = "https://api-open.data.gov.sg/v1/public/api/datasets/{}"
SNAP = "data/snapshot.json"
OUT_CSV = "data/monthly_closures_by_age.csv"
OUT_XLSX = "data/monthly_closures_by_age.xlsx"
COLS = ["month", "period_start", "period_end", "closures", "closures_under_3y", "share_under_3y_pct",
        "age_under_1y", "age_1_to_3y", "age_3_to_5y", "age_5_to_10y", "age_10y_plus",
        "sole_prop_closures", "company_closures", "new_registrations", "missing_from_file",
        "moved_out_of_fnb", "live_now"]

S = requests.Session()
if os.environ.get("DATAGOVSG_API_KEY"):
    S.headers["x-api-key"] = os.environ["DATAGOVSG_API_KEY"]


def get_json(url, tries=5):
    for i in range(tries):
        r = S.get(url, timeout=60)
        if r.status_code == 429:
            time.sleep(10 * (i + 1)); continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("rate limited: " + url)


def is_live(s):
    return s.startswith("Live") or s == "Suspended"


def download(ds_id):
    base = DL.format(ds_id)
    get_json(base + "/initiate-download")
    for _ in range(40):
        p = get_json(base + "/poll-download")
        if (p.get("data") or {}).get("status") == "DOWNLOAD_SUCCESS":
            r = S.get(p["data"]["url"], timeout=300); r.raise_for_status()
            return r.content.decode("utf-8-sig")
        time.sleep(3)
    raise RuntimeError("download failed: " + ds_id)


def write_snapshot(updated, live):
    # one entry per line, sorted, so month-to-month git diffs stay small
    with open(SNAP, "w") as f:
        f.write('{"updated": %s,\n"live": {\n' % json.dumps(updated))
        items = sorted(live.items())
        f.write(",\n".join("%s: %s" % (json.dumps(k), json.dumps(v)) for k, v in items))
        f.write("\n}}\n")


def write_outputs(rows):
    rows = sorted(rows, key=lambda r: r["month"])
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active; ws.title = "Closures by age"
    ws.append(COLS)
    for r in rows:
        ws.append([r[c] if c in ("month", "period_start", "period_end") else (float(r[c]) if c == "share_under_3y_pct" and r[c] not in ("", None) else (int(r[c]) if r[c] not in ("", None) else None)) for c in COLS])
    wb.save(OUT_XLSX)


def main():
    ids = get_json(COLLECTION)["data"]["collectionMetadata"]["childDatasets"]
    updated = get_json(META.format(ids[0]))["data"]["lastUpdatedAt"]
    prev = json.load(open(SNAP)) if os.path.exists(SNAP) else None
    if prev and prev["updated"] == updated:
        print("no new data since", updated); return
    prev_live = prev["live"] if prev else {}
    prev_end = prev["updated"][:10] if prev else None
    found, now_live, new_regs = {}, {}, 0
    for ds in ids:
        text = download(ds)
        for r in csv.DictReader(io.StringIO(text)):
            uen = r.get("uen")
            if not uen: continue
            ssic = r.get("primary_ssic_code") or ""
            status = r.get("entity_status_description") or ""
            if uen in prev_live:
                found[uen] = (status, ssic)
            if ssic.startswith("56") and is_live(status):
                reg = r.get("registration_incorporation_date") or ""
                now_live[uen] = reg + "|" + ("S" if "Sole" in (r.get("entity_type_description") or "") else "C")
                if prev_end and reg > prev_end: new_regs += 1
        print("read", ds, flush=True); time.sleep(1)
    write_snapshot(updated, now_live)
    if not prev:
        print("baseline saved:", updated, len(now_live), "live"); return
    end, start = datetime.fromisoformat(updated), datetime.fromisoformat(prev["updated"])
    mid = start + (end - start) / 2
    row = dict(month=updated[:7], period_start=prev["updated"][:10], period_end=updated[:10], closures=0,
               age_under_1y=0, age_1_to_3y=0, age_3_to_5y=0, age_5_to_10y=0, age_10y_plus=0,
               sole_prop_closures=0, company_closures=0, new_registrations=new_regs,
               missing_from_file=0, moved_out_of_fnb=0, live_now=len(now_live))
    for uen, v in prev_live.items():
        reg, typ = v.split("|")
        f = found.get(uen)
        if not f: row["missing_from_file"] += 1; continue
        if is_live(f[0]):
            if not f[1].startswith("56"): row["moved_out_of_fnb"] += 1
            continue
        row["closures"] += 1
        try:
            age = (mid.replace(tzinfo=None) - datetime.fromisoformat(reg)).days / 365.25
        except ValueError:
            age = 99
        key = ("age_under_1y" if age < 1 else "age_1_to_3y" if age < 3 else "age_3_to_5y" if age < 5
               else "age_5_to_10y" if age < 10 else "age_10y_plus")
        row[key] += 1
        row["sole_prop_closures" if typ == "S" else "company_closures"] += 1
    row["closures_under_3y"] = row["age_under_1y"] + row["age_1_to_3y"]
    row["share_under_3y_pct"] = round(100 * row["closures_under_3y"] / row["closures"], 1) if row["closures"] else ""
    rows = list(csv.DictReader(open(OUT_CSV))) if os.path.exists(OUT_CSV) else []
    rows = [r for r in rows if r["month"] != row["month"]] + [row]
    write_outputs(rows)
    print("added", json.dumps(row))


if __name__ == "__main__":
    sys.exit(main())
