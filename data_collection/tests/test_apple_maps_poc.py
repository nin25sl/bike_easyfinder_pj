import asyncio
import csv
import importlib.util
import json
import sys
from dataclasses import asdict, replace
from pathlib import Path
from threading import Thread

import httpx
import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "apple_maps_poc.py"
sys.path.insert(0, str(SCRIPT.parent))
SPEC = importlib.util.spec_from_file_location("apple_maps_poc", SCRIPT)
poc = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = poc
SPEC.loader.exec_module(poc)
import apple_maps_poc_benchmark as bench
import apple_maps_poc_review as viewer

DATE = "2026-10-01T00:00:00Z"


def case(**kwargs):
    return replace(poc.RouteCase("fukuoka-01", "fukuoka", "urban", 33, 130,
                                33.1, 130.1, True, 100, DATE, DATE, "iPhone"), **kwargs)


def eta(seconds=100):
    return {"expectedTravelTimeSeconds": seconds, "distanceMeters": 1000}


def directions(tolls=False):
    return {"routes": [{"name": "Road <script>bad()</script>", "durationSeconds": 100,
                         "distanceMeters": 1000, "hasTolls": tolls, "stepIndexes": [1, 0]}],
            "steps": [{"stepPathIndex": 1, "instructions": "End"},
                      {"stepPathIndex": 0, "instructions": "Turn <b>left</b>"}],
            "stepPaths": [[{"latitude": 33, "longitude": 130}, {"latitude": 33.1, "longitude": 130.1}],
                          [{"latitude": 33.1, "longitude": 130.1}, {"latitude": 33.2, "longitude": 130.2}]]}


def measurement(c, **kwargs):
    return replace(poc.Measurement(c.route_id, c.prefecture, c.scenario, True, 200,
        20, 100, 1000, False if not c.highway_allowed else None, c.apple_maps_seconds,
        0, None, 2, "/etas" if c.highway_allowed else "/directions", c.highway_allowed,
        DATE, "run", "", c.route_id + "-observation", True), **kwargs)


def results_for(cases):
    return [measurement(c, input_hash=poc.cases_hash(cases)) for c in cases]


def reviewed(entry):
    entry.update(status="PASS", reviewer="Tester", reviewed_at=DATE, evidence="Checked this observation")


def approved(cases, results):
    review = poc.review_template(cases, results)
    for section in ("highway", "pairs", "policy"):
        for entry in review[section].values():
            reviewed(entry)
            if section == "highway":
                entry.update(uses_highway=False, road_type_reason="Toll on a local road")
    return review


def formal_cases():
    cases = []
    for prefecture in poc.PREFECTURES:
        for n in range(20):
            cases.append(case(route_id=f"{prefecture}-{n}", prefecture=prefecture,
                scenario=poc.SCENARIOS[n % 5], highway_allowed=n < 10,
                destination_lat=33.1 + n / 1000))
        a = cases[-20]
        cases[-20] = replace(a, pair_id=prefecture)
        cases[-19] = replace(cases[-19], origin_lat=a.destination_lat, origin_lng=a.destination_lng,
                             destination_lat=a.origin_lat, destination_lng=a.origin_lng,
                             pair_id=prefecture)
    poc.validate_cases(cases)
    return cases


def test_generated_template_and_old_csv_compatible(tmp_path):
    path = tmp_path / "routes.csv"
    poc.generate_template(path)
    cases = poc.load_cases(path)
    assert len(cases) == 140
    assert sum(not c.highway_allowed for c in cases) == 28
    assert poc.is_template(cases)
    assert not poc.readiness(cases)["formal_ready"]
    old = poc.load_cases(SCRIPT.parents[1] / "config/apple_maps_poc_routes.csv")
    assert poc.is_template(old)
    with pytest.raises(FileExistsError):
        poc.generate_template(path)


@pytest.mark.parametrize("change", [{"origin_lat": float("nan")}, {"destination_lng": float("inf")},
    {"apple_maps_seconds": 0}, {"apple_maps_seconds": -1}, {"scenario": "unknown"},
    {"departure_at": "2026-10-01T10:00:00"}, {"pair_id": "alone"}])
def test_invalid_inputs(change):
    with pytest.raises(ValueError):
        poc.validate_cases([case(**change)])


