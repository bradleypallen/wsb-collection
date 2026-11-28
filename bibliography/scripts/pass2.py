"""Second pass over 4.0 instances the first crosswalk left unmatched.
Rules: (a) sibling context, (b) field agreement across sections, (c) merges. Remaining cases are listed for adjudication."""
import json, re, unicodedata, difflib, collections, sys
U4 = json.load(open('../work/units40.json')); U5 = json.load(open('../work/units50.json'))
cw = json.load(open('../work/crosswalk.json')); M = dict(cw['map']); HOW = dict(cw['how'])
STOP = {'the','a','an','of','and','books','book','press','editions','edition','inc','ltd','co','publishers','editeur','verlag'}
def norm(s):
    s = re.sub(r'\{M&M[^}]*\}', ' ', s); s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.findall(r'[a-z0-9]+', s))
def toks(s): return frozenset(t for t in norm(s).split() if t not in STOP and len(t) > 1)
def pub_ok(a, b):
    A = [toks(p) for p in re.split(r'[/;]', a) if toks(p)]; B = [toks(p) for p in re.split(r'[/;]', b) if toks(p)]
    return any(x == y or x <= y or y <= x for x in A for y in B)
def bind(u):
    t = (u['binding'] + ' ' + u['cite']).lower()
    if 'ebook' in t: return 'e'
    h = bool(re.search(r'hardbound', t)); s = bool(re.search(r'softbound|staplebound|paperback', t))
    return 'h' if h and not s else 's' if s and not h else ''
for u in U4 + U5: u['_n'] = norm(u['cite'] if u['level'] == 'entry' else (u.get('full') or u['title'] + ' | ' + u['cite']))
by5 = {u['id']: u for u in U5}; by4 = {u['id']: u for u in U4}
used5 = set(M.values())
ent5 = collections.defaultdict(list)
for u in U5: ent5[u['entry']].append(u)
sib = collections.defaultdict(list)
for u in U4: sib[u['entry']].append(u)
STATUS = {}
def ratio(a, b): return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
todo = [u for u in U4 if u['id'] not in M]
left = []
for u in todo:
    # (a) sibling context: the 5.0 entry that this entry's other instances moved to
    targets = collections.Counter(by5[M[s['id']]]['entry'] for s in sib[u['entry']] if s['id'] in M)
    done = False
    if len(targets) == 1 and u['publisher']:
        e5 = next(iter(targets)); c = [x for x in ent5[e5] if x['id'] not in used5 and x['level'] == u['level'] and x['publisher'] and pub_ok(u['publisher'], x['publisher'])]
        exact = [x for x in c if x['year'] and x['year'] == u['year']]
        if len(exact) > 1 and bind(u): exact = [x for x in exact if bind(x) == bind(u)] or exact
        near = [x for x in c if x['year'] and u['year'] and abs(int(x['year']) - int(u['year'])) == 1]
        pick = exact[0] if len(exact) == 1 else (near[0] if not exact and len(near) == 1 else None)
        if pick:
            M[u['id']] = pick['id']; used5.add(pick['id']); HOW[u['id']] = 'same 5.0 work as its sibling editions; publisher and ' + ('year agree' if pick in exact else f"year differs by one ({u['year']} / {pick['year']})"); done = True
    if done: continue
    # (b) fields agree, any section
    if u['publisher'] and u['year']:
        c = [x for x in U5 if x['id'] not in used5 and x['publisher'] and x['year'] == u['year'] and pub_ok(u['publisher'], x['publisher']) and x['level'] == u['level']]
        tt = toks(u['title'])
        c2 = [x for x in c if tt and toks(x['title']) and len(tt & toks(x['title'])) / min(len(tt), len(toks(x['title']))) >= 0.6]
        if len(c2) == 1:
            x = c2[0]; M[u['id']] = x['id']; used5.add(x['id'])
            HOW[u['id']] = 'publisher, year and title words agree' + (f"; moved from section {u['sec']} to {x['sec']}" if x['sec'] != u['sec'] else ''); continue
        c3 = [x for x in c if ratio(u['_n'], x['_n']) >= 0.7]
        if len(c3) == 1:
            x = c3[0]; M[u['id']] = x['id']; used5.add(x['id'])
            HOW[u['id']] = 'publisher and year agree, text close' + (f"; moved from section {u['sec']} to {x['sec']}" if x['sec'] != u['sec'] else ''); continue
    left.append(u)
