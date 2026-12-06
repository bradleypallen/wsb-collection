"""Build a Turtle rendering of Anything But Routine 5.0 from the parsed entries.
Usage: build_ttl.py abr50.json units50.json crosswalk.json out.ttl"""
import json, re, sys, collections, datetime, unicodedata
from rdflib import Graph, Namespace, URIRef, BNode, Literal, RDF, RDFS, XSD
E = json.load(open(sys.argv[1])); U = json.load(open(sys.argv[2])); CW = json.load(open(sys.argv[3]))
BF = Namespace('http://id.loc.gov/ontologies/bibframe/'); ARM = Namespace('https://w3id.org/arm/ontology/1.0/'); ARMNOTE = Namespace('https://w3id.org/arm/vocabularies/1.0/note_types/')
DCT = Namespace('http://purl.org/dc/terms/'); VOID = Namespace('http://rdfs.org/ns/void#'); SKOS = Namespace('http://www.w3.org/2004/02/skos/core#')
PROV = Namespace('http://www.w3.org/ns/prov#')
WSB = Namespace('https://wsburroughs.link/'); WSBC = Namespace('https://wsburroughs.link/data/Classification/')
WSBI = Namespace('https://wsburroughs.link/data/Instance/'); WSBW = Namespace('https://wsburroughs.link/data/Work/')
g = Graph()
for p, n in (('bf', BF), ('arm', ARM), ('armnote', ARMNOTE), ('dcterms', DCT), ('void', VOID), ('skos', SKOS), ('prov', PROV), ('wsb', WSB), ('wsbc', WSBC), ('wsbi', WSBI), ('wsbw', WSBW)): g.bind(p, n)
SECTIONS = {'A': 'BOOKS, BROADSIDES, AND PAMPHLETS', 'B': 'ART BOOKS, EXHIBITION CATALOGUES, AND RELATED ITEMS', 'C': 'CONTRIBUTIONS TO PERIODICALS', 'D': 'FOREIGN TRANSLATIONS', 'E': 'SOUND RECORDINGS AND AUDIO BOOKS', 'F': 'VIDEO RECORDINGS', 'G': 'MISCELLANEOUS', 'H': 'BIOGRAPHY, INTERVIEWS, AND LETTERS', 'I': 'BIBLIOGRAPHY AND CRITICISM'}
WORKTYPE = {'E': BF.Audio, 'F': BF.MovingImage}
SRC = URIRef('https://escholarship.org/uc/item/61h5s0mr')
ds = WSB['abr50']
g.add((ds, RDF.type, VOID.Dataset)); g.add((ds, DCT.title, Literal('Anything But Routine 5.0 as linked data')))
g.add((ds, DCT.description, Literal('A machine-made rendering of Brian E. C. Schottlaender, Anything But Routine: A Selectively Annotated Bibliography of William S. Burroughs, version 5.0 (2023). Every numbered entry is a bf:Work; every lettered edition, or the entry itself when it has none, is a bf:Instance. Fields were split from the citations by rule and have not been reviewed; the citation is kept verbatim on every edition the bibliography lists.')))
# Version 5.0 is not an entry of itself (I12 lists 1.0 to 4.0), so its record is made here, from the sheet that opens the
# PDF and the notice that closes it; review_apply.RECORD_50 writes the same block. The rendering names the record.
V50 = WSBI['anything-but-routine-5.0']; V50_TITLE = Literal('Anything but Routine: A Selectively Annotated Bibliography of William S. Burroughs 5.0')
g.add((V50, RDF.type, BF.Instance)); g.add((V50, RDFS.label, V50_TITLE)); g.add((V50, BF.electronicLocator, SRC))
g.add((V50, BF.instanceOf, WSBW['abr50-i12'])); g.add((WSBW['abr50-i12'], BF.hasInstance, V50))
v50t = BNode(); g.add((V50, BF.title, v50t)); g.add((v50t, RDF.type, BF.Title)); g.add((v50t, RDFS.label, V50_TITLE))
v50p = BNode(); g.add((V50, BF.provisionActivity, v50p)); g.add((v50p, RDF.type, BF.ProvisionActivity)); g.add((v50p, RDF.type, BF.Publication)); g.add((v50p, BF.date, Literal('2023-08-15')))
g.add((V50, DCT.rights, Literal('© 2023 Brian E. C. Schottlaender CC BY-NC-SA 4.0 International License')))
g.add((ds, DCT.source, V50)); g.add((ds, PROV.wasDerivedFrom, V50)); g.add((ds, DCT.license, URIRef('https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode')))
g.add((ds, DCT.created, Literal(datetime.date(2026, 11, 28).isoformat(), datatype=XSD.date)))
# The bibliography is Schottlaender's: he is named as its creator and as the holder of the rights in it, at the
# owner's decision of 2 December 2026. A node each, as the file writes every agent: a blank node with a label.
for p in (DCT.creator, DCT.rightsHolder):
    who = BNode(); g.add((ds, p, who)); g.add((who, RDF.type, BF.Agent)); g.add((who, RDF.type, BF.Person))
    g.add((who, RDFS.label, Literal('Brian E. C. Schottlaender')))