def test_pair_validation_and_partial_selection(tmp_path):
    a = case(pair_id="pair")
    b = replace(a, route_id="fukuoka-02", origin_lat=a.destination_lat, origin_lng=a.destination_lng,
                destination_lat=a.origin_lat, destination_lng=a.origin_lng)
    poc.validate_cases([a, b])
    with pytest.raises(ValueError):
        poc.validate_cases([a, replace(b, highway_allowed=False)])
    assert poc.readiness([a], True)["incomplete_pair_ids"] == ["pair"]
    failed = tmp_path / "fail.jsonl"
    poc.write_jsonl(failed, [replace(measurement(b, input_hash=poc.cases_hash([b])), success=False)])
    assert poc.select_cases([a, b], "fukuoka-01,fukuoka-02", "fukuoka", failed) == [b]
    with pytest.raises(ValueError):
        poc.select_cases([a, b], "does-not-exist")
    with pytest.raises(ValueError):
        poc.select_cases([a, b], "fukuoka-01", failed_from=failed)


@pytest.mark.parametrize("body,expected,field", [
    ({}, "missing_field", "etas"), ({"etas": []}, "no_route", None),
    ({"etas": [{}]}, "missing_field", "expectedTravelTimeSeconds"),
    ({"etas": [{"error": {"code": "NO_ROUTE", "message": "secret"}}]}, "missing_field", "expectedTravelTimeSeconds"),
    ({"etas": [eta("100")]}, "invalid_type", "expectedTravelTimeSeconds"),
    ({"etas": "wrong"}, "invalid_type", "etas"),
    ({"etas": [eta(True)]}, "invalid_type", "expectedTravelTimeSeconds"),
])
def test_200_parse_errors_preserve_status(body, expected, field):
    with httpx.Client(base_url=poc.API_ROOT, transport=httpx.MockTransport(lambda r: httpx.Response(200, json=body))) as client:
        result = poc._request_case(client, case())
    assert result.status_code == 200
    assert not result.success
    assert result.error == expected
    if field:
        assert result.diagnostic["field"] == field
    if "secret" in json.dumps(body):
        assert result.diagnostic["api_error_code"] == "NO_ROUTE"
        assert "secret" not in json.dumps(asdict(result))


@pytest.mark.parametrize("status", [401, 429, 500])
def test_http_errors_sanitized(status):
    body = {"error": {"code": "NO_ROUTE", "message": "secret-token", "details": ["33,130"]}}
    with httpx.Client(base_url=poc.API_ROOT, transport=httpx.MockTransport(lambda r: httpx.Response(status, json=body))) as client:
        result = poc._request_case(client, case())
    assert result.status_code == status and result.error == "http_error"
    assert result.diagnostic == {"api_error_code": "NO_ROUTE"}
    assert "secret-token" not in json.dumps(asdict(result))


@pytest.mark.parametrize("exception,error", [(httpx.ReadTimeout, "timeout"), (httpx.ConnectError, "transport_error")])
def test_transport_errors(exception, error):
    def handler(request):
        raise exception("secret token and coordinate URL", request=request)
    with httpx.Client(base_url=poc.API_ROOT, transport=httpx.MockTransport(handler)) as client:
        result = poc._request_case(client, case())
    assert result.status_code == 0 and result.error == error
    assert "secret" not in json.dumps(asdict(result))


def test_invalid_json_and_empty_directions():
    for response, error in [(httpx.Response(200, text="not json"), "invalid_json"),
                            (httpx.Response(200, json={"routes": []}), "no_route")]:
        with httpx.Client(base_url=poc.API_ROOT, transport=httpx.MockTransport(lambda r: response)) as client:
            result = poc._request_case(client, case(highway_allowed=False))
        assert result.error == error and result.status_code == 200


def test_departure_normalization_and_avoid_params():
    c = case(highway_allowed=False, departure_at=poc.utc_date("2026-10-01T09:00:00+09:00"))
    def handler(request):
        assert request.url.params["departureDate"] == DATE
        assert request.url.params["avoid"] == "Tolls"
        return httpx.Response(200, json=directions())
    views = {}
    with httpx.Client(base_url=poc.API_ROOT, transport=httpx.MockTransport(handler)) as client:
        result = poc._request_case(client, c, review_views=views)
    assert result.success and result.relative_error == 0
    assert views[c.route_id]["metadata"]["observation_id"] == result.observation_id


