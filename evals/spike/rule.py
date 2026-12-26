import json, re, collections
from pathlib import Path
from evals.run import dataset
from loan_file_agent.fields import FIELDS, page_unit, parse, same, plain_name
from loan_file_agent.reading import read_pdf, find
from loan_file_agent.readers import Recorded, read_with_model
m1=Recorded(Path("../answers.json")); d=json.load(open("text.json"))
ALWAYS={"financials":{"sales","net_profit","depreciation","interest"},"credit_report":{"score","overdue","active_emi"}}
def clean(p): return re.sub(r"^\s*M/s\s+","",p.split("|")[0]).strip() if p else p
for loose in (True, False):
    tot=[];wrong=0;acc=0
    for case,files in dataset():
        if case.layout not in "CD" or not all(f"{case.id}/{k}" in d for k in files): continue
        ask=[]
        for kind,data in files.items():
            doc=read_pdf(kind,data);u=page_unit(doc.text);a=read_with_model(m1,kind,doc.text)[0];b=d[f"{case.id}/{kind}"]["answer"]
            head=plain_name(doc.text.split("\n")[0])
            for n,t in case.truth[kind].items():
                k=FIELDS[kind][n][0]; x,y=a[n],b.get(n)
                if k=="text": x,y=clean(x),clean(y)
                va,vb=(parse(k,p,u) if p and find(doc,p) else None for p in (x,y))
                ok=va is not None and vb is not None and same(k,va,vb)
                if k=="text" and va and plain_name(va)==head: ok=False
                if not loose and n in ALWAYS.get(kind,()): ok=False
                if ok:
                    acc+=1; wrong+=not same(k,va,t)
                else: ask.append(f"{kind}.{n}")
        tot.append((case.id,len(ask)))
        if not loose: print(case.id,case.layout,sum(len(v) for v in case.truth.values()),"ask",ask)
    print("agreement only" if loose else "stricter rule",tot,"mean",sum(x[1] for x in tot)/len(tot),"accepted",acc,"wrong",wrong)
