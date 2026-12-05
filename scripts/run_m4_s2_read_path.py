"""Offline M4-S2 read-path check over existing NDJSON evidence."""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sqlite3
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "chordin_event_crawler"


def inspect_inputs(inputs):
    runs, fid_rows = defaultdict(list), defaultdict(list)
    for path, expected_source, evidence in inputs:
        header = meta = None
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("type") == "run_header": header = row
            elif row.get("type") == "run_meta": meta = row
            elif row.get("type") == "event":
                ev = row.get("event_json") or {}
                fid = ev.get("event_id")
                if fid:
                    fid_rows[fid].append({"event_id": fid, "source": row.get("source") or ev.get("source") or expected_source,
                        "evidence_level": evidence, "source_file": str(path), "run_id": row.get("run_id"),
                        "seq": row.get("seq"), "event_name": ev.get("event_name"), "event_date": ev.get("event_date"),
                        "start_time": ev.get("start_time"), "city": ev.get("city"), "venue": ev.get("venue")})
        run_id = (header or meta or {}).get("run_id")
        source = (header or meta or {}).get("source") or expected_source
        if run_id: runs[run_id].append({"source": source, "file": str(path)})
    conflicts = {k:v for k,v in runs.items() if len(v)>1}
    groups = [rows for rows in fid_rows.values() if len({r['source'] for r in rows})>1]
    return conflicts, groups


def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w=csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)


def run(inputs, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    conflicts, groups = inspect_inputs(inputs)
    fid_rows=[r for group in groups for r in group]
    fid_fields=["event_id","source","evidence_level","source_file","run_id","seq","event_name","event_date","start_time","city","venue"]
    write_csv(output_dir/"m4_s2_cross_source_fid.csv", fid_rows, fid_fields)
    manifest={"inputs":[{"path":str(p),"source":s,"evidence_level":e} for p,s,e in inputs],
              "run_id_conflicts":conflicts,"cross_source_fid_groups":len(groups),"rebuild":None}
    if conflicts:
        manifest["rebuild"]="STOPPED_RUN_ID_CONFLICT"
        (output_dir/"m4_s2_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
        return manifest
    temp=Path(tempfile.mkdtemp(prefix="chordins-m4-s2-"))
    try:
        inp=temp/"input"; inp.mkdir(); db=temp/"validation.sqlite"
        names=set(); copied=[]
        for p,s,e in inputs:
            name=p.name
            if name.casefold() in names: name=f"{s}_{name}"
            names.add(name.casefold()); shutil.copyfile(p,inp/name)
            copied.append({"source_file":str(p),"temporary_name":name,"source":s,"evidence_level":e})
        if db.exists() or Path(str(db)+".tmp").exists(): raise RuntimeError("temporary DB path unexpectedly exists")
        import sys
        sys.path.insert(0,str(PKG))
        from pipeline import sqlite_store
        result=sqlite_store.rebuild(inp,db)
        uri=db.resolve().as_uri()+"?mode=ro"
        conn=sqlite3.connect(uri,uri=True)
        counts={t:conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("crawl_runs","observations","events")}
        rows=conn.execute("""SELECT e.event_id,e.event_json,e.event_date,e.start_time,e.city,e.venue,e.event_name,
          e.music_scope,e.data_status,e.ticket_status,e.is_recommendable,o.source,e.latest_obs_id
          FROM events e JOIN observations o ON e.latest_obs_id=o.obs_id
          WHERE e.is_recommendable=1 ORDER BY e.event_date,e.start_time,o.source,e.event_id""").fetchall(); conn.close()
        out=[]
        levels={s:e for _,s,e in inputs}
        for row in rows:
            (fid,event_json,date,time,city,venue,name,scope,status,ticket,rec,source,obs)=row
            event=json.loads(event_json)
            has=lambda x: x is not None and str(x).strip()!=""
            out.append(dict(source=source,evidence_level=levels.get(source,"UNKNOWN"),event_id=fid,event_date=date,event_time=time,
              city=city,venue=venue,event_name=name,music_scope=scope,data_status=status,ticket_status=ticket,
              program_has_content=has(event.get("program")),performers_have_content=has(event.get("performers")),
              is_recommendable=rec,latest_obs_id=obs))
        fields=list(out[0]) if out else ["source","evidence_level","event_id","event_date","event_time","city","venue","event_name","music_scope","data_status","ticket_status","program_has_content","performers_have_content","is_recommendable","latest_obs_id"]
        write_csv(output_dir/"m4_s2_recommendable_events.csv",out,fields)
        manifest.update(rebuild="PASS",copied_inputs=copied,counts=counts,recommendable_count=len(out),warnings=[getattr(w,"reason",str(w)) for w in result.warnings])
    finally:
        shutil.rmtree(temp)
    (output_dir/"m4_s2_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    return manifest


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--output-dir",type=Path,default=ROOT/"M4_S2_validation_output"); ap.add_argument("--input",action="append",default=[],help="source=evidence_level=path")
    args=ap.parse_args(); inputs=[]
    for item in args.input:
        source,level,path=item.split("=",2); inputs.append((Path(path),source,level))
    if not inputs:
        for folder,source in [(".phase2_s3_run_20261106T193911","szyyt"),(".phase2_s6_run_20261107T192809","szyyt")]:
            inputs.extend((p,source,"REAL_RUNTIME") for p in sorted((ROOT/folder).glob("*.ndjson")))
    if not inputs: raise SystemExit("No existing NDJSON inputs found")
    print(json.dumps(run(inputs,args.output_dir),ensure_ascii=False,indent=2)); return 0

if __name__=="__main__": raise SystemExit(main())
