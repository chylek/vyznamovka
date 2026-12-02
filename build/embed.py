"""Embed vocab lemmas with an Ollama embedding model -> data/emb-<model>[-TAG].npy (float16, L2-normalised).
usage: embed.py MODEL N [TEMPLATE [TAG]]   TEMPLATE uses {w}, default '{w}'; TAG suffixes the file name.
Resumable: progress is kept in <out>.part.npy, so a killed run continues where it stopped."""
import os, sys, time, numpy as np, requests
model, n = sys.argv[1], int(sys.argv[2])
tpl = sys.argv[3] if len(sys.argv) > 3 else "{w}"
tag = "-" + sys.argv[4] if len(sys.argv) > 4 else ""
dst = f"data/emb-{model.replace(':','_').replace('/','_')}{tag}.npy"
part = dst[:-4] + ".part.npy"
words = [l.split("\t")[0] for l in open("data/vocab.tsv")][:n]
out, t0 = (list(np.load(part)) if os.path.exists(part) else []), time.time()
for i in range(len(out), n, 64):
    r = requests.post("http://localhost:11434/api/embed",
                      json={"model": model, "input": [tpl.format(w=w) for w in words[i:i+64]]}, timeout=600)
    r.raise_for_status()
    out += r.json()["embeddings"]
    if i % 1024 == 0:
        np.save(part, np.array(out, dtype=np.float32)); print(i, f"{time.time()-t0:.0f}s", flush=True)
e = np.array(out, dtype=np.float32)
e /= np.linalg.norm(e, axis=1, keepdims=True)
np.save(dst, e.astype(np.float16))
if os.path.exists(part): os.remove(part)
print("done", e.shape, f"{time.time()-t0:.0f}s")