def test_zero_error_and_baseline_independent_of_failed_api():
    cases = [replace(c, highway_allowed=True) for c in formal_cases()]
    results = results_for(cases)
    results[2] = replace(results[2], success=False, expected_seconds=None, error="no_route")
    summary = poc.summarize(cases, results)
    assert summary["baseline_complete"] is True
    assert summary["comparison_count"] == 139
    assert summary["gates"]["success_rate_99pct"]
    assert summary["gates"]["eta_p95_error_30pct"]
    assert summary["p95_relative_error"] == 0
    assert summary["decision"] == "PENDING"


def test_missing_baseline_and_equal_round_trip():
    cases = formal_cases()
    cases[0] = replace(cases[0], apple_maps_seconds=None)
    summary = poc.summarize(cases, results_for(cases))
    assert not summary["baseline_complete"]
    assert summary["gate_details"]["eta_median_error_15pct"]["status"] == "PENDING"
    assert summary["pairs"]["fukuoka"]["seconds_difference"] == 0


def test_highway_flag_not_scenario_and_review_rules():
    cases = [case(highway_allowed=False)]  # urban, not highway_avoided
    results = results_for(cases)
    results[0] = replace(results[0], has_tolls=True)
    review = approved(cases, results)
    summary = poc.summarize(cases, results, review=review)
    assert summary["avoided_routes"]["has_tolls_true"] == [cases[0].route_id]
    assert not summary["gates"]["avoided_route_tolls_zero"]
    assert summary["gates"]["manual_highway_and_asymmetry_review"]
    assert summary["decision"] == "FAIL"  # unsupported highway avoidance is a required failure
    assert summary["gate_details"]["avoided_route_tolls_zero"]["required"] is False
    review["highway"][cases[0].route_id]["road_type_reason"] = ""
    assert poc.review_status(cases, results, review)[0] == "PENDING"
    review["highway"][cases[0].route_id]["uses_highway"] = True
    assert poc.summarize(cases, results, review=review)["decision"] == "FAIL"


def test_failed_avoided_case_and_unknown_tolls_not_auto_pass():
    cases = [case(highway_allowed=False)]
    results = results_for(cases)
    results[0] = replace(results[0], has_tolls=None)
    assert not poc.summarize(cases, results)["gates"]["avoided_route_tolls_zero"]
    results[0] = replace(results[0], success=False, expected_seconds=None)
    review = approved(cases, results)
    assert poc.review_status(cases, results, review)[0] == "PENDING"
    assert poc.summarize(cases, results)["decision"] == "FAIL"


@pytest.mark.parametrize("field", ["run_id", "input_hash", "results_hash"])
def test_mismatched_review_not_applied(field):
    cases = [case(highway_allowed=False)]
    results = results_for(cases)
    review = approved(cases, results)
    review[field] = "different"
    assert poc.review_status(cases, results, review)[:2] == ("PENDING", "PENDING")


def test_empty_review_and_new_observation_not_applied():
    cases = [case(highway_allowed=False)]
    results = results_for(cases)
    review = poc.review_template(cases, results)
    assert poc.review_status(cases, results, review)[0] == "PENDING"
    review = approved(cases, results)
    review["highway"][cases[0].route_id]["observation_id"] = "a-new-fetch"
    assert poc.review_status(cases, results, review)[0] == "PENDING"


def test_input_mismatch_and_missing_results_rejected():
    cases = [case()]
    results = results_for(cases)
    with pytest.raises(ValueError):
        poc.summarize([replace(cases[0], apple_maps_seconds=123)], results)
    with pytest.raises(ValueError):
        poc.summarize(cases, [])


def test_legacy_results_cannot_formally_pass(tmp_path):
    cases = formal_cases()
    path = tmp_path / "old.jsonl"
    old_fields = [f.name for f in poc.fields(poc.Measurement)][:12]
    path.write_text("\n".join(json.dumps({k: asdict(m)[k] for k in old_fields}) for m in results_for(cases)))
    summary = poc.summarize(cases, poc.load_results(path))
    assert summary["decision"] != "PASS"
    assert summary["gate_details"]["formal_input_ready"]["status"] == "PENDING"


def successful_trial():
    return {"success": True, "latency_ms": 1300, "deadline_exceeded": False, "call_count": 11,
            "completed_candidates": 5, "errors": [], "departure_at": DATE}


