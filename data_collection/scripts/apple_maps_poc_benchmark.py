"""Five-candidate provider benchmark with a single end-to-end deadline."""
from __future__ import annotations

import asyncio
import json
import math
import time
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import httpx

from apple_maps_poc import (API_ROOT, InputError, RouteCase, ResponseIssue, _percentile, fingerprint,
                            parse_response, request_params, utc_now)
from apple_maps_poc_review import extract_view


def load_benchmark_config(path: Path, cases: list[RouteCase]) -> dict:
    config = json.loads(path.read_text(encoding="utf-8"))
    validate_benchmark_config(config, cases)
    return config


def validate_benchmark_config(config: dict, cases: list[RouteCase]) -> None:
    if not isinstance(config, dict):
        raise InputError("benchmark config must be an object")
    groups = config.get("groups")
    by_id = {c.route_id: c for c in cases}
    if not isinstance(groups, list) or not groups:
        raise InputError("benchmark requires nonempty groups")
    seen = set()
    for g in groups:
        if not isinstance(g, dict) or not isinstance(g.get("group_id"), str) or not g["group_id"] or g["group_id"] in seen:
            raise InputError("benchmark group IDs must be unique")
        seen.add(g["group_id"])
        ids, stays = g.get("route_ids"), g.get("stay_seconds")
        if (not isinstance(ids, list) or len(ids) != 5 or any(not isinstance(i, str) for i in ids)
            or len(set(ids)) != 5 or any(i not in by_id for i in ids)):
            raise InputError("benchmark requires five distinct known route IDs")
        if not isinstance(stays, dict) or set(stays) != set(ids) or any(type(v) is not int or v < 0 for v in stays.values()):
            raise InputError("benchmark requires nonnegative stay_seconds for every candidate")
        selected = [by_id[i] for i in ids]
        if type(g.get("highway_allowed")) is not bool or any(c.highway_allowed != g["highway_allowed"] for c in selected):
            raise InputError("benchmark highway settings must match cases")
        if len({(c.origin_lat, c.origin_lng) for c in selected}) != 1:
            raise InputError("benchmark candidates must share an origin")
        if len({(c.destination_lat, c.destination_lng) for c in selected}) != 5:
            raise InputError("benchmark destinations must be distinct")
        if len({c.departure_at for c in selected}) != 1:
            raise InputError("benchmark departure dates must match")


async def benchmark_trial(client: httpx.AsyncClient, group: dict, cases: list[RouteCase], *,
                          deadline_seconds: float = 4, clock=time.perf_counter) -> dict:
    selected = {c.route_id: c for c in cases}
    routes = [selected[i] for i in group["route_ids"]]
    departure = routes[0].departure_at or utc_now()
    semaphore = asyncio.Semaphore(5)
    started = clock()
    calls = 0
    failures = []
    completed = set()

    async def request(endpoint, params, count=1, geometry=False):
        nonlocal calls
        async with semaphore:
            calls += 1
            try:
                response = await client.get(endpoint, params=params)
                items, body = parse_response(response, endpoint, count)
                if geometry:
                    try:
                        extract_view(body, {})
                    except (KeyError, IndexError, TypeError, ValueError):
                        raise ResponseIssue("invalid_geometry") from None
                return items
            except ResponseIssue as exc:
                failures.append(exc.kind)
            except httpx.TimeoutException:
                failures.append("timeout")
            except httpx.RequestError:
                failures.append("transport_error")
            return None

    async def reverse(c, seconds):
        try:
            return_date = (datetime.fromisoformat(departure.replace("Z", "+00:00")) +
                           timedelta(seconds=seconds + group["stay_seconds"][c.route_id])).isoformat().replace("+00:00", "Z")
        except OverflowError:
            failures.append("return_date_out_of_range")
            return None
        back = replace(c, origin_lat=c.destination_lat, origin_lng=c.destination_lng,
                       destination_lat=c.origin_lat, destination_lng=c.origin_lng)
        endpoint, params = request_params(back, return_date)
        return await request(endpoint, params)

    async def allowed_candidate(c, item):
        endpoint, params = request_params(c, departure, directions=True)
        back, geometry = await asyncio.gather(reverse(c, item["seconds"]), request(endpoint, params, geometry=True))
        if back is not None and geometry is not None:
            completed.add(c.route_id)

    async def avoided_candidate(c):
        endpoint, params = request_params(c, departure)
        outbound = await request(endpoint, params, geometry=True)
        if outbound is not None and await reverse(c, outbound[0]["seconds"]) is not None:
            completed.add(c.route_id)

    async def workflow():
        if group["highway_allowed"]:
            endpoint, params = request_params(routes[0], departure)
            params["destinations"] = "|".join(f"{c.destination_lat},{c.destination_lng}" for c in routes)
            outbound = await request(endpoint, params, count=5)
            if outbound is not None:
                by_destination = {item["destination"]: item for item in outbound}
                if len(by_destination) != 5 or any((c.destination_lat, c.destination_lng) not in by_destination for c in routes):
                    failures.append("destination_mismatch")
                    return
                await asyncio.gather(*(allowed_candidate(c, by_destination[(c.destination_lat, c.destination_lng)]) for c in routes))
        else:
            await asyncio.gather(*(avoided_candidate(c) for c in routes))

    expired = False
    try:
        async with asyncio.timeout(deadline_seconds):
            await workflow()
    except TimeoutError:
        expired = True
    latency = (clock() - started) * 1000
    expired = expired or latency > deadline_seconds * 1000
    return {"success": len(completed) == 5 and not failures and not expired,
            "latency_ms": round(latency, 3), "deadline_exceeded": expired,
            "call_count": calls, "completed_candidates": len(completed),
            "errors": failures, "departure_at": departure}


