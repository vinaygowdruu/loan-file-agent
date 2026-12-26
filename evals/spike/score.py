import json, collections
from evals.run import dataset
from loan_file_agent.fields import FIELDS, page_unit, parse, same
from loan_file_agent.reading import read_pdf, find
from loan_file_agent.readers import Recorded, read_with_model
from pathlib import Path
m1 = Recorded(Path("../answers.json"))
for w in ("text","vision"):
    d = json.load(open(w+".json")); c = collections.Counter(); bad=[]
    for case, files in dataset():
        for kind, data in files.items():
            x = d.get(f"{case.id}/{kind}")
            if not x: continue
            if "_error" in x["answer"]: c["errors"]+=1; continue
            doc = read_pdf(kind, data); u = page_unit(doc.text); c["docs"]+=1
            one = read_with_model(m1, kind, doc.text)[0]
            for n, truth in case.truth[kind].items():
                k = FIELDS[kind][n][0]
                a, b = (parse(k, p, u) if p and find(doc, p) else None for p in (one[n], x["answer"].get(n)))
                c["values"]+=1; c["second right"]+= same(k,b,truth); c["first right"]+= same(k,a,truth)
                if a is None or b is None: c["one or none"]+=1
                elif same(k,a,b):
                    ok = same(k,a,truth); c["agree right" if ok else "AGREE WRONG"]+=1
                    if not ok: bad.append((case.id,kind,n,a,truth))
                else: c["disagree"]+=1; bad.append((case.id,kind,n,"1st",a,"2nd",b,"true",truth))
    s = sorted(v["s"] for v in d.values()); print(w, dict(c), "median s", s[len(s)//2]); [print("  ",b) for b in bad]
