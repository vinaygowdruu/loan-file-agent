"""Second-reader test on the 16 practice files whose layouts the patterns do not know."""
import base64, io, json, sys, time
from pathlib import Path
import httpx, pypdfium2
from PIL import ImageOps
from evals.run import dataset
from loan_file_agent.fields import DOC_NAMES, FIELDS
from loan_file_agent.reading import read_pdf
from loan_file_agent.readers import SYSTEM, HttpModel, read_with_model
which, limit = sys.argv[1], int(sys.argv[2])
out = Path(f"{which}.json"); done = json.loads(out.read_text()) if out.exists() else {}
http = httpx.Client(base_url="http://127.0.0.1:11434", timeout=600)
def image(kind, data):
    im = pypdfium2.PdfDocument(data)[0].render(scale=1.5).to_pil().convert("RGB")
    if kind == "bank_statement": im = im.crop((0, 0, im.width, int(im.height * .24)))
    else: im = im.crop((0, 0, im.width, int(im.height * .95)))
    box = ImageOps.invert(im.convert("L")).point(lambda v: 255 if v > 60 else 0).getbbox()
    im = im.crop((max(box[0]-20,0), max(box[1]-20,0), min(box[2]+20,im.width), min(box[3]+20,im.height)))
    b = io.BytesIO(); im.save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()
def vision(kind, data):
    w = FIELDS[kind]
    schema = {"type":"object","additionalProperties":False,"required":list(w),"properties":{k:{"type":["string","null"]} for k in w}}
    asked = "\n".join(f"- {k}: {m}" for k,(_,m) in w.items())
    r = http.post("/api/chat", json={"model":"qwen3-vl:2b-instruct","stream":False,"format":schema,"options":{"temperature":0,"seed":1,"num_predict":500},
        "messages":[{"role":"system","content":SYSTEM},{"role":"user","content":f"Document type: {DOC_NAMES[kind]}\nFields:\n{asked}","images":[image(kind,data)]}]})
    r.raise_for_status(); a = json.loads(r.json()["message"]["content"])
    return {k:(str(a[k]) if a.get(k) not in (None,"","null") else None) for k in w}
text = HttpModel("http://127.0.0.1:11434/v1/", "granite4:micro", "x", 600)
HARD = ["LF-201/application","LF-203/application","LF-208/gst_summary","LF-210/gst_summary","LF-212/gst_summary","LF-213/gst_summary","LF-215/bank_statement"]
n = 0
items = [(c, k, d) for c, f in dataset() if c.layout in "CD" for k, d in f.items()]
items.sort(key=lambda x: f"{x[0].id}/{x[1]}" not in HARD)
for case, kind, data in items:
    key = f"{case.id}/{kind}"
    if "_error" not in done.get(key, {"answer": {"_error": 1}})["answer"]: continue
    if n >= limit: sys.exit()
    t = time.perf_counter()
    try: ans = vision(kind, data) if which == "vision" else read_with_model(text, kind, read_pdf(kind, data).text)[0]
    except Exception as e: ans = {"_error": repr(e)[:200]}
    done[key] = {"answer": ans, "s": round(time.perf_counter()-t, 1)}; n += 1
    out.write_text(json.dumps(done, indent=1)); print(key, done[key]["s"], flush=True)
sys.exit()
for case, files in dataset():
    if case.layout not in "CD": continue
    for kind, data in files.items():
        key = f"{case.id}/{kind}"
        if key in done: continue
        if n >= limit: sys.exit()
        t = time.perf_counter()
        try: ans = vision(kind, data) if which == "vision" else read_with_model(text, kind, read_pdf(kind, data).text)[0]
        except Exception as e: ans = {"_error": repr(e)[:200]}
        done[key] = {"answer": ans, "s": round(time.perf_counter()-t, 1)}; n += 1
        out.write_text(json.dumps(done, indent=1)); print(key, done[key]["s"], flush=True)
