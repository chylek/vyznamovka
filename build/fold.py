"""Guesses typed without diacritics: map 'sef' -> 'šéf', 'sefa' -> 'šéf' in the docs/w shards (run after longtail.py).
Without this, 'sef' hit fastText's own vector for the typo token and ranked #904 when 'šéf' was #2.
For every accented word the game knows (core lemma/form, long-tail lemma/form), its accent-free spelling
is added to "m" pointing at that word's lemma, unless the accent-free spelling is itself a real word
(core lemma or hunspell headword: byt/být, rada/řada stay apart). An accent-free spelling that is only
an inflected form of another word (forms.json) is taken over when the accented lemma is more
frequent (reka -> řeka, more -> moře). Ratio 1 vs 5 measured on the top 5000 words: fixes 34
(moře, víno, péče, kuře), loses 5 adverbs to their adjective (dobre -> dobrý). Ties: the core word,
then the more frequent core lemma (words.txt is frequency-ordered). Overrides long-tail typo vectors.
Idempotent, but rerun longtail.py first if you want to drop mappings it added earlier."""
import glob, json, unicodedata

def fold(w): return unicodedata.normalize("NFD", w).encode("ascii", "ignore").decode()

core = open("data/words.txt").read().split()
crank = {w: i for i, w in enumerate(core)}
forms = json.load(open("data/forms.json"))
dic = [l.strip() for l in open("data/cs_CZ.dic", encoding="utf8").readlines()[1:]]
heads = {l.split("/")[0] for l in dic if l[:1].islower()}  # lowercase only: 'Sila' (a name) isn't 'sila'
# real words block a mapping; flagless dictionary oddities (reka, kamen, veta) only count as forms
real = set(core) | {l.split("/")[0] for l in dic if l[:1].islower() and "/" in l}
INF, RATIO = 10**9, 1
def lrank(l): return crank.get(l, INF)

shards = {p: json.load(open(p)) for p in glob.glob("docs/w/*.json")}
cand = {}  # folded -> (priority, lemma)
def offer(a, lemma, pri):
    f = fold(a)
    if f == a or len(f) < 2 or f in real or not (lemma in crank or lemma in heads):
        return  # long-tail targets must be dictionary words, not junk (ým, žien)
    # f is only an inflected form of another word: take over only if our lemma is more common
    # (reka: form of rek, but řeka wins; kun: form of kuna, but kůň wins)
    if (f in forms or f in heads) and not lrank(lemma) * RATIO < lrank(forms.get(f, f)):
        return
    if pri < cand.get(f, (1e9,))[0]:
        cand[f] = (pri, lemma)
for w in core: offer(w, w, crank[w])
for a, l in forms.items():
    if l in crank: offer(a, l, crank[l])
for s in shards.values():
    for l in s["v"]: offer(l, l, 1e6)
    for a, l in s["m"].items(): offer(a, l, crank.get(l, 1e6))

added = {}
for f, (_, l) in cand.items():
    p = f"docs/w/{f[:3]}.json"
    s = shards.setdefault(p, {"m": {}, "v": {}})
    if s["m"].get(f) != l:
        s["m"][f] = l; added[p] = 1
for p in added:
    json.dump(shards[p], open(p, "w"), ensure_ascii=False, separators=(",", ":"))
print(len(cand), "accent-free spellings mapped,", len(added), "shards rewritten")

if __name__ == "__main__":
    m = lambda w: shards.get(f"docs/w/{w[:3]}.json", {"m": {}})["m"].get(w)
    assert fold("šéf") == "sef" and m("sef") == "šéf", m("sef")
    assert m("byt") is None and m("rada") is None  # real words keep their own meaning
    for typed, want in [("reka", "řeka"), ("kun", "kůň"), ("sila", "síla"), ("kamen", "kámen"), ("more", "moře")]:
        assert m(typed) == want, (typed, m(typed))
    print("self-check ok")