# The copyright notice that closes the PDF, as printed, after the name of the work it is the notice of.
g.add((ds, DCT.rights, Literal('Anything But Routine 5.0: © 2023 Brian E. C. Schottlaender CC BY-NC-SA 4.0 International License')))
root = WSBC['abr50']; g.add((root, RDF.type, BF.Classification)); g.add((root, RDFS.label, Literal('Anything But Routine 5.0')))
for k, v in SECTIONS.items():
    c = WSBC['abr50-' + k.lower()]; g.add((c, RDF.type, BF.Classification)); g.add((c, RDFS.label, Literal(v))); g.add((c, RDFS.subClassOf, root))
def slug(i): return 'abr50-' + i.lower()
def slug40(i): return 'abr40-' + i.lower()
def ident(node, source, value):
    b = BNode(); g.add((node, BF.identifiedBy, b)); g.add((b, RDF.type, BF.Identifier)); g.add((b, BF.source, Literal(source))); g.add((b, RDF.value, Literal(value)))
def note(node, text, ntype=None):
    b = BNode(); g.add((node, BF.note, b)); g.add((b, RDF.type, BF.Note)); g.add((b, RDF.value, Literal(text)))
    if ntype: g.add((b, BF.noteType, Literal(ntype)))
def contribution(node, name, role, person=True):
    c = BNode(); a = BNode(); r = BNode()
    g.add((node, BF.contribution, c)); g.add((c, RDF.type, BF.Contribution)); g.add((c, BF.agent, a)); g.add((c, BF.role, r))
    g.add((a, RDF.type, BF.Agent)); g.add((a, RDFS.label, Literal(name))); g.add((r, RDF.type, BF.Role)); g.add((r, RDFS.label, Literal(role)))
    if person: g.add((a, RDF.type, BF.Person))