def valid_benchmark(cases, results):
    config = {"groups": []}
    for allowed in (True, False):
        candidates = [c for c in cases if c.highway_allowed == allowed and c.origin_lat == 33][:5]
        # Non-formal benchmark tests use only one mode; their status check does
        # not validate the config against a case file.
        group = {"group_id": "allowed" if allowed else "avoided", "highway_allowed": allowed,
                 "route_ids": [c.route_id for c in candidates],
                 "stay_seconds": {c.route_id: 600 for c in candidates}}
        config["groups"].append(group)
    return {"schema_version": 2, "run_id": results[0].run_id, "input_hash": poc.cases_hash(cases),
            "config": config, "config_hash": poc.fingerprint(config), "deadline_ms": 4000,
            "scope": "provider_round_trip_and_outbound_geometry",
            "groups": [bench.group_summary(g, [{**successful_trial(), "call_count": 11 if g["highway_allowed"] else 10} for _ in range(20)]) for g in config["groups"]]}


def test_unsupported_highway_policy_cannot_pass_even_with_all_reviews():
    cases = formal_cases()
    results = results_for(cases)
    review = approved(cases, results)
    benchmark = valid_benchmark(cases, results)
    summary = poc.summarize(cases, results, review=review, benchmark=benchmark)
    assert summary["decision"] == "FAIL"
    assert summary["gate_details"]["highway_avoidance_supported"]["status"] == "FAIL"
    assert summary["eta_comparison_conditions_match"] is False
    assert poc.summarize(cases, results, review=review, benchmark=benchmark, partial=True)["gate_details"]["formal_input_ready"]["status"] == "PENDING"
    review["policy"]["privacy"]["status"] = "FAIL"
    assert poc.summarize(cases, results, review=review, benchmark=benchmark)["decision"] == "FAIL"


def test_geometry_follows_indices_deduplicates_and_escapes():
    view = viewer.extract_view(directions(), {"route_id": "test"}, clock=lambda: 0)
    assert view["points"] == [(33, 130), (33.1, 130.1), (33.2, 130.2)]
    rendered = viewer.render_page({"test": view}).decode()
    assert "<script>" not in rendered and "&lt;script&gt;" in rendered
    assert "&lt;b&gt;left&lt;/b&gt;" in rendered
    assert "Authorization" not in rendered
    views = {"test": view}
    viewer.prune_views(views, 900)
    assert not views


def test_loopback_viewer_handles_idle_browser_preconnection():
    import socket
    views = {"test": viewer.extract_view(directions(), {"route_id": "test"})}
    server, url = viewer.make_server(views)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        with socket.create_connection(server.server_address):
            response = httpx.get(url, timeout=2, trust_env=False)
            assert response.status_code == 200
            assert response.headers['Cache-Control'] == 'no-store, max-age=0'
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)


def test_loopback_viewer_headers_and_expiry():
    now = [0]
    views = {"test": viewer.extract_view(directions(), {"route_id": "test"}, clock=lambda: 0)}
    server, url = viewer.make_server(views, clock=lambda: now[0], access_key="test")
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with httpx.Client(trust_env=False) as client:
            response = client.get(url)
            assert response.status_code == 200
            assert response.headers["Cache-Control"].startswith("no-store")
            assert "default-src 'none'" in response.headers["Content-Security-Policy"]
            assert client.get(url, headers={"Host": "evil.example"}).status_code == 404
            now[0] = 901
            assert client.get(url).status_code == 410
            assert not views
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def benchmark_cases(allowed=True):
    return [case(route_id=f"fukuoka-{i}", destination_lat=33.1 + i / 100,
                 highway_allowed=allowed) for i in range(5)]


def benchmark_group(cases):
    return {"group_id": "test", "route_ids": [c.route_id for c in cases],
            "highway_allowed": cases[0].highway_allowed,
            "stay_seconds": {c.route_id: 600 for c in cases}}


def test_benchmark_config_validation(tmp_path):
    cases = benchmark_cases()
    config = {"groups": [benchmark_group(cases)]}
    path = tmp_path / "bench.json"
    path.write_text(json.dumps(config))
    assert bench.load_benchmark_config(path, cases) == config
    with pytest.raises(ValueError):
        bench.load_benchmark_config(path, [replace(cases[0], origin_lat=34)] + cases[1:])
    config["groups"][0]["stay_seconds"].pop(cases[0].route_id)
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError):
        bench.load_benchmark_config(path, cases)