# (b2) further rules on what is left
ROMAN = {'1': 'I', '2': 'II', '3': 'III', '4': 'IV', '5': 'V', '2/3': 'II/III'}
def take(u, x, how):
    M[u['id']] = x['id']; used5.add(x['id']); HOW[u['id']] = how
still = []
for u in left:
    # same Maynard & Miles number
    if u['mm']:
        c = [x for x in U5 if x['mm'] == u['mm'] and x['id'] not in used5 and x['sec'] == u['sec']]
        if len(c) == 1: take(u, c[0], 'same Maynard & Miles number'); continue
    # German collected works volumes, now cited under each translated work
    m = re.search(r'In William S\. Burroughs\. Vol\. ([\d/]+)\..*?((?:19|20)\d\d)', u['cite'])
    if m and m.group(1) in ROMAN:
        want = f"[Werke] {ROMAN[m.group(1)]}, {m.group(2)}"
        c = [x for x in U5 if want in x['cite'] and x['id'] not in used5 and norm(x['ctx_work']) == norm(u['ctx_work'])]
        if len(c) == 1: take(u, c[0], 'same collected-works volume under the same translated work'); continue
    # same letter under the 5.0 work its siblings moved to
    targets = collections.Counter(by5[M[s['id']]]['entry'] for s in sib[u['entry']] if s['id'] in M)
    if len(targets) == 1 and u['letter']:
        e5 = next(iter(targets)); c = [x for x in ent5[e5] if x['id'] not in used5 and x['level'] == u['level']]
        desc = lambda t: re.match(r'\[[^\]]+\]', t.strip()).group(0).lower() if re.match(r'\[[^\]]+\]', t.strip()) else ''
        c2 = [x for x in c if (desc(u['cite']) and desc(x['cite']) == desc(u['cite'])) or ratio(norm(u['cite']), norm(x['cite'])) >= 0.6]
        if len(c2) == 1: take(u, c2[0], 'only unmatched edition left under the 5.0 work its siblings moved to; text or descriptor agrees'); continue
    # periodical issue: same title start and year, clearly the closest unused candidate
    if u['sec'] == 'C' and u['year']:
        first = norm(u['cite']).split()[:1]
        sc = sorted(((ratio(u['_n'], x['_n']), x) for x in U5 if x['sec'] == 'C' and x['id'] not in used5 and x['year'] == u['year'] and (set(norm(u['periodical'] or u['cite']).split()[:3]) & set(norm(x['periodical'] or x['cite']).split()[:4]))), key=lambda t: -t[0])
        if sc and sc[0][0] >= 0.65 and (len(sc) == 1 or sc[0][0] - sc[1][0] >= 0.05):
            take(u, sc[0][1], f'same periodical and year, closest unmatched issue ({sc[0][0]:.2f})'); continue
    still.append(u)
left = still
# (c) merges: an already-matched 5.0 instance with near-identical text
left2 = []
for u in left:
    sc = sorted(((ratio(u['_n'], x['_n']), x) for x in U5 if abs(len(x['_n']) - len(u['_n'])) < 0.6 * max(len(u['_n']), 20) and x['sec'] == u['sec']), key=lambda t: -t[0])[:3]
    if sc and sc[0][0] >= 0.95 and sc[0][1]['id'] in used5:
        STATUS[u['id']] = ('merged into', sc[0][1]['id'], f'text matches a 5.0 instance that another 4.0 instance also maps to ({sc[0][0]:.2f})'); continue
    left2.append((u, sc))
json.dump({'map': M, 'how': HOW, 'status': STATUS}, open('../work/crosswalk2.json', 'w'))
print('first pass matched', len(cw['map']), '| second pass added', len(M) - len(cw['map']), '| merges', len(STATUS), '| left for adjudication', len(left2))
print(collections.Counter(re.sub(r' \(.*| moved.*|;.*', '', HOW[k]) for k in M if k not in cw['map']))
if len(sys.argv) > 1:
    for u, sc in left2:
        print(f"\n{u['id']} [{u['level']}] {u['title'][:40]} | {u['cite'][:120]}")
        allc = sorted(((ratio(u['_n'], x['_n']), x) for x in U5 if (u['publisher'] and x['publisher'] and pub_ok(u['publisher'], x['publisher'])) or ratio(u['_n'][:60], x['_n'][:60]) > 0.6), key=lambda t: -t[0])[:3]
        for r, x in allc: print(f"    {r:.2f} {x['id']:8}{'*' if x['id'] in used5 else ' '} {x['title'][:34]} | {x['cite'][:105]}")
