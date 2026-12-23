"""M8 curated public-publication intake tests (all SQLite state is temporary)."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json

from chordins_core.pipeline import discovery_fact_claim as FC
from chordins_core.pipeline import discovery_integration as D
from chordins_core.sources import registry as P5
from chordins_core.sources.publication_project import PublicationProject, SOURCE


IMG_BBC_WALES = {
    "publisher_id": "imgartists",
    "publisher_name": "IMG Artists",
    "channel_type": "promoter",
    "publication_ref": "bbcnow-china-new-year-2026-27",
    "project_ref": "bbcnow-china-new-year-2026-27",
    "project_name": "BBC National Orchestra of Wales China New Year tour",
    "source_url": "https://imgartists.com/news/img-artists-is-delighted-to-be-touring-the-bbc-national-orchestra-of-wales-with-its-principal-guest-conductor-jaime-martin-throughout-china-to-celebrate-new-year/",
    "published_at": "2026-12-18",
    "window_start": "2026-12-30",
    "window_end": "2027-01-03",
    "city_maturity": {
        "南京": "STOP_CONFIRMED",
        "深圳": "STOP_CONFIRMED",
        "长沙": "STOP_CONFIRMED",
        "武汉": "STOP_CONFIRMED",
    },
}


def test_publication_project_emits_city_scoped_project_discoveries():
    item = PublicationProject.from_mapping(IMG_BBC_WALES)
    records = item.to_discovery_records()
    assert len(records) == 4
    assert {record.city for record in records} == {"南京", "深圳", "长沙", "武汉"}
    assert all(record.source == SOURCE and record.kind == P5.KIND_PROJECT
               for record in records)
    assert {record.source_url for record in records} == {IMG_BBC_WALES["source_url"]}
    assert item.to_project_lead().key == "m8:bbcnow-china-new-year-2026-27"


def test_media_and_social_cannot_confirm_tour_stops():
    data = dict(IMG_BBC_WALES, channel_type="social")
    try:
        PublicationProject.from_mapping(data)
    except ValueError as exc:
        assert "cannot confirm a city stop" in str(exc)
    else:
        raise AssertionError("social lead incorrectly confirmed stops")


def test_city_names_use_existing_canonicalization():
    data = dict(IMG_BBC_WALES, city_maturity={"南京市": "ANNOUNCED"})
    assert PublicationProject.from_mapping(data).city_maturity == {"南京": "ANNOUNCED"}


def test_real_promoter_project_flows_through_p5_p6_p1_p2_p3_without_events(tmp_path):
    item = PublicationProject.from_mapping(IMG_BBC_WALES)
    store = D.DiscoveryIntegrationStore(str(tmp_path / "p6.db"))
    dispatcher = D.ProjectLeadDispatcher(str(tmp_path / "p1.db"))
    assessor = FC.DiscoveryFactClaimAssessor(str(tmp_path / "p2_p3.db"), store)
    integrator = D.DiscoveryIntegrator(
        store,
        handlers={D.CLASS_PROJECT_LEAD: dispatcher.dispatch},
        fact_processor=assessor.process,
    )
    try:
        inputs = [
            D.DiscoveryInput(
                source=record.source,
                capability_id=record.source,
                discovery_identity=record.discovery_identity,
                kind=record.kind,
                city=record.city,
                date_range=record.date_range,
                source_url=record.source_url,
                version=record.version,
                payload=item.to_project_lead(),
                time_range=(item.window_start, item.window_end),
            )
            for record in item.to_discovery_records()
        ]
        result = integrator.submit(
            inputs, "m8-img-bbcnow-test", "2026-12-23-public-source-review",
            observed_at="2026-12-23T12:00:00+08:00")

        assert result["by_class"] == {D.CLASS_PROJECT_LEAD: 4}
        assert result["by_status"] == {D.ST_SUCCEEDED: 4}
        assert store.count_results() == 4
        assert store.count_routed() == 0
        assert store.count_claimed_facts() > 0
        assert store.count_pending_assessments() == 0
        assert assessor._ev.count_discoveries() == 4
        assert assessor._ev.count_claims() > 0
        assert assessor._fa.count_assessments() > 0
        assert dispatcher._store.count() == 1
        project = dispatcher._store.list_projects()
        assert len(project) == 1
        project = project[0]
        assert set(project.city_maturity) == {"南京", "深圳", "长沙", "武汉"}
    finally:
        assessor.close()
        dispatcher.close()
        store.close()


def test_cli_uses_explicit_isolated_database_paths(tmp_path):
    script = __import__("pathlib").Path(__file__).resolve().parents[2] / "scripts" / "run_m8_publication_project_intake.py"
    spec = importlib.util.spec_from_file_location("m8_publication_cli", script)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    input_path = tmp_path / "curated.json"
    input_path.write_text(json.dumps({"schema_version": 1, "publications": [IMG_BBC_WALES]}), encoding="utf-8")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = module.main([
            "--input", str(input_path),
            "--project-db", str(tmp_path / "p1.sqlite"),
            "--discovery-db", str(tmp_path / "p6.sqlite"),
            "--evidence-db", str(tmp_path / "p2-p3.sqlite"),
            "--run-id", "m8-cli-sample",
            "--window-id", "2026-12-23-review",
        ])
    assert code == 0
    result = json.loads(out.getvalue())
    assert result["discovery_results"] == 4
    assert result["routed_events"] == 0
    assert result["event_writes"] == 0
