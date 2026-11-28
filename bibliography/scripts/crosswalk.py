"""Crosswalk Anything But Routine 4.0 units to 5.0 units. Exact, then key, then close text; unique or dropped."""
import json, re, sys, csv, unicodedata, collections, difflib
U4 = json.load(open(sys.argv[1])); U5 = json.load(open(sys.argv[2]))
STOP = {'the','a','an','of','and','books','book','press','editions','edition','inc','ltd','co','publishers'}
def norm(s):
    s = re.sub(r'\{M&M[^}]*\}', ' ', s)
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.findall(r'[a-z0-9]+', s))
def toks(s): return frozenset(t for t in norm(s).split() if t not in STOP)
def key(u):
    if u['periodical']: return ('p', toks(u['periodical']), frozenset(re.findall(r'[a-z0-9]+', norm(u['cite'][len(u['periodical']):].split('{')[0]))))
    if u['publisher'] and u['date']: return ('m', toks(u['title']), toks(u['publisher']), u['year'] or norm(u['date']), toks(u['ctx_group']))
    return None
for u in U4 + U5:
    full = u['cite'] if u['level'] == 'entry' else (u.get('full') or (u['title'] + ' | ' + u['cite']))
    u['_n'] = norm(full); u['_k'] = key(u)
res = {}; used5 = set()
def assign(u4, u5, how):
    res[u4['id']] = (u5['id'], how); used5.add(u5['id'])
by5 = collections.defaultdict(list)
for sec in 'ABCDEFGHI':
    a = [u for u in U4 if u['sec'] == sec]; b = [u for u in U5 if u['sec'] == sec]
    # 1 exact text
    idx = collections.defaultdict(list)
    for u in b: idx[u['_n']].append(u)
    cnt4 = collections.Counter(u['_n'] for u in a)
    for u in a:
        c = idx.get(u['_n'], [])
        if len(c) == 1 and cnt4[u['_n']] == 1: assign(u, c[0], 'same text')
    # 2 key
    idx = collections.defaultdict(list)
    for u in b:
        if u['_k'] and u['id'] not in used5: idx[u['_k']].append(u)
    cnt4 = collections.Counter(u['_k'] for u in a if u['id'] not in res and u['_k'])
    for u in a:
        if u['id'] in res or not u['_k']: continue
        c = [x for x in idx.get(u['_k'], []) if x['id'] not in used5]
        if len(c) == 1 and cnt4[u['_k']] == 1: assign(u, c[0], 'same title, publisher and date' if u['_k'][0] == 'm' else 'same periodical issue')
    # 3 close text
    rest5 = [u for u in b if u['id'] not in used5]
    for u in a:
        if u['id'] in res: continue
        sm = difflib.SequenceMatcher(None, autojunk=False); sm.set_seq2(u['_n'])
        scored = []
        for x in rest5:
            if x['id'] in used5: continue
            sm.set_seq1(x['_n'])
            if sm.real_quick_ratio() < 0.8 or sm.quick_ratio() < 0.8: continue
            scored.append((sm.ratio(), x))
        scored.sort(key=lambda t: -t[0])
        if scored and scored[0][0] >= 0.88 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.04):
            assign(u, scored[0][1], f'close text ({scored[0][0]:.2f})')
rows = []
for u in U4:
    t, how = res.get(u['id'], ('', 'no match'))
    status = 'unmatched' if not t else ('same number' if t == u['id'] else 'renumbered')
    rows.append(dict(abr40=u['id'], abr50=t, status=status, basis=how, level=u['level'], cite40=u['cite'][:160]))
w = csv.DictWriter(open(sys.argv[3], 'w', newline=''), fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
json.dump({'map': {k: v[0] for k, v in res.items()}, 'how': {k: v[1] for k, v in res.items()}}, open(sys.argv[4], 'w'))
print('4.0 units', len(U4), '5.0 units', len(U5))
print('status', collections.Counter(r['status'] for r in rows))
print('basis', collections.Counter(re.sub(r' \(.*', '', r['basis']) for r in rows))
new5 = [u for u in U5 if u['id'] not in used5]
print('5.0 units with no 4.0 counterpart', len(new5), collections.Counter(u['sec'] for u in new5))
for sec in 'ABCDEFGHI':
    r = [x for x in rows if x['abr40'][0] == sec]
    print(sec, len(r), dict(collections.Counter(x['status'] for x in r)), '| new in 5.0:', sum(1 for u in new5 if u['sec'] == sec))
