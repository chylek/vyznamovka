"""Fair comparison of word embeddings for the game (re-check of the 2026-11 transformer dead end).
Eval vocab V = first 15k of vocab.tsv (what embed.py embedded) that survived into words.txt.
Per embedding, raw and 'abtt' (mean removed + top 5 principal components removed, Mu & Viswanath 2018):
  auc     Jev-judged pool words of each secret: AUC of cosine for related (p>=.7) vs unrelated (p<=.2).
          The pool was picked by fastText, so this measures discrimination, not recall.
  p@10    Jev 'closely related in meaning?' over each embedding's own top 10 (40 secrets, cached in
          data/jev-eval.json). Unbiased across embeddings.
  sem10   like p@10 but only related words NOT sharing the secret's first 3 letters (meaning, not spelling)
  pre3    share of the top 10 that start with the secret's first 3 letters (Jev-related words: see 'natural').
usage: embeval.py   (needs JEV_API_KEY for uncached p@10 pairs)"""
import glob, json, os, sys, numpy as np
sys.path.insert(0, "build"); from pos import pos, debias

vocab = [l.split("\t")[0] for l in open("data/vocab.tsv")][:15000]
words = open("data/words.txt").read().split()
wix = {w: i for i, w in enumerate(words)}
keep = [i for i, w in enumerate(vocab) if w in wix]
V = [vocab[i] for i in keep]; vix = {w: i for i, w in enumerate(V)}
print(f"V = {len(V)} words")

def norm(e): return e / np.linalg.norm(e, axis=1, keepdims=True)
def abtt(e, d=5):
    e = e - e.mean(0); u = np.linalg.svd(e, full_matrices=False)[2][:d]
    return norm(e - e @ u.T @ u)

embs = {}
ft = np.load("data/ft.npy").astype(np.float32)
pca = np.load("data/pca.npz"); known = set(words)
ftd = debias(ft, np.array([pos(w, known) for w in words]), pca["cent"])
embs["fasttext"] = norm(ft[[wix[w] for w in V]])
embs["fasttext-debiased(game)"] = norm(ftd[[wix[w] for w in V]])
for p in sorted(glob.glob("data/emb-*.npy")):
    name = p[9:-4]
    if name in ("embeddinggemma",):  # stale: not reproducible from vocab.tsv rows (template unknown)
        continue
    e = np.load(p).astype(np.float32)
    if len(e) < 15000: continue
    embs[name] = norm(e[keep]); embs[name + "+abtt"] = abtt(e[keep])

secrets = [s for s in open("data/secrets.txt").read().split() if s in vix]
jev = {s: json.load(open(f"data/jev/{s}.json")) for s in secrets if os.path.exists(f"data/jev/{s}.json")}
evalsec = sorted(jev)[::max(1, len(jev) // 40)][:40]
cache_p = "data/jev-eval.json"
cache = json.load(open(cache_p)) if os.path.exists(cache_p) else {}

def auc(pos_s, neg_s):
    a = np.concatenate([pos_s, neg_s]); r = a.argsort().argsort() + 1
    n1, n0 = len(pos_s), len(neg_s)
    return (r[:n1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)

# natural prefix rate among Jev-related words
rel = [(s, w) for s in jev for w, p in jev[s].items() if p >= .7 and w in vix]
print(f"natural: {np.mean([w[:3] == s[:3] for s, w in rel]):.2f} of Jev-related pool words share the first 3 letters")

rows, tops = [], {}
for name, e in embs.items():
    aucs = []
    for s, d in jev.items():
        sv = e[vix[s]]
        P = [sv @ e[vix[w]] for w, p in d.items() if p >= .7 and w in vix and w != s]
        N = [sv @ e[vix[w]] for w, p in d.items() if p <= .2 and w in vix]
        if len(P) >= 3 and len(N) >= 3: aucs.append(auc(np.array(P), np.array(N)))
    pre, top = [], {}
    for s in jev:
        sc = e @ e[vix[s]]; sc[vix[s]] = -9
        t = [V[i] for i in np.argpartition(-sc, 10)[:10]]
        pre.append(np.mean([w[:3] == s[:3] for w in t]))
        if s in evalsec: top[s] = sorted(t, key=lambda w: -sc[vix[w]])
    tops[name] = top
    rows.append([name, np.mean(aucs), np.mean(pre)])

todo = sorted({(s, w) for t in tops.values() for s, ws in t.items() for w in ws if f"{s}|{w}" not in cache})
if todo:
    from jev import noul
    by = {}
    for s, w in todo: by.setdefault(s, []).append(w)
    for s, ws in by.items():
        cache.update({f"{s}|{w}": p for w, p in zip(ws, noul({"language": "Czech", "secret_word": s},
                     [f"Is „{w}“ closely related in meaning to the secret word?" for w in ws]))})
    json.dump(cache, open(cache_p, "w"), ensure_ascii=False)

print(f"\n{'embedding':34s} {'auc':>5s} {'p@10':>5s} {'sem10':>5s} {'pre3':>5s}   ({len(jev)} secrets; p@10 over {len(evalsec)})")
for name, a, pr in rows:
    hits = [(cache[f"{s}|{w}"] >= .5, w[:3] == s[:3]) for s, ws in tops[name].items() for w in ws]
    p10 = np.mean([h for h, _ in hits]); sem = np.mean([h and not same for h, same in hits])  # related, other stem
    print(f"{name:34s} {a:5.3f} {p10:5.2f} {sem:5.2f} {pr:5.2f}")
for s in ("pes", "podlaha", "barva", "bolest"):
    if s in tops.get("fasttext", {}) or s in vix:
        print(f"\n=== {s}")
        for name, e in embs.items():
            sc = e @ e[vix[s]]; sc[vix[s]] = -9
            print(f"  {name:32s}", ", ".join(V[i] for i in np.argsort(-sc)[:8]))
