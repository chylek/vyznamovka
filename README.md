# Významovka

Czech [Semantle](https://semantle.com)-style daily word game. Fully static: the
`docs/` folder is the whole site (GitHub Pages ready), no backend.

## How the ranking works

Each guess gets a **rank** (1 = closest to the secret), Contexto-style, instead of
a raw cosine score.

- **Vocabulary** – Czech word forms from [wordfreq](https://github.com/rspeer/wordfreq),
  lemmatised with [simplemma](https://github.com/adbar/simplemma). An LLM pass (Jev)
  drops English words and slang spellings; `build/dedupe.py` then folds accent typos
  (`svuj`, `vedet`, `běhěm` – Jev + fastText + frequency ratio, with a short keep-list
  of real look-alikes like `byt/být`, `hřát/hrát`) and inflected / `ne-` forms Jev
  flags (`vyzní`, `nezazní`) into their headword. ~32k guessable words; ~83k other
  forms map to them, so typing `psa`, `clovek` or `nezazní` still works.
- **Long tail** – every other word is guessable too: all ~710k lowercase Czech tokens of
  fastText (top 1M rows get their own vector) plus every headword of the LibreOffice
  hunspell `cs_CZ` dictionary (GPL; vectors from fastText's subword model, so words Common
  Crawl never saw still get one). ~307k extra lemmas as int8 PCA-128 vectors and ~224k
  form→lemma pairs, in `docs/w/<first 3 letters>.json` shards (median under 1 kB, largest 1.4 MB),
  fetched only when such a word is typed. The browser scores it against the day's
  secret vector and ranks it among the core words. Long-tail words never appear as
  secrets, hints or in the nearest-words list.
- **Base similarity** – [fastText cc.cs.300](https://fasttext.cc/docs/en/crawl-vectors.html)
  (Common Crawl + Wikipedia, CC BY-SA 3.0) cosine. Ranks every word.
- **Part-of-speech debiasing** – fastText neighbours cluster by part of speech (for
  `technický` the noun `technika` was #3487). `build/pos.py` guesses the POS from the
  ending and subtracts each POS's mean vector before any comparison (core, long tail,
  Jev pool): `technika` is now #2, `technologie` #8.
- **Top 1000** – the 1000 nearest fastText words are re-ranked by a blend of
  60 % *“is this closely related in meaning to the secret?”* probability from
  [Jev](https://typesafe.ai) and 40 % fastText rank. That fixes the classic word2vec
  oddities (antonyms and co-occurring words ranked as “similar”).
- **Per-day file** `docs/d/<n>.bin` (~34 kB): `uint16[1001]` secret + top-1000 word
  indices, then `uint8` fastText cosine for every word (ranks 1001+ are sorted in
  the browser). Day 1 = 2026-11-14, 365 days generated.

Transformer embedding models were benchmarked on single words (`build/embeval.py`: an LLM judges
each model's top 10 for 40 secrets). bge-m3 is about as good as fastText on meaning (and better on
same-root words); EmbeddingGemma and Qwen3-Embedding-0.6B without its instruction prompt mostly
match spelling. All of them fail on short words (`pes` → pec, ples). fastText stays: it's already
built, its vectors are small enough for the browser, and the LLM re-rank covers the top end.

## Build

```sh
python -m venv .venv && .venv/bin/pip install -r requirements.txt
curl -sL https://dl.fbaipublicfiles.com/fasttext/vectors-crawl/cc.cs.300.vec.gz | gunzip -c | head -400001 > data/cc.cs.300.head.vec
.venv/bin/python build/vocab.py          # data/vocab.tsv, data/forms.json
.venv/bin/python build/clean.py 110000   # Jev: which lemmas are clean Czech (cached)
.venv/bin/python build/vectors.py        # data/words.txt, data/ft.npy
.venv/bin/python build/dedupe.py         # fold typos + inflected forms into forms.json (Jev, cached)
# build/pick_secrets.py only once: data/secrets.txt is committed and is the schedule
curl -sL https://dl.fbaipublicfiles.com/fasttext/vectors-crawl/cc.cs.300.vec.gz -o data/cc.cs.300.vec.gz
curl -sL https://dl.fbaipublicfiles.com/fasttext/vectors-crawl/cc.cs.300.bin.gz | gunzip > data/cc.cs.300.bin
for f in cs_CZ.dic cs_CZ.aff; do curl -sL https://raw.githubusercontent.com/LibreOffice/dictionaries/master/cs_CZ/$f -o data/$f; done
.venv-ft/bin/python build/subword.py     # see its docstring for the Python 3.11 venv
.venv/bin/python build/longtail.py       # docs/w/*.json + data/pca.npz incl. POS centroids (before days.py)
.venv/bin/python build/fold.py           # accent-free spellings -> accented words in docs/w (sef -> šéf)
.venv/bin/python build/days.py
cp data/words.txt docs/
```

Jev needs `JEV_API_KEY` in the environment. Changing `data/words.txt` changes word
indices, so regenerate all of `docs/d/` together with it.

**Spoilers:** with no backend the answers are public by design – each day file
contains its secret and `data/secrets.txt` is the whole schedule. Fine for a
friends-and-family game; hiding them would need a server.

Play locally: `python -m http.server -d docs`, `?d=N` opens day N.

## Licences

Code: MIT (`LICENSE`). Data in `docs/` is derived from
[fastText cc.cs.300](https://fasttext.cc/docs/en/crawl-vectors.html) (CC BY-SA 3.0),
[wordfreq](https://github.com/rspeer/wordfreq) (CC BY-SA 4.0) and, in `docs/w/`, the
[LibreOffice cs_CZ hunspell dictionary](https://github.com/LibreOffice/dictionaries/tree/master/cs_CZ) (GPL).
