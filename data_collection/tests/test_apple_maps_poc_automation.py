import importlib.util
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
from prepare_apple_maps_poc_cases import build
from apple_maps_poc import pair_groups


def test_real_case_builder_coverage_and_policy_pairs():
    sources = json.loads((Path(__file__).parents[1] / 'config/apple_maps_poc_locations_v2.json').read_text())
    cases, config, metadata = build(sources, '2026-10-01T01:00:00Z')
    assert len(cases) == 140 and len(config['groups']) == 14
    assert len(pair_groups(cases)) == 70
    assert sum(not c.highway_allowed for c in cases) == 70
    assert all(c.apple_maps_seconds is None for c in cases)
    assert all(m['origin_source'].startswith('https://msearch.gsi.go.jp/') for m in metadata.values())
    for index in range(0, 140, 2):
        a, b = cases[index:index+2]
        assert a.highway_allowed and not b.highway_allowed
        assert (a.origin_lat, a.origin_lng, a.destination_lat, a.destination_lng) == (
            b.origin_lat, b.origin_lng, b.destination_lat, b.destination_lng)


def test_builder_rejects_same_name_location_in_wrong_prefecture():
    sources = json.loads((Path(__file__).parents[1] / 'config/apple_maps_poc_locations_v1.json').read_text())
    with pytest.raises(ValueError, match='municipality code'):
        build(sources, '2026-10-01T01:00:00Z')


def test_web_evidence_bound_to_coordinates():
    pytest.importorskip('playwright')
    from dataclasses import replace
    from apple_maps_poc import load_cases
    from collect_apple_maps_web_baselines import observation_conditions
    case = load_cases(Path(__file__).parents[1] / 'config/apple_maps_poc_routes_formal_v2.csv')[0]
    assert observation_conditions(case) != observation_conditions(replace(case, destination_lat=34.0))
    assert observation_conditions(case) == observation_conditions(replace(case, apple_maps_seconds=120))


@pytest.mark.parametrize('text,seconds', [('7 min\n10:07 AM ETA',420),('1 hr 12 min\nFastest',4320),('2 hr',7200)])
def test_web_display_duration_parser(text, seconds):
    pytest.importorskip('playwright')
    from collect_apple_maps_web_baselines import parse_duration
    assert parse_duration(text) == seconds


def test_web_display_parser_does_not_invent_baseline():
    pytest.importorskip('playwright')
    from collect_apple_maps_web_baselines import parse_duration
    for text in ('No route', 'Loading', '0 min', ''):
        with pytest.raises(ValueError):
            parse_duration(text)


def test_token_refresh_never_persists_credentials(tmp_path, monkeypatch):
    pytest.importorskip('jwt')
    import apple_maps_poc_auth as auth
    key = tmp_path / 'private.p8'
    key.write_text('test-key')
    monkeypatch.setattr(auth.jwt, 'encode', lambda *a, **k: 'auth-secret')
    times = [1000]
    monkeypatch.setattr(auth.time, 'time', lambda: times[0])
    requests = []
    class Response:
        status_code = 200
        def json(self):
            return {'accessToken':'access-secret', 'expiresInSeconds':1800}
    class Client:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def get(self, url, headers):
            assert headers['Authorization'] == 'Bearer auth-secret'
            requests.append(url)
            return Response()
    monkeypatch.setattr(auth.httpx, 'Client', Client)
    provider = auth.MapsTokenProvider('test-team', 'test-key-id', key)
    assert provider.access_token() == provider.access_token() == 'access-secret'
    assert len(requests) == 1
    times[0] = 2700
    assert provider.access_token() == 'access-secret'
    assert len(requests) == 2
    assert list(tmp_path.iterdir()) == [key]
