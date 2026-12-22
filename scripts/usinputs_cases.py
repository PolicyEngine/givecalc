"""Payloads for the suspect inputs. python usinputs_cases.py live|local ; writes usinputs-cases-<mode>.json"""
import json,sys,copy
def hh(state,person=None,tu=None,spm=None,household=None,base=None,spouse=None,year="2026",dependents=()):
    y=lambda d:{k:{year:v} for k,v in (d or {}).items()}
    ppl={"adult-1":y({"age":45,"is_tax_unit_dependent":False,**(base or {"employment_income":75000}),**(person or {})})}
    mu={}
    for i,d in enumerate(dependents):ppl[f"dep-{i}"]=y({"is_tax_unit_dependent":True,**d})
    ids=list(ppl)
    return {"people":ppl,"families":{"family":{"members":ids}},"marital_units":mu,"tax_units":{"tax_unit":{"members":ids,**y(tu)}},
      "spm_units":{"spm_unit":{"members":ids,**y(spm)}},"households":{"household":{"members":ids,"state_name":{year:state},**y(household)}}}
NJ=dict(nj_unemployment_insurance_base_period_wages=60000,nj_unemployment_insurance_base_period_weeks=40,nj_unemployment_insurance_weeks_claimed=20)
UT=dict(ut_ui_base_period_wages=60000,ut_ui_high_quarter_wages=16000,ut_ui_quarters_with_wages=4,ut_ui_weeks_unemployed=20)
W40={"employment_income":40000}
C={
 "nj_base_40k":(hh("NJ",base=W40),2000),
 "nj_ui_weeks_claimed":(hh("NJ",NJ,base=W40),2000),
 "ut_base_40k":(hh("UT",base=W40),2000),
 "ut_ui_weeks":(hh("UT",UT,base=W40),2000),
 "nj_nonref":(hh("NJ",tu={"nj_non_refundable_credits":500}),1000),
 "nj_base":(hh("NJ"),1000),
 "ok_adj":(hh("OK",tu={"ok_adjustments":30000}),1000),
 "ok_base":(hh("OK"),1000),
 "ga_529":(hh("GA",tu={"ga_investment_in_529_plan_deduction":4000}),1000),
 "ga_base":(hh("GA"),1000),
 "sc_tuition":(hh("SC",{"sc_tuition_credit":1500}),1000),
 "sc_base":(hh("SC"),1000),
 "co_ccap":(hh("CO",spm={"co_ccap_is_in_entry_process":True}),1000),
 "nj_ui_60k":(hh("NJ",NJ,base={"employment_income":60000}),1000),
 "ut_ui_60k":(hh("UT",UT,base={"employment_income":60000}),1000),
}
if __name__=="__main__":
    mode=sys.argv[1];out={};only=sys.argv[2:] or list(C)
    if mode=="live":
        import urllib.request,urllib.error
        def post(b):
            r=urllib.request.Request("https://policyengine--givecalc-fastapi-app.modal.run/api/savings",json.dumps(b).encode(),{"Content-Type":"application/json"})
            try:
                with urllib.request.urlopen(r,timeout=280) as x:return x.status,json.load(x)
            except urllib.error.HTTPError as e:return e.code,json.loads(e.read())
    else:
        import os
        root=os.environ["CODE"];sys.path.insert(0,root);os.chdir(root)
        from fastapi.testclient import TestClient
        from api.main import app
        cl=TestClient(app)
        def post(b):
            r=cl.post("/api/savings",json=b);return r.status_code,r.json()
    for k in only:
        h,g=C[k];s,j=post({"household":h,"donation_amount":g,"year":2026})
        if s==422:j=[d["msg"] for d in j["detail"]]
        out[k]=(s,j);print(k,s,{a:j[a] for a in("baseline_net_tax","tax_savings","baseline_net_income")} if s==200 else j,flush=True)
    import os;p=os.environ["OUT"]+f"/usinputs-cases-{mode}.json"
    try:old=json.load(open(p))
    except Exception:old={}
    json.dump({**old,**out},open(p,"w"),indent=1)
