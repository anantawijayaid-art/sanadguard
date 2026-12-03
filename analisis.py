import json, re, csv, sys
from collections import Counter, defaultdict
from rapidfuzz import fuzz
OUT = sys.argv[1]
items = json.load(open(f'{OUT}/items.json'))
corpus = json.load(open(f'{OUT}/corpus_norm.json'))

LEVELS = {
    'L0 huruf utuh': '',
    'L1 tanpa alif': 'ا',
    'L2 tanpa alif, waw, ya, hamzah': 'اويء',
    'L3 = L2 + huruf ganda dan spasi dilebur': 'اويء+',
}
BASM = 'بسم الله الرحمن الرحيم '
for x in items:
    if x['src'] == 'Q' and x['q'].startswith(BASM) and x['claim'] != 'Q1:1':
        x['q'] = x['q'][len(BASM):]
def skel(s, drop):
    if drop.endswith('+'):
        s = re.sub('[' + drop[:-1] + ']', '', s)
        s = re.sub(r'(.)\1', r'\1', s.replace(' ', ''))
        return s
    if drop:
        s = re.sub('[' + drop + ']', '', s)
    return ' ' + ' '.join(t for t in s.split() if t) + ' '

def sanad(it, drop, low=70):
    q = skel(it['q'], drop)
    if q in skel(corpus[it['claim']], drop):
        return 'HIJAU', it['claim']
    for k, _ in it['top']:
        if q in skel(corpus[k], drop):
            return 'KUNING_R', k
    if it['s_best'] >= low:
        return 'KUNING_L', None
    return 'MERAH', None

def fuzzy(it, tau, low=70):
    if it['s_claim'] >= tau: return 'HIJAU', it['claim']
    if it['s_best'] >= tau: return 'KUNING_R', it['best']
    if it['s_best'] >= low: return 'KUNING_L', None
    return 'MERAH', None

def score(fn):
    res = {}
    for src in ['Q', 'H', 'ALL']:
        S = [x for x in items if src == 'ALL' or x['src'] == src]
        G = [x for x in S if x['cond'] == 'G']; E = [x for x in S if x['cond'] != 'G']
        R = [x for x in S if x['cond'] == 'R']
        out = {x['cond'] + str(id(x)): fn(x) for x in S}
        fa = sum(fn(x)[0] != 'HIJAU' for x in G) / len(G)
        lol = sum(fn(x)[0] == 'HIJAU' for x in E) / len(E)
        kor = sum(fn(x) == ('KUNING_R', x['true']) for x in R) / len(R)
        res[src] = dict(alarm=round(100*fa, 1), lolos=round(100*lol, 1), koreksi=round(100*kor, 1))
    return res

rows = []
for name, drop in LEVELS.items():
    r = score(lambda x, d=drop: sanad(x, d)); rows.append(('SANADGUARD ' + name, r))
for tau in [86, 90, 94, 96, 98, 100]:
    r = score(lambda x, t=tau: fuzzy(x, t)); rows.append((f'Kemiripan saja tau={tau}', r))
with open(f'{OUT}/ringkasan.csv', 'w') as f:
    w = csv.writer(f); w.writerow(['metode', 'sumber', 'alarm_palsu_%', 'lolos_keliru_%', 'koreksi_rujukan_%'])
    for n, r in rows:
        for s, v in r.items(): w.writerow([n, s, v['alarm'], v['lolos'], v['koreksi']])
for n, r in rows: print(n, r)

# matriks kondisi untuk metode terpilih
best = 'اويء+'
mat = defaultdict(Counter)
for x in items:
    mat[(x['src'], x['cond'])][sanad(x, best)[0]] += 1
print()
for k in sorted(mat): print(k, dict(mat[k]))
json.dump({f'{a}|{b}': dict(v) for (a, b), v in mat.items()}, open(f'{OUT}/matriks.json', 'w'))
# contoh lolos
print('\nLOLOS:')
for x in items:
    if x['cond'] != 'G' and sanad(x, best)[0] == 'HIJAU':
        print(x['src'], x['cond'], x['claim'], x['q'][:80])
print('\nALARM G:')
for x in items:
    if x['cond'] == 'G' and sanad(x, best)[0] != 'HIJAU':
        print(x['src'], x['claim'], sanad(x, best), '|', x['q'][:70], '|', corpus[x['claim']][:70])
