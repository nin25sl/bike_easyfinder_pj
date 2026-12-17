"""Collect visible Apple Maps Web travel times, independently of Server API ETAs."""
import argparse
import asyncio
import csv
import json
import re
from dataclasses import asdict, fields, replace
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from playwright.async_api import async_playwright
from apple_maps_poc import RouteCase, fingerprint, load_cases, utc_now


def observation_conditions(case):
    return fingerprint({k: v for k, v in asdict(case).items()
                        if k not in ('apple_maps_seconds', 'baseline_observed_at', 'baseline_device')})


def parse_duration(text):
    if not text.strip():
        raise ValueError('empty visible duration')
    line = text.splitlines()[0].strip()
    if not re.fullmatch(r'(?:(\d+)\s*hr\s*)?(?:(\d+)\s*min)?', line) or not line:
        raise ValueError('unrecognized visible duration')
    hours = re.search(r'(\d+)\s*hr', line)
    minutes = re.search(r'(\d+)\s*min', line)
    value = (int(hours[1]) * 3600 if hours else 0) + (int(minutes[1]) * 60 if minutes else 0)
    if value <= 0:
        raise ValueError('nonpositive visible duration')
    return value


async def collect_one(browser, case):
    local = datetime.fromisoformat(case.departure_at.replace('Z', '+00:00')).astimezone(ZoneInfo('Asia/Tokyo'))
    if local.minute % 15 or local.second:
        raise ValueError('Web collection requires a quarter-hour departure')
    context = await browser.new_context(locale='en-US', timezone_id='Asia/Tokyo',
        viewport={'width':1440,'height':1000}, service_workers='block')
    # Routing disables the HTTP cache. No page HTML, screenshots or network bodies are saved.
    async def route_request(route):
        if route.request.resource_type in ('image', 'media', 'font'):
            await route.abort()
        else:
            await route.continue_()
    await context.route('**/*', route_request)
    page = await context.new_page()
    page.set_default_timeout(45000)
    try:
        params = {'source':f'{case.origin_lat},{case.origin_lng}',
                  'destination':f'{case.destination_lat},{case.destination_lng}', 'mode':'driving'}
        if not case.highway_allowed:
            params['avoid'] = 'highways'
        await page.goto('https://maps.apple.com/directions?' + urlencode(params),
                        wait_until='domcontentloaded', timeout=60000)
        from playwright.async_api import expect
        await page.get_by_role('button', name='Now', exact=True).click()
        await page.get_by_role('grid').wait_for()
        day = f'{local:%A, %B} {local.day}, {local.year}'
        date_button = page.get_by_role('button', name=day, exact=True)
        for _ in range(2):
            if await date_button.count():
                break
            month = page.get_by_role('region')
            previous_month = await month.inner_text()
            await page.get_by_role('button', name='􀆊', exact=True).click()
            await expect(month).not_to_have_text(previous_month)
        await date_button.click()
        await page.get_by_role('textbox', name='Time', exact=True).click()
        time_text = f'{local.hour % 12 or 12}:{local.minute:02d} ' + ('AM' if local.hour < 12 else 'PM')
        await page.get_by_role('option', name=time_text, exact=True).click()
        await expect(page.get_by_role('textbox', name='Time', exact=True)).to_have_value(time_text)
        await page.get_by_role('button', name='Apply', exact=True).click()
        expected_setting = f"Leave {local.strftime('%A')}, {time_text}"
        await page.get_by_role('button', name=expected_setting, exact=True).wait_for()
        await page.get_by_text('Based on predicted traffic', exact=True).first.wait_for()
        await page.get_by_role('progressbar', name='Loading', exact=True).wait_for(state='hidden')
        await page.wait_for_timeout(500)
        if await page.locator('#AvoidHighways').is_checked() != (not case.highway_allowed):
            raise ValueError('highway checkbox mismatch')
        if await page.locator('#AvoidTolls').is_checked():
            raise ValueError('unexpected toll avoidance')
        details = page.get_by_role('button', name='Route Details').first
        row = details.locator('xpath=ancestor::*[@role="listitem" or self::li][1]')
        visible = await row.inner_text()
        seconds = parse_duration(visible)
        return {'route_id':case.route_id, 'success':True, 'seconds':seconds,
                'conditions_hash':observation_conditions(case),
                'observed_at':utc_now(), 'departure_at':case.departure_at,
                'departure_setting':expected_setting, 'highway_allowed':case.highway_allowed,
                'baseline_device':'Apple Maps Web / Google Chrome / en-US / Asia-Tokyo',
                'visible_route_summary':visible, 'display_resolution_seconds':60,
                'source_label':await page.get_by_placeholder('From', exact=True).input_value(),
                'destination_label':await page.get_by_placeholder('To', exact=True).input_value()}
    finally:
        await context.close()


async def collect(cases, evidence_path, concurrency, chrome, existing=None):
    semaphore = asyncio.Semaphore(concurrency)
    results = dict(existing or {})
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=chrome, headless=True, args=['--disable-gpu'])
        async def worker(case):
            async with semaphore:
                record = None
                for attempt in range(1, 3):
                    try:
                        record = await collect_one(browser, case)
                        record['attempts'] = attempt
                        break
                    except Exception as exc:
                        record = {'route_id':case.route_id, 'success':False,
                                  'error_type':type(exc).__name__, 'attempts':attempt}
                        if isinstance(exc, ValueError):
                            record['reason'] = str(exc)
                results[case.route_id] = record
                with evidence_path.open('a', encoding='utf-8') as f:
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')
                print(json.dumps({'collected':len(results), 'total':len(cases),
                                  'route_id':case.route_id, 'success':record['success']},ensure_ascii=False), flush=True)
        try:
            await asyncio.gather(*(worker(c) for c in cases if not results.get(c.route_id,{}).get('success')))
        finally:
            await browser.close()
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--evidence', type=Path, required=True)
    p.add_argument('--concurrency', type=int, default=2)
    p.add_argument('--limit', type=int)
    p.add_argument('--resume-evidence',type=Path)
    p.add_argument('--chrome', default='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    a=p.parse_args()
    if a.output.exists() or a.evidence.exists() or not 1 <= a.concurrency <= 5:
        p.error('Use fresh output paths and concurrency 1..5')
    cases=load_cases(a.cases)
    selected=cases[:a.limit] if a.limit else cases
    a.evidence.parent.mkdir(parents=True,exist_ok=True)
    existing={}
    if a.resume_evidence:
        by_id={c.route_id:c for c in selected}
        for line in a.resume_evidence.read_text(encoding='utf-8').splitlines():
            r=json.loads(line)
            if r.get('success'):
                c=by_id.get(r['route_id'])
                if c is None or r.get('conditions_hash') != observation_conditions(c):
                    p.error('Resume evidence does not match selected inputs')
                existing[c.route_id]=r
    records=asyncio.run(collect(selected,a.evidence,a.concurrency,a.chrome,existing))
    enriched=[]
    for c in cases:
        r=records.get(c.route_id,{})
        enriched.append(replace(c, apple_maps_seconds=r['seconds'],baseline_observed_at=r['observed_at'],
                               baseline_device=r['baseline_device']) if r.get('success') else c)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=[x.name for x in fields(RouteCase)]);w.writeheader()
        for c in enriched:
            row=asdict(c);row['highway_allowed']=str(c.highway_allowed).lower();w.writerow(row)
    print(json.dumps({'success_count':sum(r['success'] for r in records.values()),'requested':len(selected)}))


if __name__=='__main__':
    main()
