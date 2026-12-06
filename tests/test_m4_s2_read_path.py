import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"chordin_event_crawler"))
spec=importlib.util.spec_from_file_location("m4read",ROOT/"scripts"/"run_m4_s2_read_path.py")
m4=importlib.util.module_from_spec(spec); spec.loader.exec_module(m4)

def ndjson(path, source, run_id, fid="F1", date="2030-01-01", *, status="VERIFIED", complete=True):
    event={"event_id":fid,"source":source,"event_name":"Concert","event_date":date,"start_time":"19:00","city":"X","venue":"Hall","music_scope":"CLASSICAL","data_status":status,"ticket_status":"UNKNOWN","program":"","performers":None}
    rows=[{"type":"run_header","run_id":run_id,"source":source},{"type":"event","run_id":run_id,"seq":0,"obs_id":f"{run_id}:0","source":source,"observed_at":date+"T00:00:00+00:00","event_json":event,"snapshot_hash":"fixture"}]
    if complete:
        rows.append({"type":"run_meta","run_id":run_id,"source":source,"outcome":"ok_with_output"})
    path.write_text("\n".join(json.dumps(x) for x in rows)+"\n",encoding="utf-8")

def test_raw_cross_source_rows_and_run_id_conflict(tmp_path):
    a=tmp_path/"a.ndjson"; b=tmp_path/"renamed.ndjson"
    ndjson(a,"alpha","same"); ndjson(b,"beta","same")
    conflicts,groups=m4.inspect_inputs([(a,"alpha","E2E_FIXTURE"),(b,"beta","E2E_FIXTURE")])
    assert "same" in conflicts and len(groups)==1 and len(groups[0])==2

def test_rebuild_projection_and_recommendability_are_observation_specific(tmp_path):
    import sqlite3
    from chordins_core.pipeline import sqlite_store
    audit=tmp_path/"audit"; audit.mkdir()
    old=audit/"old.ndjson"; latest=audit/"latest.ndjson"; incomplete=audit/"incomplete.ndjson"
    ndjson(old,"alpha","run-old",date="2030-01-01",status="VERIFIED")
    ndjson(latest,"beta","run-latest",date="2030-01-02",status="NEEDS_CHECK")
    ndjson(incomplete,"gamma","run-incomplete",date="2030-01-03",status="VERIFIED",complete=False)
    db=tmp_path/"isolated.sqlite"
    result=sqlite_store.rebuild(audit,db)
    assert result.observations==3  # includes the incomplete-run history row
    conn=sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM observations WHERE event_id='F1'").fetchone()[0]==3
    assert conn.execute("SELECT is_recommendable FROM observations WHERE source='alpha'").fetchone()[0]==1
    assert conn.execute("SELECT COUNT(*) FROM events WHERE event_id='F1'").fetchone()[0]==1
    row=conn.execute("""SELECT e.latest_obs_id,e.is_recommendable,o.obs_id,o.source,o.is_recommendable
        FROM events e JOIN observations o ON e.latest_obs_id=o.obs_id WHERE e.event_id='F1'""").fetchone()
    conn.close()
    latest_obs_id,event_rec,obs_id,source,obs_rec=row
    assert latest_obs_id==obs_id=="run-latest:0"
    assert source=="beta"  # latest eligible; newer incomplete gamma is excluded
    assert event_rec==obs_rec==0

def test_run_manifest_preserves_input_evidence_levels(tmp_path):
    a=tmp_path/"runtime.ndjson"; b=tmp_path/"fixture.ndjson"
    ndjson(a,"alpha","runtime-run"); ndjson(b,"beta","fixture-run")
    manifest=m4.run([(a,"alpha","REAL_RUNTIME"),(b,"beta","E2E_FIXTURE")],tmp_path/"output")
    indexed={(item["source"],item["path"]):item["evidence_level"] for item in manifest["inputs"]}
    assert indexed[("alpha",str(a))]=="REAL_RUNTIME"
    assert indexed[("beta",str(b))]=="E2E_FIXTURE"
    assert manifest["rebuild"]=="PASS"
