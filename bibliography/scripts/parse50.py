"""Parse Anything But Routine 5.0 (pdftotext -layout output) into entries."""
import re, json, sys, collections
src, out = sys.argv[1], sys.argv[2]
lines = open(src, encoding='utf-8').read().replace('\f', '\n').split('\n')
SEC = re.compile(r'^\s*([A-I])\. ([A-Z][A-Z ,]+)$')
ENTRY = re.compile(r'^\s{0,6}([A-I])(\d+)\.\s*(.*)$')
SUB = re.compile(r'^\s*([A-Z]{1,2})\.\s+(.*)$')
NUM = re.compile(r'^\s*(\d{1,2})\.\s+(.*)$')
YEAR = re.compile(r'^\s*((?:19|20)\d\d)\s*$')
PAGE = re.compile(r'^\s*(\d{1,3}|[ivxl]+)\s*$')
BUL = '•▪●'
def nxt(letter):
    if letter is None: return 'A'
    if letter == 'Z': return 'AA'
    if len(letter) == 2: return chr(ord(letter[0]) + 1) * 2
    return chr(ord(letter) + 1)
sec = None; entries = []; cur = None; sub = None; item = None; target = None
ctx = {'year': None, 'heading': None, 'lang': None}
started = False; problems = []
def new_block(kind, text, indent):
    return {'kind': kind, 'text': text.strip(), 'indent': indent}
for ln, raw in enumerate(lines, 1):
    line = raw.rstrip()
    if not line.strip(): continue
    m = SEC.match(line)
    if m and (m.group(1) == 'A' and 'BOOKS, BROADSIDES' in line or started and sec and m.group(1) == chr(ord(sec) + 1)):
        sec = m.group(1); started = True; cur = sub = item = target = None
        ctx = {'year': None, 'heading': None, 'lang': None}; continue
    if not started: continue
    if PAGE.match(line) and not YEAR.match(line): continue
    if YEAR.match(line): ctx['year'] = YEAR.match(line).group(1); continue
    indent = len(line) - len(line.lstrip())
    m = ENTRY.match(line)
    if m and m.group(1) == sec and cur and cur['sec'] == sec and abs(int(m.group(2)) - cur['n']) > 40: m = None
    if m and m.group(1) == sec and indent <= 6:
        n = int(m.group(2)); prev = [e['n'] for e in entries if e['sec'] == sec]
        exp = (prev[-1] + 1) if prev else 1
        note = ''
        if n > exp: note = f'gap: {sec}{exp}' + (f'-{sec}{n-1}' if n - 1 > exp else '') + ' not in source'
        elif n < exp: note = f'number {sec}{n} used again in source'
        if note: problems.append((ln, note))
        dup = sum(1 for e in entries if e['sec'] == sec and e['n'] == n)
        cur = {'sec': sec, 'n': n, 'id': f'{sec}{n}' + (f'-{dup+1}' if dup else ''), 'line': ln, 'cite': (m.group(3) or '').strip(), 'notes': [], 'subs': [], 'pieces': [], 'ctx': dict(ctx), 'anomaly': note}
        entries.append(cur); sub = item = None; target = ('cite', cur); continue
    if cur is None:
        t = line.strip()
        if indent < 6 and len(t) < 90:
            if re.fullmatch(r'[A-Z][A-Z ()/\-]+', t): ctx['lang'] = t
            elif sec == 'D': ctx['heading'] = t
        continue
    m = SUB.match(line)
    _last = cur['subs'][-1]['letter'] if cur['subs'] else None
    if m and (m.group(1) == nxt(_last) or (len(m.group(1)) == 2 and _last and len(_last) == 2 and m.group(1) == nxt(nxt(_last)))) and not line.lstrip()[0] in BUL:
        sub = {'letter': m.group(1), 'cite': m.group(2).strip(), 'notes': [], 'items': [], 'pieces': [], 'line': ln, 'indent': indent}
        cur['subs'].append(sub); item = None; target = ('cite', sub); continue
    m = NUM.match(line)
    host = sub or cur
    if m and int(m.group(1)) == len(host.setdefault('items', [])) + 1 and (sub or cur) is not None:
        item = {'n': int(m.group(1)), 'cite': m.group(2).strip(), 'notes': [], 'line': ln}
        host['items'].append(item); target = ('cite', item); continue
    t = line.strip()
    owner = item or sub or cur
    if t[0] in BUL:
        kind = 'pieces' if t[0] in '•●' else 'notes'
        body = t[1:].strip()
        owner.setdefault(kind, []).append(body); target = (kind, owner); continue
    # heading lines between entries (section D titles, languages; E/I subheads)
    if sec in 'DEI' and not ENTRY.match(line) and len(t) < 90 and ((re.fullmatch(r'[A-Z][A-Z ()/\-]+', t) and len(t) > 3 and indent < 6 and (sec == 'D' or t in ('SOUND RECORDINGS', 'AUDIO BOOKS', 'BIBLIOGRAPHY', 'CRITICISM'))) or (indent < 2 and t.endswith('.') and sec == 'D' and not SUB.match(line))):
        if t.isupper(): ctx['lang'] = t
        else: ctx['heading'] = t
        cur = sub = item = target = None; continue
    if target is None: continue
    kind, o = target
    if kind == 'cite': o['cite'] = (o['cite'] + ' ' + t).strip()
    else: o[kind][-1] = (o[kind][-1] + ' ' + t).strip()
json.dump(entries, open(out, 'w'), indent=1, ensure_ascii=False)
c = collections.Counter(e['sec'] for e in entries)
print('entries', len(entries), dict(sorted(c.items())))
subs = sum(len(e['subs']) for e in entries); items = sum(len(s.get('items', [])) for e in entries for s in e['subs']) + sum(len(e.get('items', [])) for e in entries)
print('lettered sub-entries', subs, '| numbered sub-items', items, '| entries without sub-entries', sum(1 for e in entries if not e['subs']))
print('items = max(1, subs) summed:', sum(max(1, len(e['subs'])) for e in entries), '| plus numbered:', sum(max(1, len(e['subs'])) for e in entries) + items)
print('problems', len(problems)); [print('  ', p) for p in problems[:25]]
