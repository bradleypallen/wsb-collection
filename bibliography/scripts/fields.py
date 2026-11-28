"""Split citations into fields and flatten entries into describable units."""
import json, re, sys, csv, collections
E = json.load(open(sys.argv[1]))
DATE = r"(?P<date>\[?(?:c\. ?|ca\. ?|©)?(?:1[89]|20)\d\d[^.;]*?\]?|\[n\.d\.[^\]]*\]|n\.d\.|\[(?:1[89]|20)\d-\??\]|\[(?:1[89]|20)--\??\])"
PUBDATE = re.compile(r": (?P<pub>[^:]+?),? " + DATE + r"(?=[.;,) ]|$)")
NOPUB = re.compile(r"(?P<place>\[N\.p\.|\[n\.p\.|N\.p\.)[\],]*,? " + DATE)
PERIOD = re.compile(r"^(?P<title>.+?),? (?:(?:\[?(?:Vol|No|Nos|Issue|Number|Nr|#)[^()]*)|(?:\d[^()]*))?\((?P<date>[^()]*(?:1[89]|20)\d\d[^()]*)\)")
def place_before(text):
    chunks = re.split(r"(?<=[.)\]”\"?])\s+", text.strip())
    place = chunks.pop() if chunks else ''
    while chunks and (re.search(r"(?:^|\s|\[)(St|Mt|Ft|Saint|San|Santa|New|Los|Las|El|La|Le)\.?$", chunks[-1]) and len(chunks[-1].split()) <= 2):
        place = chunks.pop() + ' ' + place
    return place, ' '.join(chunks)
def fields(cite, inherit=None):
    f = {'cite': cite, 'head': cite}
    m = re.search(r'\{M&M ([^}]+)\}', cite); f['mm'] = m.group(1).strip() if m else ''
    for m in reversed(list(PUBDATE.finditer(cite))):
        place, head = place_before(cite[:m.start()])
        if place and len(place.split()) <= 6 and re.match(r"[\[A-ZÀ-ž]", place) and not re.search(r"\d|:", place) and len(m.group('pub').split()) <= 9 and not re.search(r"\d\d", m.group('pub')):
            f['place'] = place.strip(); f['publisher'] = m.group('pub').strip(); f['date'] = m.group('date').strip(); f['head'] = head
            f['binding'] = re.sub(r'\{M&M[^}]*\}', '', cite[m.end():]).strip(' .,')
            break
    else:
        m = NOPUB.search(cite)
        if m:
            f['place'] = '[n.p.]'; f['publisher'] = '[n.p.]'; f['date'] = m.group('date'); f['head'] = cite[:m.start()].strip()
            f['binding'] = re.sub(r'\{M&M[^}]*\}', '', cite[m.end():]).strip(' .,')
    if f.get('place', '').startswith('[') and ']' not in f['place']: f['place'] = f['place'][1:]
    if f.get('date', '').endswith(']') and '[' not in f['date']: f['date'] = f['date'][:-1]
    if f.get('publisher', '').endswith(']') and '[' not in f['publisher']: f['publisher'] = f['publisher'][:-1]
    y = re.findall(r'(?<!\d)((?:1[89]|20)\d\d)(?!\d)', f.get('date', ''))
    f['year'] = y[0] if y else ''
    return f
def title_of(head, parent_title=''):
    h = re.sub(r'\([^)]*\)\s*$', '', head).strip()
    if h.startswith('———') or not h: return parent_title
    t = re.split(r'(?<!\s[A-Z])(?<!^[A-Z])(?<!\bSt)(?<!\bDr)(?<!\bMr)(?<!\bNo)(?<!\bVol)(?<!\bvs)\.(?=\s|$)', h)[0].strip()
    return t or parent_title
