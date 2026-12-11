"""M7 status-transition prep: isolated rebuild + recommendation projection.

Rebuilds a full input set (baseline or derived) into a temp SQLite projection and
runs the M4-S3 recommendation filter, reporting counts and target-event state.

Risk-free: writes only to a temp dir under <root>/._m7_sim_tmp/ (deleted after),
never touches any formal data or the current pointer.
"""
import sys, sqlite3, json, tempfile, shutil
from pathlib import Path
from collections import Counter
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chordins_core.pipeline import sqlite_store, recommend, recommendation_filter as rf
from chordins_core.models.event import Event

TODAY_STR = sys.argv[2] if len(sys.argv) > 2 else "2026-12-04"
TARGETS = {"0657d77ad1d46068", "81e69f3fcae92663", "4b72d73821e58a51",
           "0657d77a", "81e69f3f", "4b72d738"}
EXCLUDE = {"c9b8146e999c82c4"}

def run(audit_dir, tag, out, today):
    db = Path(tempfile.mkdtemp(prefix='chordins-m7prep-')) / 'p.sqlite'
    res = sqlite_store.rebuild(audit_dir, db)
    conn = sqlite3.connect(db)
    rows = conn.execute("""
        SELECT e.event_id, e.event_json, o.source
          FROM events e JOIN observations o ON e.latest_obs_id=o.obs_id
         WHERE e.is_recommendable=1 ORDER BY e.event_date, e.start_time""").fetchall()
    full = []
    for fid, jj, source in rows:
        ev = json.loads(jj)
        full.append({"source": source, "event_id": fid, "event_date": ev.get('event_date'),
                     "event_time": ev.get('start_time'), "city": ev.get('city'),
                     "venue": ev.get('venue'), "event_name": ev.get('event_name'),
                     "music_scope": ev.get('music_scope'), "data_status": ev.get('data_status'),
                     "ticket_status": ev.get('ticket_status'), "is_recommendable": 1,
                     "latest_obs_id": None, "program": ev.get('program'),
                     "performers": ev.get('performers'), "source_url": ev.get('source_url')})
    enriched = rf.filter_recommendations(full, today)
    st = Counter(r['recommendation_status'] for r in enriched)
    on_sale = sum(1 for r in enriched if r['recommendation_status']=='INCLUDED' and r['ticket_saleable'])
    print(f"[{tag}] rebuild runs={res.runs_rebuilt} obs={res.observations} proj={res.events_projected}", file=out)
    print(f"[{tag}] recommendable={len(enriched)} status={dict(st)} on_sale_included={on_sale}", file=out)
    # target detail
    for r in enriched:
        if r['event_id'][:8] in {t[:8] for t in TARGETS}:
            print(f"  TGT {r['event_id'][:8]} {r['source']:12s} {r['event_date']} {r['event_time']} "
                  f"scope={r['music_scope']} status={r['data_status']} rec={r['recommendation_status']} "
                  f"saleable={r['ticket_saleable']} url={r['source_url']!r}", file=out)
    # philharmonix must stay out
    for fid, jj, src in conn.execute("SELECT e.event_id,e.event_json,o.source FROM events e JOIN observations o ON e.latest_obs_id=o.obs_id"):
        if fid in EXCLUDE or fid[:8] == "c9b8146e":
            ev = json.loads(jj)
            print(f"  PHIL {fid[:8]} scope={ev.get('music_scope')} status={ev.get('data_status')} "
                  f"rec={ev.get('music_scope')=='CLASSICAL' and ev.get('data_status')=='VERIFIED'}", file=out)
    conn.close()
    try: shutil.rmtree(Path(db).parent, ignore_errors=True)
    except: pass
    return len(enriched), dict(st), on_sale

if __name__ == "__main__":
    audit_dir = Path(sys.argv[1])
    tag = sys.argv[3] if len(sys.argv) > 3 else audit_dir.name
    out = open('._m7_sim_tmp_report.txt', 'w', encoding='utf-8')
    today = rf.local_today('北京')
    today = __import__('datetime').date.fromisoformat(TODAY_STR)
    n, st, osl = run(audit_dir, tag, out, today)
    out.close()
    print(open('._m7_sim_tmp_report.txt', encoding='utf-8').read())
