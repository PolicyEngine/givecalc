"""One household per (accepted input, profile, gift); vectorised. argv: old|new outcsv"""
import json,sys,csv,time,re,os,gzip
R=os.path.dirname(os.path.abspath(__file__))+"/"
which,out=sys.argv[1:3]
O=json.load(gzip.open(R+"usinputs-reg-old.json.gz"))["vars"];N=json.load(gzip.open(R+"usinputs-reg-new.json.gz"))["vars"]
import ast
src=open(os.environ["CODE"]+"/givecalc/core/household.py").read()
for a in ast.parse(src).body:
    if isinstance(a,ast.Assign) and getattr(a.targets[0],"id","")=="RENAMED_INPUTS":REN=ast.literal_eval(a.value)
def okp(v):
    return not v["neut"] and not(v["end"] and v["end"]<"2026-01-01") and (v["period"] in("year","eternity") or v["set_input"])
SKIP={"charitable_cash_donations","members","person_id","household_id","tax_unit_id","spm_unit_id","family_id","marital_unit_id"}
names=[k for k,v in sorted(O.items()) if v["inp"] and okp(v) and k not in SKIP and not k.endswith("_id") and (k in REN or (k in N and N[k]["inp"] and okp(N[k])))]
ST=set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())
def state(k):
    s=k[:2].upper()
    return s if k[2:3]=="_" and s in ST and not k.startswith(("in_","de_minimis")) or (k.startswith("in_") and False) else ("IN" if k in("in_other_additions","in_other_subtractions") else "CA")
def value(k):
    v=O[k]
    if v["vt"]=="bool":return not(v["default"]=="True")
    if v["vt"]=="int":return 2
    if v["vt"]=="float":
        t=(k+v["label"]+v["unit"]).lower()
        if "/1" in v["unit"] or any(w in t for w in("rate","ratio","share","fraction","percent")):return 0.5
        if "hours" in t or "weeks" in t:return 20
        return 3000
    if v["vt"]=="Enum":
        c=[e for e in v["enum"] if e!=v["default"].split(".")[-1]]
        return c[0] if c else None
    return None
Y="2026"
def y(x):return {Y:x}
PROF={
 "itemizer":([dict(age=45,employment_income_before_lsr=150000,home_mortgage_interest=20000,real_estate_taxes=8000)],[False],10000),
 "family":([dict(age=40,employment_income_before_lsr=60000),dict(age=38,employment_income_before_lsr=25000),dict(age=8)],[False,False,True],3000),
 "retired":([dict(age=70,social_security_retirement_reported=24000,taxable_private_pension_income=45000,taxable_interest_income=3000)],[False],3000),
 "lowinc":([dict(age=30,employment_income_before_lsr=16000),dict(age=3)],[False,True],500),
}
import importlib.metadata as im
from policyengine_us import Simulation
import numpy as np
f=csv.writer(open(out,"w"));f.writerow(["profile","input","value","state","gift","tax","ben","ptc","net","mkt"])
for prof,(ppl,dep,gift) in PROF.items():
    t=time.time()
    S={c:{} for c in("people","families","marital_units","tax_units","spm_units","households")}
    rows=[];i=0
    sts=sorted(set(state(k) for k in names))
    jobs=[(None,None,s) for s in sts]+[(k,value(k),state(k)) for k in names if value(k) is not None]
    for k,val,s in jobs:
        for g in(0,gift):
            ids=[f"p{i}_{j}" for j in range(len(ppl))]
            for j,p in enumerate(ppl):
                r={a:y(b) for a,b in p.items()};r["is_tax_unit_dependent"]=y(dep[j]);r["charitable_cash_donations"]=y(float(g) if j==0 else 0.0)
                S["people"][ids[j]]=r
            ad=[x for x,d in zip(ids,dep) if not d]
            S["marital_units"][f"m{i}"]={"members":ad}
            for q,x in enumerate(z for z,d in zip(ids,dep) if d):S["marital_units"][f"m{i}_{q}"]={"members":[x]}
            for c in("families","tax_units","spm_units","households"):S[c][f"{c}{i}"]={"members":ids}
            S["households"][f"households{i}"]["state_name"]=y(s)
            if k:
                kk=k if which=="old" else REN.get(k,k)
                e=O[k]["entity"]
                rec=S["people"][ids[0]] if e=="person" else S[{"household":"households","tax_unit":"tax_units","spm_unit":"spm_units","family":"families","marital_unit":"marital_units"}[e]][f"m{i}" if e=="marital_unit" else {"household":"households","tax_unit":"tax_units","spm_unit":"spm_units","family":"families"}[e]+str(i)]
                rec[kk]=y(val)
            rows.append((prof,k or "BASE",val,s,g));i+=1
    sim=Simulation(situation=S)
    c=lambda v:np.asarray(sim.calculate(v,2026,map_to="household"),float)
    A=[c(v) for v in("household_tax","household_benefits","premium_tax_credit_in_force","household_net_income","household_market_income")]
    for n,r in enumerate(rows):f.writerow([*r,*[round(float(a[n]),2) for a in A]])
    print(prof,len(rows),round(time.time()-t),flush=True)
    del sim
print("done",im.version("policyengine-us"))
