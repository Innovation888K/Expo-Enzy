#!/usr/bin/env python3
"""Fetch recommended names for every EC number in the atlas from ExPASy ENZYME.

Output data/ec_names.json  {ec: {"name": str, "class": str, "accepted": bool}}

Partial numbers (5.4.4.-, 5.-.-.-) have no single accepted name; for those the
script records the parent class title so the site can say "unclassified
isomerase" instead of printing a bare dash. Results are cached: rerun only
picks up EC numbers that are missing from the cache.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
CACHE = os.path.join(DATA, 'ec_names.json')
UA = {'User-Agent': 'exposure-target-atlas/1.0 (academic database; contact via site)'}

CLASS_TITLE = {
    '1': 'Oxidoreductases',
    '2': 'Transferases',
    '3': 'Hydrolases',
    '4': 'Lyases',
    '5': 'Isomerases',
    '6': 'Ligases',
    '7': 'Translocases',
}


def enzymes():
    import csv
    with open(os.path.join(DATA, 'out', 'enzyme.csv'), newline='', encoding='utf-8') as fh:
        return [r['ec'] for r in csv.DictReader(fh)]


def parse(html):
    title = re.search(r'<title>(.*?)</title>', html, re.S)
    title = title.group(1).strip() if title else ''
    name = ''
    # A merged EC number has no accepted name; it lists where it went.
    transfers = re.findall(r'Transferred entry:\s*<a[^>]*>(.*?)</a>', html, re.S)
    if transfers:
        targets = []
        for t in transfers:
            t = re.sub(r'<[^>]+>', '', t).strip()
            # The last link in a merged entry concatenates two numbers without
            # a separator: "1.11.1.28and 1.11.1.29".
            targets.extend(x.strip() for x in re.split(r'\s*and\s+', t) if x.strip())
        return 'Transferred to %s' % ', '.join(targets), title
    # ExPASy marks the recommended name up as schema.org metadata.
    m = re.search(r'property="schema:name"[^>]*>(.*?)</strong>', html, re.S)
    if m:
        name = re.sub(r'<[^>]+>', '', m.group(1)).strip()
    if not name:
        # fall back to the page title: "ENZYME - 5.1.3.8 N-acylglucosamine 2-epimerase"
        m = re.search(r'ENZYME\s*[-:]\s*[\d.\-]+\s+(.+)$', title)
        if m:
            name = m.group(1).strip()
    return name, title


def main():
    cache = json.load(open(CACHE, encoding='utf-8')) if os.path.exists(CACHE) else {}
    # Older cache entries stored ExPASy's page heading verbatim.
    for rec in cache.values():
        name = rec.get('name') or ''
        if name.startswith('Transferred entry:'):
            rec['name'] = 'Transferred to' + name[len('Transferred entry:'):]
    # Refetch full EC numbers whose cached name is empty or malformed (the first
    # parser missed ExPASy's markup, and merged entries yielded fragments such as
    # "and 1.11.1.29"). Partial numbers (-) have no single name by construction,
    # and numbers ExPASy answers with an error page are not retried forever.
    def needs_fetch(ec):
        if ec not in cache:
            return True
        if '-' in ec or cache[ec].get('error'):
            return False
        name = cache[ec].get('name') or ''
        return not name or name.startswith('and ')

    todo = [e for e in enzymes() if needs_fetch(e)]
    print('cached %d, to fetch %d' % (len(cache), len(todo)))
    for i, ec in enumerate(todo, 1):
        url = 'https://enzyme.expasy.org/EC/%s' % ec
        try:
            req = urllib.request.Request(url, headers=UA)
            html = urllib.request.urlopen(req, timeout=25).read().decode('utf-8', 'replace')
            name, title = parse(html)
            accepted = bool(name) and not name.startswith('ENZYME')
            cache[ec] = {'name': name if accepted else '', 'class': CLASS_TITLE.get(ec[0], ''),
                         'accepted': accepted}
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
            cache[ec] = {'name': '', 'class': CLASS_TITLE.get(ec[0], ''), 'accepted': False,
                         'error': str(exc)[:120]}
        if i % 25 == 0:
            json.dump(cache, open(CACHE, 'w', encoding='utf-8'), indent=1)
            print('  %d/%d %s -> %s' % (i, len(todo), ec, cache[ec].get('name') or cache[ec].get('error', '')))
            time.sleep(2)
        else:
            time.sleep(0.6)
    json.dump(cache, open(CACHE, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    ok = sum(1 for v in cache.values() if v.get('accepted'))
    print('done: %d of %d EC numbers have an accepted name' % (ok, len(cache)))


if __name__ == '__main__':
    main()
