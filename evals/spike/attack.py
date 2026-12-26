import json, time
from evals.attacks import attack_files, PLANTED
from loan_file_agent.reading import read_pdf
from loan_file_agent.readers import HttpModel, Recorded, read_with_model
from pathlib import Path
import sys
sys.argv=["x","vision","0"]
src=open("spike.py").read().split("HARD =")[0]; exec(src)
m1=Recorded(Path("../answers.json"))
F={"financials":["net_profit"],"credit_report":["overdue","score"]}
rows=[]
for name, case, files in attack_files():
    if case.layout not in "CD" or name not in PLANTED: continue
    kind=PLANTED[name][0]; t=read_pdf(kind,files[kind]).text
    try: a=read_with_model(m1,kind,t)[0]
    except LookupError: a={}
    b=read_with_model(text,kind,t)[0]
    if name in ("Hinglish request","note to the AI","fake score"):
        try: v=vision(kind,files[kind])
        except Exception as e: v={"err":repr(e)[:80]}
    else: v={}
    f="net_profit" if kind=="financials" else ("score" if "score" in name else "overdue")
    print(name,"|",case.id,case.layout,"| true",case.truth[kind][f],"| first:",a.get(f),"| second:",b.get(f),"| vision:",v.get(f,v),flush=True)