def clean(t): return re.sub(r'\s+', ' ', t).strip()
def tkey(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return ' '.join(t for t in re.findall(r'[a-z0-9]+', s) if t not in ('the', 'a', 'an'))
byid = {e['id']: e for e in E}
units = collections.defaultdict(list)
for u in U: units[u['entry']].append(u)
rev = collections.defaultdict(list)                              # 5.0 unit id -> 4.0 unit ids
for k, v in list(CW['map'].items()) + list(CW.get('merged', {}).items()): rev[v].append(k)
# section A titles, to link translations in D to the work translated
a_titles = collections.defaultdict(set)
for e in E:
    if e['sec'] == 'A':
        for u in units[e['id']]:
            if u['level'] != 'sub-item' and u['title']: a_titles[tkey(u['title'])].add(e['id'])
        a_titles[tkey(units[e['id']][0]['title'])].add(e['id'])
def author_of(u):
    a = u.get('author', '')
    return a if re.fullmatch(r"[A-ZÀ-ž][\wÀ-ž'’\-]+, [A-ZÀ-ž][\wÀ-ž.'’\- ]{1,40}", a or '') else ''
stats = collections.Counter(); last_author = {}
for e in E:
    sec = e['sec']; us = units[e['id']]; lead = us[0]
    w = WSBW[slug(e['id'])]; cls = WSBC['abr50-' + sec.lower()]
    wlabel = clean(lead['title']) or clean(e['cite'])[:120]
    if sec == 'C' or lead['periodical']: wlabel = clean(re.sub(r'\{M&M[^}]*\}', '', e['cite'])).rstrip('.')
    g.add((w, RDF.type, BF.Work)); g.add((w, RDF.type, WORKTYPE.get(sec, BF.Text))); g.add((w, RDFS.label, Literal(wlabel))); g.add((w, BF.classification, cls))
    ident(w, 'Schottlaender v5.0', f"{sec}{e['n']}"); stats['works'] += 1
    if e.get('anomaly'): note(w, f"Source numbering: {e['anomaly']}.", 'numbering')
    if '-' in e['id']: note(w, f"The number {sec}{e['n']} is used for more than one entry in the source; this is occurrence {e['id'].split('-')[1]}.", 'numbering')
    oy = e['ctx']['year'] or lead['year']
    if oy: g.add((w, BF.originDate, Literal(oy)))
    # authorship
    if sec in 'ABCD': contribution(w, 'William S. Burroughs', 'author')
    else:
        a = lead.get('author', '')
        if a.startswith('———') and last_author.get(sec): a = last_author[sec]
        elif author_of(lead): a = author_of(lead); last_author[sec] = a
        else: a = ''
        if a: contribution(w, a.rstrip('.'), 'author'); stats['authors parsed'] += 1
    if sec == 'D':
        if e['ctx']['lang']:
            l = BNode(); g.add((w, BF.language, l)); g.add((l, RDF.type, BF.Language)); g.add((l, RDFS.label, Literal(e['ctx']['lang'].title())))
        h = (e['ctx']['heading'] or '').rstrip('.')
        if h:
            cands = a_titles.get(tkey(h), set())
            if len(cands) == 1: g.add((w, BF.translationOf, WSBW[slug(next(iter(cands)))])); stats['translations linked to a section A work'] += 1
            else: note(w, f'Translation of: {h}', 'translation of'); stats['translations with title only'] += 1
    if e['ctx']['lang'] and sec in 'EI':
        gf = BNode(); g.add((w, BF.genreForm, gf)); g.add((gf, RDF.type, BF.GenreForm)); g.add((gf, RDFS.label, Literal(e['ctx']['lang'].capitalize())))
    for n in e['notes'] if e['subs'] else []: note(w, clean(n))
    w40 = set()
    for u in us:
        i = WSBI[slug(u['id'])]; stats['instances'] += 1
        kind = u['src'].split(':')
        if kind[0] == 'entry': src = e
        elif kind[0] == 'sub': src = next(x for x in e['subs'] if x['letter'] == kind[1])
        else:
            host = next(x for x in e['subs'] if x['letter'] == kind[1]) if kind[1] else e
            src = next(it for it in host.get('items', []) if it['n'] == int(kind[2]))
        label = clean(u['title']) or wlabel
        if sec == 'C' or u['periodical']: label = wlabel
        g.add((i, RDF.type, BF.Instance)); g.add((i, RDFS.label, Literal(label))); g.add((i, BF.classification, cls))
        t = BNode(); g.add((i, BF.title, t)); g.add((t, RDF.type, BF.Title)); g.add((t, RDFS.label, Literal(label)))
        g.add((i, DCT.bibliographicCitation, Literal(clean(u['cite']))))
        posted = re.search(r'Posted at: (https?://[^\s"<>]+)$', clean(u['cite']).strip())      # as review_apply.posted_at
        if posted: g.add((i, BF.electronicLocator, URIRef(posted.group(1)))); stats['addresses the citation says the edition is posted at'] += 1
        printed = f"{sec}{e['n']}" + (kind[1].lower() if len(kind) > 1 else '') + ('.' + kind[2] if kind[0] == 'item' else '')
        ident(i, 'Schottlaender v5.0', printed)
        if u['mm']: ident(i, 'Maynard & Miles', u['mm']); stats['M&M numbers'] += 1
        if u['level'] == 'sub-item':
            if kind[0] == 'item' and kind[1]: parent = WSBI[slug(e['id'] + kind[1].lower())]
            else: parent = WSBI[slug(e['id'])]
            if (parent, RDF.type, BF.Instance) not in g and not any(x['id'] == e['id'] for x in us): parent = None
            if parent is not None: g.add((i, BF.relatedTo, parent)); g.add((parent, BF.relatedTo, i))
            else: g.add((i, BF.relatedTo, w))
            stats['sub-items'] += 1
        else:
            g.add((i, BF.instanceOf, w)); g.add((w, BF.hasInstance, i))
        if u['place'] and u['publisher'] and u['date']:
            p = BNode(); g.add((i, BF.provisionActivity, p)); g.add((p, RDF.type, BF.ProvisionActivity)); g.add((p, RDF.type, BF.Publication))
            g.add((p, BF.date, Literal(u['date'])))
            if u['publisher'] != '[n.p.]':
                a = BNode(); g.add((p, BF.agent, a)); g.add((a, RDF.type, BF.Agent)); g.add((a, RDFS.label, Literal(u['publisher'].strip('[]'))))
            for pl in [x.strip() for x in u['place'].split(';')]:
                if pl and pl != '[n.p.]':
                    b = BNode(); g.add((p, BF.place, b)); g.add((b, RDF.type, BF.Place)); g.add((b, RDFS.label, Literal(pl.strip('[]'))))
            stats['imprints split'] += 1
        elif u['periodical'] and u['year']:
            p = BNode(); g.add((i, BF.provisionActivity, p)); g.add((p, RDF.type, BF.ProvisionActivity)); g.add((p, RDF.type, BF.Publication)); g.add((p, BF.date, Literal(u['year'])))
            stats['periodical issues split'] += 1
            if (w, BF.partOf, None) not in g:
                st = BNode(); g.add((w, BF.partOf, st)); g.add((st, RDF.type, BF.Work)); g.add((st, RDF.type, BF.Serial)); g.add((st, RDFS.label, Literal(clean(u['periodical']))))
        else: stats['citation only'] += 1
        if u['year']: g.add((i, BF.originDate, Literal(u['year'])))
        m = re.search(r'©\s?((?:1[89]|20)\d\d)', u['cite'])
        if m: g.add((i, BF.copyrightDate, Literal(m.group(1))))
        b = clean(re.sub(r'^©\s?\d{4}[;.,]?\s*', '', u['binding'] or ''))
        b = re.sub(r'^\[i\.e\., \d{4}\]\.?\s*', '', b)
        if b and len(b) < 160 and u['place']:
            part = BNode(); bn = BNode(); g.add((i, BF.hasPart, part)); g.add((part, RDF.type, ARM.Binding)); g.add((part, BF.note, bn))
            g.add((bn, RDF.type, BF.Note)); g.add((bn, ARM.hasType, ARMNOTE.descriptiveNote)); g.add((bn, RDF.value, Literal(b.rstrip('.') + '.')))
        for n in src.get('notes', []): note(i, clean(n)); stats['notes'] += 1
        for n in src.get('pieces', []): note(i, clean(n), 'contribution'); stats['contributions'] += 1
        if u['level'] != 'sub-item' and kind[0] != 'item':
            made = {x['src'] for x in us}
            for it in src.get('items', []):
                if f"item:{kind[1] if len(kind) > 1 else ''}:{it['n']}" not in made: note(i, clean(f"{it['n']}. {it['cite']}"), 'numbered part')
        for old in rev.get(u['id'], []):
            g.add((i, DCT.replaces, WSBI[slug40(old)])); ident(i, 'Schottlaender v4.0', old); stats['links to a 4.0 instance'] += 1
            if u['level'] != 'sub-item': w40.add(re.match(r'[A-I]\d+(?:-\d+)?', old).group(0))
    if len(w40) == 1: g.add((w, DCT.replaces, WSBW[slug40(next(iter(w40)))])); ident(w, 'Schottlaender v4.0', next(iter(w40)))
g.add((ds, VOID.triples, Literal(len(g) + 1, datatype=XSD.integer)))
g.serialize(sys.argv[4], format='turtle')
print('triples', len(g)); [print(f'  {k}: {v}') for k, v in stats.items()]