def group_summary(group: dict, trials: list[dict]) -> dict:
    # An incomplete operation has no finite completion time. Serialize as null,
    # not JSON Infinity; retain its observed duration separately in trials.
    p95 = _percentile([t["latency_ms"] if t["success"] else float("inf") for t in trials], .95)
    return {"group_id": group["group_id"], "highway_allowed": group["highway_allowed"],
            "trial_count": len(trials), "success_rate": sum(t["success"] for t in trials) / len(trials),
            "p95_latency_ms": p95 if p95 != float("inf") else None,
            "p95_includes_incomplete": p95 == float("inf"),
            "deadline_exceeded_count": sum(t["deadline_exceeded"] for t in trials),
            "call_count": sum(t["call_count"] for t in trials), "trials": trials}


async def _run(config, cases, token, repeats, run_id, digest):
    groups = []
    async with httpx.AsyncClient(base_url=API_ROOT, headers={"Authorization": f"Bearer {token}",
                                 "Accept": "application/json"}, timeout=4,
                                 limits=httpx.Limits(max_connections=5, max_keepalive_connections=5)) as client:
        for group in config["groups"]:
            trials = [await benchmark_trial(client, group, cases) for _ in range(repeats)]
            groups.append(group_summary(group, trials))
    return {"schema_version": 2, "run_id": run_id, "input_hash": digest,
            "config_hash": fingerprint(config), "config": config, "groups": groups,
            "scope": "provider_round_trip_and_outbound_geometry", "deadline_ms": 4000}


def run_benchmarks(config, cases, token, repeats, run_id, digest):
    return asyncio.run(_run(config, cases, token, repeats, run_id, digest))


def benchmark_status(benchmark: dict | None, digest: str, run_id: str, cases: list[RouteCase] | None = None) -> tuple[str, str]:
    if not benchmark:
        return "PENDING", "benchmark not supplied"
    if not isinstance(benchmark, dict) or any(benchmark.get(k) != v for k, v in
        (("schema_version", 2), ("input_hash", digest), ("run_id", run_id),
         ("scope", "provider_round_trip_and_outbound_geometry"), ("deadline_ms", 4000))):
        return "PENDING", "benchmark provenance or scope mismatch"
    groups = benchmark.get("groups", [])
    config = benchmark.get("config", {})
    if not isinstance(config, dict) or benchmark.get("config_hash") != fingerprint(config):
        return "PENDING", "benchmark config mismatch"
    declared = config.get("groups", [])
    if cases is not None:
        try:
            validate_benchmark_config(config, cases)
        except InputError:
            return "PENDING", "benchmark config does not match cases"
    if (not isinstance(groups, list) or not groups or not isinstance(declared, list)
        or any(not isinstance(g, dict) for g in groups + declared)
        or len(groups) != len(declared)
        or len({g.get("group_id") for g in groups}) != len(groups)
        or {g.get("group_id") for g in groups} != {g.get("group_id") for g in declared}):
        return "PENDING", "benchmark groups missing"
    outcomes = []
    for group in groups:
        definition = next(g for g in declared if g["group_id"] == group["group_id"])
        if group.get("highway_allowed") is not definition.get("highway_allowed"):
            return "PENDING", "benchmark highway setting mismatch"
        trials = group.get("trials", [])
        if not isinstance(trials, list) or not trials:
            outcomes.append("PENDING")
            continue
        if any(not isinstance(t, dict) or type(t.get("success")) is not bool
               or type(t.get("latency_ms")) not in (int, float) or not math.isfinite(t["latency_ms"]) or t["latency_ms"] < 0
               or type(t.get("deadline_exceeded")) is not bool
               or type(t.get("call_count")) is not int or not isinstance(t.get("errors"), list)
               or (t["success"] and (t.get("completed_candidates") != 5 or t.get("deadline_exceeded") or t.get("errors")
                   or t["call_count"] != (11 if group["highway_allowed"] else 10)))
               for t in trials):
            return "PENDING", "invalid benchmark trials"
        # Recompute rather than trusting edited aggregate numbers.
        actual = group_summary(group, trials)
        outcomes.append("PENDING" if len(trials) < 20 else
                        "PASS" if actual["success_rate"] >= .99 and actual["p95_latency_ms"] is not None
                        and actual["p95_latency_ms"] <= 4000 else "FAIL")
    if "FAIL" in outcomes:
        return "FAIL", "a group failed success rate or the four-second deadline"
    if {g.get("highway_allowed") for g in groups} != {True, False} or "PENDING" in outcomes:
        return "PENDING", "both highway settings and >=20 trials per group required"
    return "PASS", "all groups: >=99% complete success and all-trial p95 <=4s"
