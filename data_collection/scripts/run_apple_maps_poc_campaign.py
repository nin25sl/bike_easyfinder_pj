"""Run a sourced PoC campaign with in-memory credentials and an untouched human review queue."""
import argparse
import asyncio
import json
import re
import uuid
from dataclasses import asdict
from pathlib import Path

import httpx
from apple_maps_poc import (API_ROOT, AVOIDANCE_CONTRACT, _request_case, cases_hash, fingerprint,
    load_cases, parse_response, request_params, review_template, summarize, utc_now, write_json, write_jsonl)
from apple_maps_poc_auth import MapsTokenProvider
from apple_maps_poc_benchmark import benchmark_trial, group_summary, load_benchmark_config
from apple_maps_poc_review import ExpiringViews, serve_views


async def performance(config, cases, provider, repeats, run_id, digest, outdir):
    groups = []
    for definition in config['groups']:
        trials = []
        token = provider.access_token()
        async with httpx.AsyncClient(base_url=API_ROOT, headers={'Authorization':'Bearer '+token,
                'Accept':'application/json'}, timeout=4,
                limits=httpx.Limits(max_connections=5, max_keepalive_connections=5)) as client:
            for n in range(repeats):
                trial = await benchmark_trial(client, definition, cases)
                trials.append(trial)
                with (outdir / 'benchmark-trials.jsonl').open('a', encoding='utf-8') as f:
                    f.write(json.dumps({'group_id':definition['group_id'], 'trial':n+1, **trial})+'\n')
                if (n+1) % 5 == 0:
                    print(json.dumps({'phase':'benchmark','group':definition['group_id'],
                                      'completed':n+1,'repeats':repeats}),flush=True)
        groups.append(group_summary(definition,trials))
    return {'schema_version':2,'run_id':run_id,'input_hash':digest,'config_hash':fingerprint(config),
            'config':config,'groups':groups,'scope':'provider_round_trip_and_outbound_geometry',
            'deadline_ms':4000,'avoidance_contract':AVOIDANCE_CONTRACT}


def contrast_checks(cases, provider, outdir):
    records = []
    with httpx.Client(base_url=API_ROOT, timeout=15) as client:
        for c in cases:
            # Long-distance outward corridors: both policies, each prefecture.
            if int(c.route_id.rsplit('-',1)[1]) not in (13,14,17,18):
                continue
            client.headers['Authorization'] = 'Bearer ' + provider.access_token()
            ep,params=request_params(c,c.departure_at,directions=True)
            record={'route_id':c.route_id,'highway_allowed':c.highway_allowed,
                    'provider_avoid':params.get('avoid'),'observed_at':utc_now(),
                    'departure_at':c.departure_at,'http_status':0}
            try:
                response=client.get(ep,params=params)
                record['http_status']=response.status_code
                items,body=parse_response(response,ep)
                route=body['routes'][0]
                steps=[body['steps'][i].get('instructions','') for i in route.get('stepIndexes',[])]
                # Names are diagnostic signals; do not certify road class or human review.
                record.update(seconds=items[0]['seconds'],distance_meters=items[0]['distance'],
                    has_tolls=items[0]['tolls'],route_name=route.get('name'),
                    highway_step_signals=[s for s in steps if re.search(r'expressway|motorway|高速|自動車道',s,re.I)],
                    human_review_status='PENDING')
            except Exception as exc:
                record['error_type']=type(exc).__name__
            records.append(record)
            print(json.dumps({'phase':'contrast','route_id':c.route_id,'http_status':record['http_status']}),flush=True)
    write_json(outdir/'highway-contrasts.json',records)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases',type=Path,required=True)
    p.add_argument('--benchmark-config',type=Path,required=True)
    p.add_argument('--outdir',type=Path,required=True)
    p.add_argument('--team-id',required=True)
    p.add_argument('--key-id',required=True)
    p.add_argument('--key-path',type=Path,required=True)
    p.add_argument('--benchmark-repeats',type=int,default=20)
    p.add_argument('--serve-review',action='store_true')
    a=p.parse_args()
    if a.outdir.exists():
        p.error('Use a new campaign directory')
    if a.benchmark_repeats < 1:
        p.error('Repeats must be positive')
    cases=load_cases(a.cases)
    if any(not c.apple_maps_seconds or not c.departure_at or not c.baseline_observed_at or not c.baseline_device for c in cases):
        p.error('Complete independently observed baselines before the campaign')
    config=load_benchmark_config(a.benchmark_config,cases)
    provider=MapsTokenProvider(a.team_id,a.key_id,a.key_path)
    provider.access_token()
    run_id,digest=str(uuid.uuid4()),cases_hash(cases)
    a.outdir.mkdir(parents=True)
    write_json(a.outdir/'manifest.json',{'run_id':run_id,'input_hash':digest,'started_at':utc_now(),
        'baseline_source':'Apple Maps Web (user-approved change from native app)',
        'avoidance_contract':AVOIDANCE_CONTRACT,
        'cases_file':str(a.cases),'benchmark_config':str(a.benchmark_config)})
    contrast_checks(cases,provider,a.outdir)
    benchmark=asyncio.run(performance(config,cases,provider,a.benchmark_repeats,run_id,digest,a.outdir))
    write_json(a.outdir/'benchmark.json',benchmark)
    results=[]
    views=ExpiringViews() if a.serve_review else None
    try:
        with httpx.Client(base_url=API_ROOT,timeout=4) as client:
            for c in cases:
                client.headers['Authorization']='Bearer '+provider.access_token()
                m=_request_case(client,c,run_id=run_id,input_hash=digest,formal_eligible=True,review_views=views)
                results.append(m)
                with (a.outdir/'results.jsonl').open('a',encoding='utf-8') as f:
                    f.write(json.dumps(asdict(m),ensure_ascii=False)+'\n')
                if len(results)%10==0:
                    print(json.dumps({'phase':'measure','completed':len(results),'total':len(cases),
                                      'success_count':sum(m.success for m in results)}),flush=True)
        summary=summarize(cases,results,benchmark=benchmark)
        write_json(a.outdir/'summary.json',summary)
        write_json(a.outdir/'review.json',review_template(cases,results))
        print(json.dumps({'phase':'complete','decision':summary['decision'],
            'success_count':summary['success_count'],'case_count':summary['case_count'],
            'median_relative_error':summary['median_relative_error'],'p95_relative_error':summary['p95_relative_error'],
            'gate_details':summary['gate_details']},ensure_ascii=False,indent=2),flush=True)
        if views is not None:
            serve_views(views)
    finally:
        if views is not None:
            views.clear()
    return 0 if summary['decision'] == 'PASS' else 1


if __name__=='__main__':
    raise SystemExit(main())