@pytest.mark.parametrize("allowed,call_count", [(True, 11), (False, 10)])
def test_benchmark_round_trip_time_geometry_and_concurrency(allowed, call_count):
    cases = benchmark_cases(allowed)
    group = benchmark_group(cases)
    active = peak = 0
    requests = []
    async def handler(request):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        requests.append(request)
        await asyncio.sleep(0)
        active -= 1
        params = request.url.params
        if params["origin"] != "33,130":
            assert params["departureDate"] == "2026-10-01T00:11:40Z"
        if not allowed:
            assert params["avoid"] == "Tolls"
        count = len(params.get("destinations", "").split("|"))
        items = []
        for destination in params.get("destinations", "33,130").split("|"):
            lat, lng = map(float, destination.split(","))
            items.append({**eta(), "destination": {"latitude": lat, "longitude": lng}})
        return httpx.Response(200, json={"etas": items} if request.url.path.endswith("etas") else directions())
    async def execute():
        with_clock = iter([0, 1.2])
        async with httpx.AsyncClient(base_url=poc.API_ROOT, transport=httpx.MockTransport(handler)) as client:
            return await bench.benchmark_trial(client, group, cases, clock=lambda: next(with_clock))
    result = asyncio.run(execute())
    assert result["success"] and result["completed_candidates"] == 5
    assert result["call_count"] == call_count
    assert result["latency_ms"] == 1200
    assert 1 < peak <= 5


def test_benchmark_deadline_cancels_inflight_and_counts_failure():
    cases = benchmark_cases(False)
    cancelled = active = 0
    async def handler(request):
        nonlocal cancelled, active
        active += 1
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            cancelled += 1
            raise
        finally:
            active -= 1
    async def execute():
        async with httpx.AsyncClient(base_url=poc.API_ROOT, transport=httpx.MockTransport(handler)) as client:
            return await bench.benchmark_trial(client, benchmark_group(cases), cases, deadline_seconds=.01)
    trial = asyncio.run(execute())
    assert trial["deadline_exceeded"] and not trial["success"]
    assert cancelled == 5 and active == 0
    summary = bench.group_summary(benchmark_group(cases), [trial] * 20)
    assert summary["p95_latency_ms"] is None
    assert summary["p95_includes_incomplete"]


def test_benchmark_partial_success_fails_group():
    cases = benchmark_cases(False)
    async def handler(request):
        if request.url.params["destination"] == "33.1,130.1":
            return httpx.Response(200, json={"routes": []})
        return httpx.Response(200, json=directions())
    async def execute():
        async with httpx.AsyncClient(base_url=poc.API_ROOT, transport=httpx.MockTransport(handler)) as client:
            return await bench.benchmark_trial(client, benchmark_group(cases), cases)
    trial = asyncio.run(execute())
    assert trial["completed_candidates"] == 4
    assert not trial["success"]
    results = results_for(cases)
    benchmark = valid_benchmark(cases, results)
    benchmark["groups"][0]["trials"][0] = trial
    assert bench.benchmark_status(benchmark, poc.cases_hash(cases), "run")[0] == "FAIL"
    benchmark["groups"][0]["trials"] = [successful_trial()]
    assert bench.benchmark_status(benchmark, poc.cases_hash(cases), "run")[0] == "PENDING"


def write_cases(path, cases):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[f.name for f in poc.fields(poc.RouteCase)])
        writer.writeheader()
        for c in cases:
            writer.writerow(asdict(c))


def test_offline_cli_without_token_and_overwrite_protection(tmp_path, monkeypatch):
    monkeypatch.delenv("APPLE_MAPS_ACCESS_TOKEN", raising=False)
    cases = [case()]
    csv_path, results_path = tmp_path / "cases.csv", tmp_path / "results.jsonl"
    summary_path, review_path = tmp_path / "summary.json", tmp_path / "review.json"
    write_cases(csv_path, cases)
    poc.write_jsonl(results_path, results_for(cases))
    original = results_path.read_bytes()
    args = ["--cases", str(csv_path), "--results-input", str(results_path), "--summary", str(summary_path),
            "--review-template", str(review_path)]
    assert poc.main(args) == 1
    assert json.loads(summary_path.read_text())["decision"] == "PENDING"
    assert results_path.read_bytes() == original
    assert poc.main(args) == 2
    assert poc.main(args + ["--overwrite"]) == 1
    assert poc.main(["--cases", str(csv_path), "--results-input", str(results_path),
                     "--summary", str(results_path), "--overwrite"]) == 2


def test_cli_never_echoes_invalid_secret_values(tmp_path, capsys):
    path = tmp_path / "input.csv"
    write_cases(path, [case()])
    path.write_text(path.read_text().replace(",100,", ",secret-do-not-print,"))
    assert poc.main(["--cases", str(path), "--dry-run"]) == 2
    output = capsys.readouterr()
    assert "secret-do-not-print" not in output.out + output.err


