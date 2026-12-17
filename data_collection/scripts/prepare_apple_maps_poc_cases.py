"""Build 140 real-location cases: five corridors, both directions and highway settings."""
import argparse
import csv
import json
from dataclasses import asdict, fields
from pathlib import Path

from apple_maps_poc import RouteCase, utc_date, validate_cases, write_json
from apple_maps_poc_benchmark import validate_benchmark_config


def build(locations, departure):
    cases, groups, metadata = [], [], {}
    for prefecture, places in locations.items():
        if len(places) != 6:
            raise ValueError('Each prefecture requires an origin and five destinations')
        prefecture_code = dict(fukuoka='40', saga='41', nagasaki='42', kumamoto='43',
                               oita='44', miyazaki='45', kagoshima='46').get(prefecture)
        if not prefecture_code or any(str(p.get('address_code', '')).zfill(5)[:2] != prefecture_code for p in places):
            raise ValueError('Location municipality code must match its prefecture')
        origin, *destinations = places
        forward = {True: [], False: []}
        for corridor, destination in enumerate(destinations):
            category = ('urban', 'mountain', 'coastal', 'highway', 'highway')[corridor]
            for reverse in (False, True):
                for allowed in (True, False):
                    start, end = (destination, origin) if reverse else (origin, destination)
                    route_id = f'{prefecture}-{corridor * 4 + int(reverse) * 2 + (1 if allowed else 2):02d}'
                    scenario = category if category != 'highway' else ('highway_allowed' if allowed else 'highway_avoided')
                    c = RouteCase(route_id, prefecture, scenario,
                        round(start['latitude'], 6), round(start['longitude'], 6),
                        round(end['latitude'], 6), round(end['longitude'], 6), allowed, None,
                        departure, '', '', f'{prefecture}-corridor{corridor+1}-' + ('allowed' if allowed else 'avoided'))
                    cases.append(c)
                    if not reverse:
                        forward[allowed].append(route_id)
                    metadata[route_id] = {'origin': start['name'], 'destination': end['name'],
                        'origin_source': start['source_url'], 'destination_source': end['source_url'],
                        'corridor': f'{prefecture}-corridor{corridor+1}', 'direction': 'return' if reverse else 'outbound',
                        'scenario_basis': 'urban administrative center' if corridor == 0 else
                            'mountain-area destination' if corridor == 1 else 'coastal-area destination' if corridor == 2 else
                            'intercity corridor selected to test highway avoidance',
                        'road_access_verified': False, 'highway_contrast_verified': False}
        for allowed in (True, False):
            ids = forward[allowed]
            groups.append({'group_id': f'{prefecture}-' + ('allowed' if allowed else 'avoided'),
                           'route_ids': ids, 'highway_allowed': allowed,
                           'stay_seconds': {route_id: 1800 for route_id in ids}})
    validate_cases(cases)
    config = {'groups': groups}
    validate_benchmark_config(config, cases)
    return cases, config, metadata


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--locations', type=Path, required=True)
    p.add_argument('--departure-at', required=True)
    p.add_argument('--cases', type=Path, required=True)
    p.add_argument('--benchmark-config', type=Path, required=True)
    p.add_argument('--metadata', type=Path, required=True)
    a = p.parse_args()
    for path in (a.cases, a.benchmark_config, a.metadata):
        if path.exists():
            p.error('Output exists; choose new filenames')
    cases, config, metadata = build(json.loads(a.locations.read_text()), utc_date(a.departure_at))
    a.cases.parent.mkdir(parents=True, exist_ok=True)
    with a.cases.open('x', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=[x.name for x in fields(RouteCase)])
        w.writeheader()
        for c in cases:
            row = asdict(c); row['highway_allowed'] = str(c.highway_allowed).lower(); w.writerow(row)
    write_json(a.benchmark_config, config)
    write_json(a.metadata, metadata)
    print(json.dumps({'case_count': len(cases), 'benchmark_groups': len(config['groups']),
                      'baseline_complete': False}))


if __name__ == '__main__':
    main()
