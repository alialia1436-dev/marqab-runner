"""وزارة العدل — عدادات البوابة اليومية (جهة حكومية): الصفقات العقارية، القضايا الواردة، قضايا التنفيذ الواردة، أعمال التوثيق.

python3 scripts/collect_moj_counters.py           يقرأ اللقطة الحالية ويضيفها إلى السجل (إن تغيّرت)

المصدر (فُحص 15 أكتوبر 2026، 200 من خادمنا، robots.txt للوزارة بلا أي منع):
  https://www.moj.gov.sa/_api/web/lists/GetByTitle('PortalStatictics')/items  (قائمة SharePoint عامة، JSON)
  فيها صف واحد يُحدَّث خلال اليوم: Title = اليوم والوقت (مثل «الخميس 2026/10/15 14:56 PM»)، والأرقام الأربعة.
  المصدر لا يحفظ تاريخًا ⇒ قيمتنا الوحيدة أن نلتقطه بانتظام ونبني السجل بأنفسنا. لم يُحسم بعد هل الأرقام «منذ بداية اليوم»
  أم لآخر 24 ساعة: نحفظ كل لقطة بوقتها كما هي، ولا نستنتج «رقم اليوم» قبل أسبوع من اللقطات المتكررة.

الحفظ: clean/history/moj_counters_snapshots.csv (إضافة فقط، لا حذف ولا تعديل لسطر):
  retrieved_at, source_stamp_ar, source_stamp_en, source_modified, real_estate_deals, incoming_cases, incoming_enforcement, notary_acts
الحالة: data/collect/moj_counters_state.json (jobs.snapshot). داخلي حتى حكم المستشار القانوني؛ الإسناد «المصدر: وزارة العدل».
"""
import csv, datetime, json, os, sys, time
import requests

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
URL = "https://www.moj.gov.sa/_api/web/lists/GetByTitle('PortalStatictics')/items?$top=1&$orderby=ID%20desc"
HDR = {"User-Agent": "DataPulse-collector/1.0 (+https://datapulseactive.com/methodology/)", "Accept": "application/json;odata=nometadata"}
OUT, STATE = "clean/history/moj_counters_snapshots.csv", "data/collect/moj_counters_state.json"
COLS = ["retrieved_at", "source_stamp_ar", "source_stamp_en", "source_modified", "real_estate_deals", "incoming_cases",
        "incoming_enforcement", "notary_acts"]
TZ = datetime.timezone(datetime.timedelta(hours=3))
NOW = lambda: datetime.datetime.now(TZ).isoformat(timespec="seconds")


def main():
    try: st = json.load(open(STATE, encoding="utf-8"))
    except Exception: st = {"jobs": {}}
    j = st["jobs"].setdefault("snapshot", {})
    try:
        last = None
        for i in range(3):
            try:
                r = requests.get(URL, headers=HDR, timeout=60); r.raise_for_status(); break
            except Exception as e:
                last = e; time.sleep(5 * (i + 1))
        else:
            raise last
        v = r.json()["value"][0]
        row = dict(retrieved_at=NOW(), source_stamp_ar=v.get("Title", ""), source_stamp_en=v.get("TitleEn", ""),
                   source_modified=v.get("Modified", ""), real_estate_deals=int(v["RealEstate"]),
                   incoming_cases=int(v["IncomingCases"]), incoming_enforcement=int(v["IncomingEnforcementCases"]),
                   notary_acts=int(v["OutNotaries"]))
    except Exception as e:
        j.update(last_run=NOW(), last_error=str(e)[:300], consecutive_failures=int(j.get("consecutive_failures") or 0) + 1)
        json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1); print("FAIL", e); sys.exit(1)
    new_file = not os.path.exists(OUT)
    prev = None
    if not new_file:
        rows = list(csv.DictReader(open(OUT, encoding="utf-8")))
        prev = rows[-1] if rows else None
    same = prev and prev["source_modified"] == row["source_modified"]
    if not same:
        with open(OUT, "a", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, COLS, lineterminator="\n"); new_file and w.writeheader(); w.writerow(row)
    t = NOW(); j.update(last_run=t, last_success=t, last_error=None, consecutive_failures=0)
    with open(STATE, "w", encoding="utf-8", newline="\n") as fh: json.dump(st, fh, ensure_ascii=False, indent=1); fh.write("\n")
    print("NOTHING_NEW" if same else f"NEW 1 {row['source_stamp_en']} عقار {row['real_estate_deals']}")


if __name__ == "__main__":
    main()