def test_benchmark_matches_reordered_destinations():
    cases = benchmark_cases()
    return_dates = {}
    async def handler(request):
        params = request.url.params
        if request.url.path.endswith("directions"):
            return httpx.Response(200, json=directions())
        if "|" in params["destinations"]:
            items = [{**eta(100 + i * 60), "destination": {"latitude": c.destination_lat,
                      "longitude": c.destination_lng}} for i, c in enumerate(cases)]
            return httpx.Response(200, json={"etas": list(reversed(items))})
        return_dates[params["origin"]] = params["departureDate"]
        return httpx.Response(200, json={"etas": [eta()]})
    async def execute():
        async with httpx.AsyncClient(base_url=poc.API_ROOT, transport=httpx.MockTransport(handler)) as client:
            return await bench.benchmark_trial(client, benchmark_group(cases), cases)
    assert asyncio.run(execute())["success"]
    assert return_dates["33.1,130.1"] == "2026-10-01T00:11:40Z"
    assert return_dates["33.14,130.1"] == "2026-10-01T00:15:40Z"


def test_geometry_expires_during_later_benchmark(monkeypatch):
    timers = []
    class FakeTimer:
        def __init__(self, interval, callback, args):
            self.callback, self.args = callback, args
            self.cancelled = False
            timers.append(self)
        def start(self):
            pass
        def cancel(self):
            self.cancelled = True
    monkeypatch.setattr(viewer, "Timer", FakeTimer)
    views = viewer.ExpiringViews()
    views["route"] = viewer.extract_view(directions(), {})
    assert views
    timers[0].callback(*timers[0].args)
    assert not views
    views["route"] = viewer.extract_view(directions(), {})
    views.clear()
    assert timers[-1].cancelled


def test_benchmark_rejects_mismatched_config_and_edited_aggregates():
    cases = formal_cases()
    results = results_for(cases)
    benchmark = valid_benchmark(cases, results)
    benchmark["groups"][0]["highway_allowed"] = False
    assert bench.benchmark_status(benchmark, poc.cases_hash(cases), "run", cases)[0] == "PENDING"
    benchmark = valid_benchmark(cases, results)
    benchmark["groups"][0]["trials"][0]["success"] = False
    benchmark["groups"][0]["trials"][0]["completed_candidates"] = 4
    assert bench.benchmark_status(benchmark, poc.cases_hash(cases), "run", cases)[0] == "FAIL"
    benchmark = valid_benchmark(cases, results)
    benchmark["groups"][0]["trials"][0]["latency_ms"] = float("nan")
    assert bench.benchmark_status(benchmark, poc.cases_hash(cases), "run", cases)[0] == "PENDING"


def test_live_cli_outputs_round_trip_offline(tmp_path, monkeypatch):
    cases = [case(highway_allowed=False)]
    path = tmp_path / "cases.csv"
    write_cases(path, cases)
    # Match canonical CSV types before producing the mock observation.
    cases = poc.load_cases(path)
    results = results_for(cases)
    monkeypatch.setenv("APPLE_MAPS_ACCESS_TOKEN", "test-secret")
    monkeypatch.setattr(poc, "run", lambda *a, **k: results)
    output, summary, review = (tmp_path / n for n in ("results.jsonl", "summary.json", "review.json"))
    assert poc.main(["--cases", str(path), "--output", str(output), "--summary", str(summary),
                     "--review-template", str(review)]) == 1
    entry = json.loads(review.read_text())
    for section in ("highway", "policy"):
        for record in entry[section].values():
            reviewed(record)
            if section == "highway":
                record["uses_highway"] = False
    review.write_text(json.dumps(entry))
    monkeypatch.delenv("APPLE_MAPS_ACCESS_TOKEN")
    final = tmp_path / "final.json"
    assert poc.main(["--cases", str(path), "--results-input", str(output), "--review-file", str(review),
                     "--summary", str(final)]) == 1
    assert json.loads(final.read_text())["gates"]["manual_highway_and_asymmetry_review"]
    assert "test-secret" not in output.read_text() + summary.read_text() + review.read_text() + final.read_text()


def test_invalid_saved_provenance_and_json_shape(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text('[]\n')
    with pytest.raises(ValueError):
        poc.load_results(path)
    result = asdict(measurement(case()))
    result["formal_eligible"] = "false"
    path.write_text(json.dumps(result))
    with pytest.raises(ValueError):
        poc.load_results(path)
