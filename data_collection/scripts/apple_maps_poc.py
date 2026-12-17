"""Measure Apple Maps without persisting credentials or raw API responses."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
import uuid
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field, fields, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import httpx

API_ROOT = "https://maps-api.apple.com/v1"
PREFECTURES = {
    "fukuoka": (33.5902, 130.4017), "saga": (33.2494, 130.2988),
    "nagasaki": (32.7503, 129.8779), "kumamoto": (32.8031, 130.7079),
    "oita": (33.2382, 131.6126), "miyazaki": (31.9111, 131.4239),
    "kagoshima": (31.5966, 130.5571),
}
SCENARIOS = ("urban", "mountain", "coastal", "highway_allowed", "highway_avoided")
POLICY_REVIEWS = ("terms", "privacy", "attribution", "quota")
# Apple Maps Server API DirectionsAvoid officially lists only Tolls.
# This is a toll-avoidance diagnostic, never a highway-avoidance guarantee.
HIGHWAY_AVOIDANCE_SUPPORTED = False
AVOIDANCE_CONTRACT = "server-api-tolls-only-2026-09-30"


class InputError(ValueError):
    """A fixed, credential-free diagnostic safe to show on the CLI."""


@dataclass(frozen=True)
class RouteCase:
    route_id: str
    prefecture: str
    scenario: str
    origin_lat: float
    origin_lng: float
    destination_lat: float
    destination_lng: float
    highway_allowed: bool
    apple_maps_seconds: int | None
    departure_at: str = ""
    baseline_observed_at: str = ""
    baseline_device: str = ""
    pair_id: str = ""


@dataclass(frozen=True)
class Measurement:
    route_id: str
    prefecture: str
    scenario: str
    success: bool
    status_code: int
    latency_ms: float
    expected_seconds: int | None
    distance_meters: int | None
    has_tolls: bool | None
    baseline_seconds: int | None
    relative_error: float | None
    error: str | None
    schema_version: int = 1
    endpoint: str = ""
    highway_allowed: bool | None = None
    departure_at: str = ""
    run_id: str = ""
    input_hash: str = ""
    observation_id: str = ""
    formal_eligible: bool = False
    diagnostic: dict = field(default_factory=dict)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def utc_date(value: str) -> str:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    except (ValueError, TypeError, AttributeError):
        raise InputError("date must be ISO 8601 with a timezone") from None


def fingerprint(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    allow_nan=False).encode()).hexdigest()


def cases_hash(cases: list[RouteCase]) -> str:
    rows = [asdict(c) for c in cases]
    for row in rows:
        for key in ("origin_lat", "origin_lng", "destination_lat", "destination_lng"):
            row[key] = float(row[key])
    return fingerprint(rows)


def parse_bool(value: str) -> bool:
    if value.lower() in {"true", "1", "yes"}:
        return True
    if value.lower() in {"false", "0", "no"}:
        return False
    raise InputError("invalid boolean")


def load_cases(path: Path) -> list[RouteCase]:
    cases = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            baseline = (row.get("apple_maps_seconds") or "").strip()
            extra = {k: (row.get(k) or "").strip() for k in
                     ("departure_at", "baseline_observed_at", "baseline_device", "pair_id")}
            for key in ("departure_at", "baseline_observed_at"):
                if extra[key]:
                    extra[key] = utc_date(extra[key])
            cases.append(RouteCase(
                (row.get("route_id") or "").strip(), (row.get("prefecture") or "").strip(),
                (row.get("scenario") or "").strip(),
                float(row["origin_lat"]), float(row["origin_lng"]),
                float(row["destination_lat"]), float(row["destination_lng"]),
                parse_bool((row.get("highway_allowed") or "").strip()), int(baseline) if baseline else None,
                **extra,
            ))
    validate_cases(cases)
    return cases


def pair_groups(cases: list[RouteCase]) -> dict[str, list[RouteCase]]:
    groups = defaultdict(list)
    for c in cases:
        if c.pair_id:
            groups[c.pair_id].append(c)
    return dict(groups)


def validate_cases(cases: list[RouteCase]) -> None:
    if not cases or len({c.route_id for c in cases}) != len(cases):
        raise InputError("cases must be nonempty with unique route_id")
    for c in cases:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", c.route_id) or (
            c.pair_id and not re.fullmatch(r"[A-Za-z0-9_.-]+", c.pair_id)
        ):
            raise InputError("invalid route_id or pair_id")
        if c.prefecture not in PREFECTURES or c.scenario not in SCENARIOS:
            raise InputError("unknown prefecture or scenario")
        for n, limit in ((c.origin_lat, 90), (c.destination_lat, 90),
                         (c.origin_lng, 180), (c.destination_lng, 180)):
            if not math.isfinite(n) or not -limit <= n <= limit:
                raise InputError("invalid coordinates")
        if c.apple_maps_seconds is not None and (type(c.apple_maps_seconds) is not int or c.apple_maps_seconds <= 0):
            raise InputError("baseline seconds must be a positive integer")
        for date in (c.departure_at, c.baseline_observed_at):
            if date:
                utc_date(date)
    for group in pair_groups(cases).values():
        if len(group) != 2:
            raise InputError("pair_id must identify exactly two cases")
        a, b = group
        if (a.prefecture, a.highway_allowed, a.origin_lat, a.origin_lng,
            a.destination_lat, a.destination_lng) != (
            b.prefecture, b.highway_allowed, b.destination_lat, b.destination_lng,
            b.origin_lat, b.origin_lng):
            raise InputError("pair must reverse coordinates with the same prefecture and highway setting")


def template_cases() -> list[RouteCase]:
    cases = []
    for prefecture, (lat, lng) in PREFECTURES.items():
        for index in range(20):
            scenario = SCENARIOS[index % 5]
            ring, angle = index // 5 + 1, math.radians((index * 137.5) % 360)
            cases.append(RouteCase(f"{prefecture}-{index + 1:02d}", prefecture, scenario,
                lat, lng, round(lat + .08 * ring * math.sin(angle), 6),
                round(lng + .10 * ring * math.cos(angle), 6), scenario != "highway_avoided", None))
    return cases


def is_template(cases: list[RouteCase]) -> bool:
    generated = {c.route_id: c for c in template_cases()}
    keys = ("origin_lat", "origin_lng", "destination_lat", "destination_lng")
    return bool(cases) and all(c.route_id in generated and all(
        getattr(c, k) == getattr(generated[c.route_id], k) for k in keys) for c in cases)


def readiness(cases: list[RouteCase], partial: bool = False) -> dict:
    counts = Counter(c.prefecture for c in cases)
    pairs = pair_groups(cases)
    complete_pairs = {k: v for k, v in pairs.items() if len(v) == 2}
    missing_scenarios = {p: sorted(set(SCENARIOS) - {c.scenario for c in cases if c.prefecture == p})
                         for p in PREFECTURES}
    missing_pair_prefectures = [p for p in PREFECTURES
                               if not any(v[0].prefecture == p for v in complete_pairs.values())]
    baseline_missing = [c.route_id for c in cases if c.apple_maps_seconds is None]
    metadata_missing = [c.route_id for c in cases if not all(
        (c.departure_at, c.baseline_observed_at, c.baseline_device))]
    return {"case_count": len(cases), "valid": True, "partial_selection": partial,
            "generated_template": is_template(cases), "missing_baselines": baseline_missing,
            "missing_comparison_metadata": metadata_missing,
            "missing_scenarios": missing_scenarios, "missing_pair_prefectures": missing_pair_prefectures,
            "incomplete_pair_ids": [k for k, v in pairs.items() if len(v) != 2],
            "formal_ready": (not partial and not is_template(cases) and not baseline_missing
                and not metadata_missing and not missing_pair_prefectures
                and all(counts[p] >= 20 and not missing_scenarios[p] for p in PREFECTURES))}


def select_cases(cases: list[RouteCase], route_ids: str | None = None,
                 prefecture: str | None = None, failed_from: Path | None = None) -> list[RouteCase]:
    known = {c.route_id for c in cases}
    ids = set(route_ids.split(",")) if route_ids else known
    failed = {m.route_id for m in load_results(failed_from) if not m.success} if failed_from else known
    if ids - known or failed - known:
        raise InputError("selection contains unknown route IDs")
    if prefecture and prefecture not in PREFECTURES:
        raise InputError("unknown prefecture")
    selected = [c for c in cases if c.route_id in ids & failed and (not prefecture or c.prefecture == prefecture)]
    if not selected:
        raise InputError("selection is empty")
    return selected


def _percentile(values: list[float], percentile: float) -> float | None:
    return sorted(values)[max(0, math.ceil(percentile * len(values)) - 1)] if values else None


class ResponseIssue(Exception):
    def __init__(self, kind: str, **diagnostic: Any):
        self.kind, self.diagnostic = kind, diagnostic


def required(obj: Any, key: str) -> Any:
    if not isinstance(obj, dict):
        raise ResponseIssue("invalid_type", field=key)
    if key not in obj:
        raise ResponseIssue("missing_field", field=key)
    return obj[key]


def api_error_code(body: Any) -> dict:
    # Never persist free-text messages/details (they may echo request data).
    if not isinstance(body, dict):
        return {}
    error = body.get("error", body)
    if not isinstance(error, dict):
        return {}
    code = error.get("code", error.get("errorCode"))
    if type(code) is int or (isinstance(code, str) and re.fullmatch(r"[A-Z][A-Z0-9_]{0,47}", code)):
        return {"api_error_code": code}
    return {}


def parse_response(response: httpx.Response, endpoint: str, expected_count: int = 1) -> tuple[list[dict], dict]:
    try:
        body = response.json()
    except (ValueError, UnicodeError):
        raise ResponseIssue("http_error" if not response.is_success else "invalid_json") from None
    if not response.is_success:
        raise ResponseIssue("http_error", **api_error_code(body))
    key = "etas" if endpoint == "/etas" else "routes"
    active_item = None
    try:
        items = required(body, key)
        if not isinstance(items, list):
            raise ResponseIssue("invalid_type", field=key)
        if not items:
            raise ResponseIssue("no_route", array_count=0)
        if endpoint == "/etas" and len(items) != expected_count:
            raise ResponseIssue("unexpected_count", array_count=len(items))
        parsed = []
        for item in (items if endpoint == "/etas" else items[:1]):
            active_item = item
            time_key = "expectedTravelTimeSeconds" if endpoint == "/etas" else "durationSeconds"
            seconds, distance = required(item, time_key), required(item, "distanceMeters")
            for name, value in ((time_key, seconds), ("distanceMeters", distance)):
                if type(value) is not int or value < 0:
                    raise ResponseIssue("invalid_type", field=name, array_count=len(items))
            tolls = item.get("hasTolls") if endpoint == "/directions" else None
            if tolls is not None and type(tolls) is not bool:
                raise ResponseIssue("invalid_type", field="hasTolls", array_count=len(items))
            parsed.append({"seconds": seconds, "distance": distance, "tolls": tolls})
            if endpoint == "/etas" and expected_count > 1:
                destination = required(item, "destination")
                lat, lng = required(destination, "latitude"), required(destination, "longitude")
                if any(type(v) not in (int, float) or not math.isfinite(v) for v in (lat, lng)):
                    raise ResponseIssue("invalid_type", field="destination")
                parsed[-1]["destination"] = (lat, lng)
        return parsed, body
    except ResponseIssue as exc:
        exc.diagnostic.update(api_error_code(body))
        exc.diagnostic.update(api_error_code(active_item))
        if isinstance(body, dict) and isinstance(body.get(key), list):
            exc.diagnostic.setdefault("array_count", len(body[key]))
        raise


def request_params(case: RouteCase, departure: str, directions: bool = False) -> tuple[str, dict]:
    endpoint = "/directions" if directions or not case.highway_allowed else "/etas"
    params = {"origin": f"{case.origin_lat},{case.origin_lng}",
              "destination" if endpoint == "/directions" else "destinations":
                  f"{case.destination_lat},{case.destination_lng}",
              "transportType": "Automobile", "departureDate": departure}
    if endpoint == "/directions":
        params["requestsAlternateRoutes"] = "false"
        if not case.highway_allowed:
            params["avoid"] = "Tolls"
    return endpoint, params


def _request_case(client: httpx.Client, case: RouteCase, *, run_id: str = "", input_hash: str = "",
                  formal_eligible: bool = False, directions: bool = False,
                  review_views: dict | None = None) -> Measurement:
    departure = case.departure_at or utc_now()
    endpoint, params = request_params(case, departure, directions)
    started, status, item, error, diagnostic = time.perf_counter(), 0, None, None, {}
    observation_id = str(uuid.uuid4())
    try:
        response = client.get(endpoint, params=params)
        status = response.status_code
        items, body = parse_response(response, endpoint)
        item = items[0]
        if review_views is not None and endpoint == "/directions":
            from apple_maps_poc_review import extract_view
            try:
                review_views[case.route_id] = extract_view(body, {
                    "route_id": case.route_id, "run_id": run_id, "input_hash": input_hash,
                    "observation_id": observation_id, "departure_at": departure,
                    "highway_allowed": case.highway_allowed,
                    "provider_avoid": "Tolls" if not case.highway_allowed else None,
                    "highway_avoidance_supported": HIGHWAY_AVOIDANCE_SUPPORTED,
                })
            except (ValueError, KeyError, IndexError, TypeError):
                diagnostic["review_geometry_error"] = True
    except ResponseIssue as exc:
        error, diagnostic = exc.kind, exc.diagnostic
    except httpx.TimeoutException:
        error = "timeout"
    except httpx.RequestError:
        error = "transport_error"
    if not case.highway_allowed:
        diagnostic.update(provider_avoid="Tolls", requested_highway_avoidance=True,
                          highway_avoidance_supported=HIGHWAY_AVOIDANCE_SUPPORTED)
    return Measurement(case.route_id, case.prefecture, case.scenario, item is not None, status,
        round((time.perf_counter() - started) * 1000, 2), item["seconds"] if item else None,
        item["distance"] if item else None, item["tolls"] if item else None, case.apple_maps_seconds,
        abs(item["seconds"] - case.apple_maps_seconds) / case.apple_maps_seconds
        if item and case.apple_maps_seconds else None, error, 2, endpoint, case.highway_allowed,
        departure, run_id, input_hash, observation_id, formal_eligible, diagnostic)


def run(cases: Iterable[RouteCase], token: str, timeout_seconds: float = 4.0, *,
        partial: bool = False, directions: bool = False, review_views: dict | None = None) -> list[Measurement]:
    cases = list(cases)
    run_id, digest = str(uuid.uuid4()), cases_hash(cases)
    with httpx.Client(base_url=API_ROOT, headers={"Authorization": f"Bearer {token}",
                      "Accept": "application/json"}, timeout=timeout_seconds) as client:
        return [_request_case(client, c, run_id=run_id, input_hash=digest,
                              formal_eligible=not partial and not directions,
                              directions=directions, review_views=review_views) for c in cases]


def load_results(path: Path) -> list[Measurement]:
    allowed = {f.name for f in fields(Measurement)}
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if any(not isinstance(row, dict) for row in rows):
        raise InputError("results must contain JSON objects")
    result = [Measurement(**{k: v for k, v in row.items() if k in allowed}) for row in rows]
    if not result or len({m.route_id for m in result}) != len(result):
        raise InputError("results must be nonempty with unique route IDs")
    for m in result:
        if type(m.success) is not bool or type(m.status_code) is not int:
            raise InputError("invalid measurement status")
        if type(m.latency_ms) not in (int, float) or not math.isfinite(m.latency_ms) or m.latency_ms < 0:
            raise InputError("invalid latency")
        if m.success and any(type(n) is not int or n < 0 for n in (m.expected_seconds, m.distance_meters)):
            raise InputError("invalid successful measurement")
        if m.schema_version not in (1, 2) or (m.has_tolls is not None and type(m.has_tolls) is not bool):
            raise InputError("invalid measurement schema or toll flag")
        if m.schema_version == 2:
            if type(m.formal_eligible) is not bool or type(m.highway_allowed) is not bool:
                raise InputError("invalid measurement eligibility or highway flag")
            if not all(isinstance(v, str) and v for v in (m.run_id, m.input_hash, m.observation_id, m.departure_at)):
                raise InputError("invalid measurement provenance")
            utc_date(m.departure_at)
    return result


def review_template(cases: list[RouteCase], results: list[Measurement]) -> dict:
    record = lambda: {"status": "PENDING", "reviewer": "", "reviewed_at": "", "evidence": ""}
    return {"schema_version": 2, "run_id": results[0].run_id, "input_hash": cases_hash(cases),
            "results_hash": fingerprint([asdict(m) for m in results]),
            "highway": {c.route_id: {**record(), "observation_id": next(m.observation_id for m in results if m.route_id == c.route_id),
                "uses_highway": None, "road_type_reason": ""} for c in cases if not c.highway_allowed},
            "pairs": {key: record() for key, group in pair_groups(cases).items() if len(group) == 2},
            "policy": {key: record() for key in POLICY_REVIEWS}}


def reviewed_status(record: Any) -> str:
    if not isinstance(record, dict) or record.get("status") not in ("PASS", "FAIL"):
        return "PENDING"
    if not all(isinstance(record.get(k), str) and record[k].strip() for k in ("reviewer", "reviewed_at", "evidence")):
        return "PENDING"
    try:
        utc_date(record["reviewed_at"])
    except ValueError:
        return "PENDING"
    return record["status"]


def combine(statuses: list[str]) -> str:
    return "FAIL" if "FAIL" in statuses else "PASS" if statuses and all(s == "PASS" for s in statuses) else "PENDING"


def review_status(cases: list[RouteCase], results: list[Measurement], review: dict | None) -> tuple[str, str, str]:
    if not review:
        return "PENDING", "PENDING", "review file not supplied"
    if not isinstance(review, dict):
        return "PENDING", "PENDING", "review must be an object"
    template = review_template(cases, results)
    if any(review.get(k) != template[k] for k in ("schema_version", "run_id", "input_hash", "results_hash")):
        return "PENDING", "PENDING", "review belongs to different inputs or observations"
    for section in ("highway", "pairs", "policy"):
        if not isinstance(review.get(section), dict) or set(review[section]) != set(template[section]):
            return "PENDING", "PENDING", "review coverage does not match"
    statuses = []
    by_id = {m.route_id: m for m in results}
    for route_id, entry in review["highway"].items():
        m = by_id[route_id]
        s = reviewed_status(entry)
        if not isinstance(entry, dict) or not m.success or entry.get("observation_id") != m.observation_id:
            s = "PENDING"
        elif s != "PENDING":
            if entry.get("uses_highway") is True:
                s = "FAIL"
            elif entry.get("uses_highway") is not False:
                s = "PENDING"
            elif m.has_tolls is True and not (
                isinstance(entry.get("road_type_reason"), str) and entry["road_type_reason"].strip()
            ):
                s = "PENDING"
        statuses.append(s)
    for pair_id, group in pair_groups(cases).items():
        s = reviewed_status(review["pairs"].get(pair_id))
        if len(group) != 2 or not all(by_id[c.route_id].success for c in group):
            s = "PENDING"
        statuses.append(s)
    return combine(statuses), combine([reviewed_status(review["policy"][k]) for k in POLICY_REVIEWS]), "review records evaluated"


def summarize(cases: list[RouteCase], results: list[Measurement], *, review: dict | None = None,
              benchmark: dict | None = None, partial: bool = False) -> dict[str, Any]:
    by_id = {m.route_id: m for m in results}
    if len(by_id) != len(results) or set(by_id) != {c.route_id for c in cases}:
        raise InputError("results must match selected case IDs exactly")
    results = [by_id[c.route_id] for c in cases]
    digest = cases_hash(cases)
    v2 = all(m.schema_version == 2 for m in results)
    if v2 and (any(m.input_hash != digest for m in results) or len({m.run_id for m in results}) != 1):
        raise InputError("results input hash or run ID mismatch")
    if v2 and (len({m.observation_id for m in results}) != len(results) or any(
        m.highway_allowed != c.highway_allowed or m.baseline_seconds != c.apple_maps_seconds
        or (c.departure_at and utc_date(m.departure_at) != c.departure_at)
        for c, m in zip(cases, results)
    )):
        raise InputError("results observation conditions mismatch")
    if any((m.prefecture, m.scenario) != (c.prefecture, c.scenario) for c, m in zip(cases, results)):
        raise InputError("result case metadata mismatch")
    provenance = v2 and all(m.run_id and m.observation_id and m.departure_at and m.formal_eligible for m in results)
    success_count = sum(m.success for m in results)
    rate = success_count / len(cases)
    errors = [abs(by_id[c.route_id].expected_seconds - c.apple_maps_seconds) / c.apple_maps_seconds
              for c in cases if c.apple_maps_seconds and by_id[c.route_id].success]
    latencies = [m.latency_ms for m in results if m.success]
    median = statistics.median(errors) if errors else None
    p95, latency = _percentile(errors, .95), _percentile(latencies, .95)
    baseline_complete = all(c.apple_maps_seconds is not None for c in cases)
    policy_comparisons = {}
    for allowed in (True, False):
        values = [abs(by_id[c.route_id].expected_seconds - c.apple_maps_seconds) / c.apple_maps_seconds
                  for c in cases if c.highway_allowed is allowed and c.apple_maps_seconds and by_id[c.route_id].success]
        policy_comparisons['highway_allowed' if allowed else 'highway_avoided'] = {
            'comparison_count': len(values), 'conditions_match': allowed or HIGHWAY_AVOIDANCE_SUPPORTED,
            'median_relative_error': statistics.median(values) if values else None,
            'p95_relative_error': _percentile(values, .95)}
    ready = readiness(cases, partial)
    details = {}

    def gate(name: str, status: str, reason: str, required: bool = True):
        details[name] = {"status": status, "reason": reason, "required": required}

    gate("coverage_7_prefectures_20_each", "PASS" if all(sum(c.prefecture == p for c in cases) >= 20 for p in PREFECTURES) else "PENDING", "at least 20 cases per prefecture")
    gate("formal_input_ready", "PASS" if ready["formal_ready"] and provenance else "PENDING", "real routes, scenarios, pairs, comparison metadata and original v2 observations required")
    gate("success_rate_99pct", "PASS" if rate >= .99 else "FAIL", "successful routes / all selected routes >= 0.99")
    incompatible_avoidance = any(not c.highway_allowed for c in cases) and not HIGHWAY_AVOIDANCE_SUPPORTED
    gate("highway_avoidance_supported", "FAIL" if incompatible_avoidance else "PASS",
         "DirectionsAvoid supports Tolls only; highway avoidance including toll-free highways is unsupported")
    for name, value, limit in (("eta_median_error_15pct", median, .15), ("eta_p95_error_30pct", p95, .30)):
        gate(name, "PENDING" if incompatible_avoidance or not baseline_complete or rate < .99 or value is None else "PASS" if value <= limit else "FAIL",
             "matching route policies, all baselines and >=99% success required; numeric errors with toll-only avoidance are diagnostic")
    avoided = [by_id[c.route_id] for c in cases if not c.highway_allowed]
    toll_status = "FAIL" if any(m.has_tolls is True for m in avoided) else "PASS" if avoided and all(m.success and m.has_tolls is False for m in avoided) else "PENDING"
    gate("avoided_route_tolls_zero", toll_status, "diagnostic only: toll roads are not identical to highways", False)
    gate("single_call_latency_p95_under_4s", "PENDING" if latency is None else "PASS" if latency <= 4000 else "FAIL", "successful single calls only; use benchmark for acceptance", False)
    highway, policy, reason = review_status(cases, results, review) if provenance else ("PENDING", "PENDING", "original v2 observations required")
    gate("manual_highway_and_asymmetry_review", highway, reason)
    gate("privacy_terms_quota_review", policy, reason)
    from apple_maps_poc_benchmark import benchmark_status
    bench_status, bench_reason = benchmark_status(benchmark, digest, results[0].run_id, cases)
    gate("five_candidate_latency_p95_under_4s", bench_status, bench_reason)
    pairs = {}
    for key, group in pair_groups(cases).items():
        complete = len(group) == 2 and all(by_id[c.route_id].success for c in group)
        pairs[key] = {"route_ids": [c.route_id for c in group], "complete": complete,
                      "seconds_difference": by_id[group[1].route_id].expected_seconds - by_id[group[0].route_id].expected_seconds if complete else None,
                      "meters_difference": by_id[group[1].route_id].distance_meters - by_id[group[0].route_id].distance_meters if complete else None}
    def breakdown(key):
        groups = defaultdict(list)
        for m in results:
            groups[getattr(m, key) or "unknown"].append(m)
        return {k: {"case_count": len(v), "success_count": sum(m.success for m in v),
                    "failure_count": sum(not m.success for m in v)} for k, v in sorted(groups.items())}
    return {"schema_version": 2, "run_id": results[0].run_id or None, "input_hash": digest,
        "avoidance_contract": AVOIDANCE_CONTRACT,
        "eta_comparison_conditions_match": not incompatible_avoidance,
        "comparison_by_policy": policy_comparisons,
        "results_hash": fingerprint([asdict(m) for m in results]),
        "case_count": len(cases), "success_count": success_count, "success_rate": rate,
        "baseline_complete": baseline_complete, "comparison_count": len(errors),
        "median_relative_error": median, "p95_relative_error": p95, "p95_latency_ms": latency,
        "prefecture_counts": dict(sorted(Counter(c.prefecture for c in cases).items())),
        "by_prefecture": breakdown("prefecture"), "by_endpoint": breakdown("endpoint"),
        "http_status_counts": dict(Counter(str(m.status_code) for m in results)),
        "error_counts": dict(Counter(m.error or "unknown" for m in results if not m.success)),
        "failed_route_ids": [m.route_id for m in results if not m.success],
        "avoided_routes": {"total": len(avoided), "failed": sum(not m.success for m in avoided),
            "has_tolls_true": [m.route_id for m in avoided if m.has_tolls is True],
            "has_tolls_unknown": [m.route_id for m in avoided if m.has_tolls is None]},
        "readiness": ready, "pairs": pairs, "benchmark": benchmark,
        "gates": {k: v["status"] == "PASS" for k, v in details.items()}, "gate_details": details,
        "decision": combine([v["status"] for v in details.values() if v["required"]])}


def ensure_outputs(paths: list[Path], inputs: list[Path], overwrite: bool) -> None:
    resolved = [p.resolve() for p in paths]
    if len(set(resolved)) != len(resolved) or set(resolved) & {p.resolve() for p in inputs}:
        raise InputError("output paths must be distinct from each other and all inputs")
    if not overwrite and any(p.exists() for p in paths):
        raise InputError("output exists; choose a new path or use --overwrite")


def write_json(path: Path, value: Any, overwrite: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w" if overwrite else "x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")


def write_jsonl(path: Path, results: list[Measurement], overwrite: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w" if overwrite else "x", encoding="utf-8") as handle:
        for item in results:
            handle.write(json.dumps(asdict(item), ensure_ascii=False, allow_nan=False) + "\n")


def generate_template(path: Path, overwrite: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w" if overwrite else "x", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[f.name for f in fields(RouteCase)])
        writer.writeheader()
        for case in template_cases():
            row = asdict(case)
            row["highway_allowed"] = str(case.highway_allowed).lower()
            writer.writerow(row)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=Path("config/apple_maps_poc_routes.csv"))
    parser.add_argument("--output", type=Path, default=Path("output/apple_maps_poc_results.jsonl"))
    parser.add_argument("--summary", type=Path, default=Path("output/apple_maps_poc_summary.json"))
    for name in ("generate-template", "dry-run", "overwrite", "serve-review"):
        parser.add_argument("--" + name, action="store_true")
    for name in ("route-ids", "prefecture", "departure-at", "review-route"):
        parser.add_argument("--" + name)
    for name in ("failed-from", "review-file", "results-input", "review-template", "benchmark-config", "benchmark-input", "benchmark-output"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--benchmark-repeats", type=int, default=20)
    args = parser.parse_args(argv)
    try:
        if args.generate_template:
            generate_template(args.cases, args.overwrite)
            return 0
        cases = load_cases(args.cases)
        if args.departure_at:
            departure = utc_date(args.departure_at)
            cases = [replace(c, departure_at=c.departure_at or departure) for c in cases]
        if args.review_route:
            if args.results_input or args.route_ids or args.benchmark_config:
                raise InputError("review-route cannot combine with results-input, route-ids or benchmark-config")
            args.route_ids = args.review_route
        partial = bool(args.route_ids or args.prefecture or args.failed_from)
        cases = select_cases(cases, args.route_ids, args.prefecture, args.failed_from)
        from apple_maps_poc_benchmark import load_benchmark_config, run_benchmarks
        config = load_benchmark_config(args.benchmark_config, cases) if args.benchmark_config else None
        if args.benchmark_repeats < 1:
            raise InputError("benchmark repeats must be positive")
        if args.dry_run:
            print(json.dumps(readiness(cases, partial), ensure_ascii=False, indent=2))
            return 0
        if args.results_input and (args.serve_review or config):
            raise InputError("offline aggregation cannot retrieve new observations")
        if args.benchmark_input and not args.results_input:
            raise InputError("benchmark-input requires results-input from the same run")
        if args.benchmark_input and config:
            raise InputError("choose benchmark-input or benchmark-config")
        if args.benchmark_output and not config:
            raise InputError("benchmark-output requires benchmark-config")
        benchmark_path = args.benchmark_output or args.summary.with_name(args.summary.stem + "_benchmark.json")
        outputs = [args.summary] + ([] if args.results_input else [args.output])
        if args.review_template:
            outputs.append(args.review_template)
        if config:
            outputs.append(benchmark_path)
        inputs = [p for p in (args.cases, args.failed_from, args.results_input, args.review_file,
                             args.benchmark_config, args.benchmark_input) if p]
        ensure_outputs(outputs, inputs, args.overwrite)
        review = json.loads(args.review_file.read_text(encoding="utf-8")) if args.review_file else None
        benchmark = json.loads(args.benchmark_input.read_text(encoding="utf-8")) if args.benchmark_input else None
        from apple_maps_poc_review import ExpiringViews
        views = ExpiringViews() if args.serve_review or args.review_route else None
        if args.results_input:
            results = load_results(args.results_input)
        else:
            token = os.environ.get("APPLE_MAPS_ACCESS_TOKEN", "").strip()
            if not token:
                raise InputError("APPLE_MAPS_ACCESS_TOKEN is required")
            results = run(cases, token, partial=partial, directions=bool(args.review_route), review_views=views)
            # Preserve observations even if the optional benchmark is interrupted.
            write_jsonl(args.output, results, args.overwrite)
            if config:
                benchmark = run_benchmarks(config, cases, token, args.benchmark_repeats,
                                           results[0].run_id, cases_hash(cases))
                write_json(benchmark_path, benchmark, args.overwrite)
        summary = summarize(cases, results, review=review, benchmark=benchmark, partial=partial)
        write_json(args.summary, summary, args.overwrite)
        if args.review_template:
            write_json(args.review_template, review_template(cases, results), args.overwrite)
        print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))
        if views is not None:
            from apple_maps_poc_review import serve_views
            serve_views(views)
        return 0 if summary["decision"] == "PASS" else 1
    except (ValueError, TypeError, KeyError, OSError) as exc:
        # Do not echo arbitrary CSV/JSON values, paths or credentials in exceptions.
        safe = str(exc) if isinstance(exc, InputError) else (
            "output exists; choose a new path or use --overwrite" if isinstance(exc, FileExistsError)
            else "invalid input or unavailable file; check CSV/JSON values and paths")
        print(safe, file=sys.stderr)
        return 2


if __name__ == "__main__":
    # Sibling modules share this instance even when executed as a script.
    sys.modules["apple_maps_poc"] = sys.modules[__name__]
    raise SystemExit(main())
