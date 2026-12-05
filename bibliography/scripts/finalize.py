"""Finish the 4.0 -> 5.0 instance crosswalk: rule matches (pass2), collected-works volumes by order, and decisions made by reading both citations."""
import json, re, csv, collections
U4 = json.load(open('../work/units40.json')); U5 = json.load(open('../work/units50.json'))
by4 = {u['id']: u for u in U4}; by5 = {u['id']: u for u in U5}
c1 = json.load(open('../work/crosswalk.json')); c2 = json.load(open('../work/crosswalk2.json'))
M = dict(c2['map']); HOW = dict(c2['how']); MERGED = {k: (v[1], v[2]) for k, v in c2['status'].items()}
used = set(M.values())
def num(i): return int(re.match(r'[A-I](\d+)', i).group(1))
# German collected works: same volume, same order of works in both versions
ROMAN = {'1': 'I', '2': 'II', '3': 'III', '4': 'IV', '5': 'V', '2/3': 'II/III'}
vol4 = collections.defaultdict(list); vol5 = collections.defaultdict(list)
for u in U4:
    m = re.search(r'In William S\. Burroughs\. Vol\. ([\d/]+)\.', u['cite'])
    if m and u['id'] not in M and u['id'] not in MERGED: vol4[ROMAN[m.group(1)]].append(u)
for u in U5:
    m = re.search(r'\[Werke\] ([IV/]+),', u['cite'])
    if m and u['id'] not in used: vol5[m.group(1)].append(u)
for v in vol4:
    a = sorted(vol4[v], key=lambda u: num(u['id'])); b = sorted(vol5[v], key=lambda u: num(u['id']))
    assert len(a) == len(b), (v, [u['id'] for u in a], [u['id'] for u in b])
    for x, y in zip(a, b): M[x['id']] = y['id']; used.add(y['id']); HOW[x['id']] = f'same collected-works volume ({v}), same position in the order of works'
READ = {'C284': 'C286', 'C387': 'C395', 'C434': 'C443', 'C525': 'C548', 'C546': 'C570', 'D22': 'D45', 'D24': 'D48', 'D57': 'D114', 'D61': 'D121', 'D66a': 'D135a', 'D70': 'D139', 'D141': 'D265', 'D147': 'D274a', 'E3': 'E4', 'E18': 'E23a', 'E21': 'E26a', 'E27': 'E40a', 'E51a': 'E56a', 'E51c': 'E56b', 'E60': 'E66', 'E75': 'E89', 'E77a': 'E92a', 'E77b': 'E92b', 'F26c': 'E17', 'G9': 'G15', 'G13': 'G21', 'G39': 'G60', 'H15': 'H20b'}
for k, v in READ.items():
    if k in M or k in MERGED: continue
    assert k in by4 and v in by5 and v not in used, (k, v, v in used)
    M[k] = v; used.add(v); HOW[k] = 'decided by reading both citations'
# anthologies that 4.0 listed in full under every work they contain; 5.0 gives one full entry and cross-references. Aligned by the order of works.
ORDER = {'D1': 'D2', 'D19': 'D42', 'D107': 'D208', 'D3': 'D4a', 'D8': 'D25', 'D26': 'D50', 'D120': 'D222', 'D140': 'D261', 'D39': 'D82', 'D142': 'D266', 'D60': 'D118', 'D132': 'D251', 'D23': 'D47', 'D25': 'D49', 'D126': 'D239'}
for k in ORDER: M.pop(k, None); MERGED.pop(k, None)
used = set(M.values())
for k, v in ORDER.items():
    assert v in by5 and v not in used, (k, v)
    M[k] = v; used.add(v); HOW[k] = 'same anthology under the same work; aligned by the order of works'
READ_SET = set(READ) | set(ORDER)
# Queer: 5.0 divides the Picador issues differently
M.pop('A59d', None); used = set(M.values())
M['A59b'] = 'A57b'; HOW['A59b'] = 'decided by reading both citations; 5.0 splits this hardbound-and-softbound instance into A57b (hardbound) and A57c (softbound)'
used = set(M.values()); READ_SET.add('A59b')
MERGED.pop('C403', None)
# A59d and D146 stood as unresolved until 4 December 2026: each is a later printing that 5.0 gives in a note under the edition it reprints.
MERGE_READ = {'C255': ('C255', 'issue no longer listed; its Maynard & Miles number now sits on this issue'),
              'A59d': ('A57c', 'no longer an entry of its own; 5.0 lists the 1987 printing in a note under this edition ("Reprinted 1987.")'),
              'D146': ('D271a', 'no longer an entry of its own; 5.0 dates the Sugar edition 1963 and lists the 1967 printing in a note under it ("Reprinted 1967.")')}
for k, v in MERGE_READ.items():
    if k not in M: MERGED[k] = v
GONE = {'A38': 'title does not occur in the 5.0 text', 'C457': 'not listed; cited only in a note under A66', 'C474': 'not listed; cited only in a note under A66', 'C565': 'title does not occur in the 5.0 text', 'C590': 'title does not occur in the 5.0 text', 'E51b': 'this label variant is not listed in 5.0', 'C403': '5.0 lists Crawdaddy for November 1976 and January 1977, not December 1976'}
OPEN = {}
rows = []
for u in U4:
    i = u['id']
    if i in M:
        t = M[i]; x = by5[t]
        st = 'same number' if t == i else ('moved to section ' + x['sec'] if x['sec'] != u['sec'] else 'renumbered')
        basis = HOW[i]; tier = 'read' if (i in READ_SET or 'reading' in basis) else ('first pass' if i in c1['map'] and c1['map'][i] == t else 'second pass')
    elif i in MERGED: t, basis = MERGED[i]; st = 'merged into'; tier = 'read' if i in MERGE_READ else 'second pass'
    elif i in GONE: t = ''; st = 'not in 5.0'; basis = GONE[i]; tier = 'read'
    elif i in OPEN: t = ''; st = 'unresolved'; basis = OPEN[i]; tier = 'read'
    else: t = ''; st = 'UNHANDLED'; basis = ''; tier = ''
    rows.append(dict(abr40=i, abr50=t, status=st, basis=basis, decided=tier, level=u['level'], cite40=u['cite'][:160], cite50=by5[t]['cite'][:160] if t else ''))
w = csv.DictWriter(open('../work/crosswalk_final.csv', 'w', newline=''), fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
json.dump({'map': M, 'merged': {k: v[0] for k, v in MERGED.items()}, 'status': {r['abr40']: r['status'] for r in rows}}, open('../work/crosswalk_final.json', 'w'))
print(len(rows), collections.Counter(r['status'].split(' section')[0] for r in rows)); print(collections.Counter(r['decided'] for r in rows))
print('unhandled:', [r['abr40'] for r in rows if r['status'] == 'UNHANDLED'])
tg = collections.Counter(M.values()); print('5.0 instances claimed twice by one-to-one matches:', [k for k, v in tg.items() if v > 1])
print('5.0 instances with no 4.0 predecessor:', len([u for u in U5 if u['id'] not in set(M.values()) and u['id'] not in {v[0] for v in MERGED.values()}]))