units = []
for e in E:
    ef = fields(e['cite'])
    if e['sec'] == 'C' or (e['sec'] == 'G' and not ef.get('place')):
        m = PERIOD.match(e['cite'])
        if m: ef['periodical'] = m.group('title').strip(); ef['date'] = m.group('date'); y = re.findall(r'((?:1[89]|20)\d\d)', ef['date']); ef['year'] = y[0] if y else ''
    et = title_of(ef['head'])
    if e['sec'] in 'EGHI':  # author. title form
        parts = re.split(r'\. (?=[“"A-Z\[À-ž])', ef['head'], maxsplit=1)
        if len(parts) == 2 and (',' in parts[0] or parts[0].startswith('———')): ef['author'] = parts[0]; et = title_of(parts[1])
    base = dict(id=e['id'], sec=e['sec'], entry=e['id'], letter='', title=et, ctx_year=e['ctx']['year'] or '', ctx_work=e['ctx']['heading'] or '', ctx_group=e['ctx']['lang'] or '', anomaly=e.get('anomaly', ''))
    KEYS = ('place', 'publisher', 'date', 'year', 'binding', 'mm')
    def item_units(host_id, letter, items, parent_title, only_imprint=False):
        for it in items:
            itf = fields(it['cite']); br = it['cite'].lstrip().startswith('[')
            if br or itf.get('place'):
                units.append(dict(base, id=f"{host_id}{'' if letter else '.'}{it['n']}", letter=letter, title=title_of(itf['head'], parent_title) if br else parent_title, **{k: itf.get(k, '') for k in KEYS}, periodical='', author='', cite=it['cite'], full='', n_notes=len(it['notes']), n_pieces=0, n_items=0, level='sub-item' if br else 'edition', src=f"item:{letter}:{it['n']}"))
    own = bool(ef.get('place') and ef.get('publisher')) or bool(ef.get('periodical'))
    if not e['subs'] or (e['sec'] == 'C' and own):
        u = dict(base, **{k: ef.get(k, '') for k in KEYS}, periodical=ef.get('periodical', ''), author=ef.get('author', ''), cite=e['cite'], full='', n_notes=len(e['notes']), n_pieces=len(e['pieces']), n_items=len(e.get('items', [])), level='entry', src='entry')
        units.append(u)
        item_units(e['id'], '', e.get('items', []), et)
        for s in e['subs']:
            sf = fields(s['cite'])
            units.append(dict(base, id=e['id'] + s['letter'].lower(), letter=s['letter'], title=title_of(sf['head'], et), **{k: sf.get(k, '') for k in KEYS}, periodical='', author='', cite=s['cite'], full=e['cite'] + ' | ' + s['cite'], n_notes=len(s['notes']), n_pieces=0, n_items=0, level='sub-item', src=f"sub:{s['letter']}"))
    else:
        prev_title = et
        for s in e['subs']:
            sf = fields(s['cite'])
            t = title_of(sf['head'], prev_title) if sf.get('place') or sf['head'] else prev_title
            if sf['head'] and not sf['head'].startswith('———') and not re.match(r'^(\[?\d|Limited|Rev\.|Revised|New ed|\(|Preface|Foreword|Introduction|Afterword|With |Edited|Translat|In [A-Z\[È]|English|German|French|Bilingual|Hardbound|Softbound|Text in|Reprint|Single sheet|\[Promotional|\[Press|\[Prospectus)', sf['head']): prev_title = t
            else: t = prev_title
            inherited = own and not sf.get('place')
            vals = {k: (ef.get(k, '') if inherited and k in ('place', 'publisher', 'date', 'year') else sf.get(k, '')) for k in KEYS}
            if inherited and not vals['binding']: vals['binding'] = re.sub(r'^———\.?\s*', '', s['cite']).strip(' .')
            u = dict(base, id=e['id'] + s['letter'].lower(), letter=s['letter'], title=t, **vals, periodical='', author=ef.get('author', ''), cite=s['cite'], full=(e['cite'] + ' | ' + s['cite']) if own else '', n_notes=len(s['notes']), n_pieces=len(s.get('pieces', [])), n_items=len(s.get('items', [])), level='edition', src=f"sub:{s['letter']}")
            units.append(u)
            item_units(e['id'] + s['letter'].lower(), s['letter'], s.get('items', []), t)
json.dump(units, open(sys.argv[2], 'w'), indent=1, ensure_ascii=False)
w = csv.DictWriter(open(sys.argv[3], 'w', newline=''), fieldnames=list(units[0].keys())); w.writeheader(); w.writerows(units)
print('units', len(units), collections.Counter(u['level'] for u in units))
for sec in 'ABCDEFGHI':
    us = [u for u in units if u['sec'] == sec and u['level'] != 'sub-item']
    ok = sum(1 for u in us if (u['place'] and u['publisher'] and u['date']) or (u['periodical'] and u['year']))
    print(sec, len(us), 'with imprint or issue parsed:', ok, f'{100*ok/len(us):.0f}%')
