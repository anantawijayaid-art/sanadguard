"""Uji hitung purwarupa Sanad-Tracer SANADGUARD.
Korpus acuan: Mushaf Standar Indonesia (teks Kemenag, 6.236 ayat) + Sahih al-Bukhari (7.277) + Sahih Muslim (7.459).
Kueri: 1.000 kutipan (500 ayat, 500 hadis) dengan lima kondisi, benih acak tetap 2026.
"""
import json, random, re, sys, csv
from rapidfuzz import fuzz, process

D = sys.argv[1]
OUT = sys.argv[2]
random.seed(2026)

DIAC = re.compile(r'[ؐ-ًؚ-ٰٟۖ-ۭ࣓-ࣿـ]')
def norm(s):
    s = DIAC.sub('', s)
    s = re.sub('[أإآٱ]', 'ا', s)
    s = s.replace('ى', 'ي').replace('ة', 'ه').replace('ؤ', 'و').replace('ئ', 'ي').replace('ۤ', '')
    s = re.sub(r'[^ء-ي ]', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()

# ---- korpus acuan
corpus = {}  # id -> normalized text
for i in range(1, 115):
    d = json.load(open(f'{D}/q/{i}.json'))[str(i)]
    for a, t in d['text'].items():
        corpus[f'Q{i}:{a}'] = norm(t)
had_raw = {}
for b, tag in [('bukhari', 'B'), ('muslim', 'M')]:
    d = json.load(open(f'{D}/{b}.json'))
    for h in d['hadiths']:
        key = f'{tag}{h["idInBook"]}'
        if key in corpus:
            continue
        corpus[key] = norm(h['arabic'])
        had_raw[key] = h['arabic']
keys = list(corpus.keys())
texts = [corpus[k] for k in keys]
print('korpus', len(keys))

# ---- kueri ayat dari edisi berbeda (Tanzil simple) untuk meniru ortografi keluaran mesin
simple = json.load(open(f'{D}/ara-quransimple.json'))['quran']
q_ayat = [(f"Q{v['chapter']}:{v['verse']}", norm(v['text'])) for v in simple]
q_ayat = [x for x in q_ayat if len(x[1].split()) >= 6]
q_had = []
for k, raw in had_raw.items():
    w = norm(raw).split()
    if len(w) >= 30:
        q_had.append((k, w))

def window(words, lo=10, hi=18):
    n = random.randint(lo, min(hi, len(words)))
    st = random.randint(len(words) // 3, len(words) - n) if len(words) - n > len(words) // 3 else 0
    return words[st:st + n]

vocab = list({w for t in random.sample(texts, 3000) for w in t.split() if len(w) > 2})

def make(pool, kind_src):
    items = []
    picks = random.sample(pool, 500)
    conds = ['G'] * 200 + ['R'] * 75 + ['L'] * 75 + ['F'] * 75 + ['N'] * 75
    random.shuffle(conds)
    same = [k for k in keys if k[0] == 'Q'] if kind_src == 'Q' else [k for k in keys if k[0] in 'BM']
    for (ref, txt), c in zip(picks, conds):
        w = txt.split() if isinstance(txt, str) else window(txt)
        if isinstance(txt, str) and len(w) > 25:
            st = random.randint(0, len(w) - 15); w = w[st:st + 15]
        claim, true = ref, ref
        if c == 'R':
            claim = random.choice(same)
            while claim == ref or ' '.join(w) in corpus[claim]: claim = random.choice(same)
        elif c == 'L':
            j = random.randrange(1, len(w) - 1)
            if random.random() < 0.5:
                w = w[:j] + [random.choice(vocab)] + w[j + 1:]
            else:
                w = w[:j] + w[j + 1:]
        elif c == 'F':
            o_ref, o_txt = random.choice(pool)
            ow = o_txt.split() if isinstance(o_txt, str) else window(o_txt)
            h = len(w) // 2
            w = w[:h] + ow[len(ow) // 2:]
            true = None
        elif c == 'N':
            w = random.sample(vocab, len(w))
            true = None
        items.append(dict(src=kind_src, cond=c, claim=claim, true=true, q=' '.join(w)))
    return items

items = make(q_ayat, 'Q') + make(q_had, 'H')
print('kueri', len(items))

# ---- skor
for it in items:
    it['s_claim'] = fuzz.partial_ratio(it['q'], corpus[it['claim']])
    top = process.extract(it['q'], texts, scorer=fuzz.partial_ratio, limit=8)
    it['top'] = [(keys[t[2]], t[1]) for t in top]
    it['best'] = it['top'][0][0]; it['s_best'] = it['top'][0][1]

json.dump(items, open(f'{OUT}/items.json', 'w'), ensure_ascii=False)
json.dump({k:corpus[k] for k in keys}, open(f'{OUT}/corpus_norm.json','w'), ensure_ascii=False)
