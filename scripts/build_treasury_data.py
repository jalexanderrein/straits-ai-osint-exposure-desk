"""Build client/src/data/treasury.json for the Treasury experience.
Tiers: assessed = agent-assessed GTEK holding (sourced domain rows reused by ticker);
screened = listing-currency rule calibrated on GTEK-assessed holdings; open = not yet assessed (0-3 every lens)."""
import json, openpyxl, collections, os
# Workspace root that holds gtek_run/ and causeway/; override with WORKSPACE_ROOT.
R=os.environ.get('WORKSPACE_ROOT', os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))) + os.sep
t=json.load(open(R+'gtek_run/trace_final.json')); ev=t['events']
D=json.load(open(R+'causeway/client/src/data/gtek.json'))
fund=[e for e in ev if e['role']=='1'][0]['payload']
W={h['holding_id']:h['weight_pct_nav'] for h in fund['holdings']}
ROWS={a['holding_id']:{r['domain']:[r['severity_low'],r['severity_high']] for r in a['domain_rows']} for a in [e for e in ev if e['role']=='6'][0]['payload']['assessments']}
G={h['ticker']:h for h in D['holdings']}
COEF=dict(POL=.25,ECO=.25,TEC=.35,ENV=.15)
OPEN={k:[0,3] for k in COEF}
RULES={'TWD':dict(POL=[0,3],ECO=[0,3],TEC=[0,3],ENV=[2,3]),
       'CNY':dict(POL=[3,3],ECO=[0,3],TEC=[0,3],ENV=[0,3]),
       'HKD':dict(POL=[2,3],ECO=[0,3],TEC=[0,3],ENV=[0,3])}
def calc(rows,zero=()):
    lo=hi=nav=0;K=U=0
    for r in rows:
        d={k:([0,0] if k in zero else v) for k,v in r['sev'].items()}
        lo+=max(r['w']-r['tol'],0)*sum(COEF[k]*d[k][0] for k in COEF)/3
        hi+=(r['w']+r['tol'])*sum(COEF[k]*d[k][1] for k in COEF)/3
        if any(v[0]>=2 for v in d.values()): K+=r.get('n',1); nav+=max(r['w']-r['tol'],0)
        elif any(v[1]>=2 for v in d.values()): U+=r.get('n',1)
    return round(lo,2),round(hi,2),K,U,round(nav,2)
# GTEK
gt=[]
for h in D['holdings']:
    gt.append(dict(t=h['ticker'],n1=h['name'],w=W[h['id']],tol=0.005,tier='assessed',sev=ROWS[h['id']],dir=h['dir']))
print('GTEK base',calc(gt),'noPOL',calc(gt,('POL',)))
def load(f):
    ws=openpyxl.load_workbook(R+'treasury_data/'+f+'.xlsx').active; rows=list(ws.iter_rows(values_only=True))
    hdr=[i for i,r in enumerate(rows) if r and r[0]=='Name'][0]
    return rows[0][1], rows[2][1], [r for r in rows[hdr+1:] if r[0] and isinstance(r[4],(int,float))]
funds=[dict(id='GTEK',name=D['fund']['name'],issuer=D['fund']['issuer'],asof=D['fund']['asof'],
    src='GTEK_holdings_2026-12-02.xlsx (Goldman Sachs Asset Management)',url=None,rows=gt,count=len(gt))]
URL='https://www.ssga.com/us/en/intermediary/library-content/products/fund-data/etfs/us/holdings-daily-us-en-{}.xlsx'
for f in ['XLK','XNTK','XSD','SPY','SPEM','GXC']:
    name,asof,data=load(f); rows=[]
    for r in data:
        tk,cur=str(r[1]),r[7]; w=float(r[4])
        if tk in G: rows.append(dict(t=tk,n1=r[0],w=w,tol=5e-7,tier='assessed',sev=ROWS[G[tk]['id']],dir=G[tk]['dir'],cur=cur))
        elif cur in RULES: rows.append(dict(t=tk,n1=r[0],w=w,tol=5e-7,tier='screened',sev=RULES[cur],dir='downside',cur=cur))
        else: rows.append(dict(t=tk,n1=r[0],w=w,tol=5e-7,tier='open',sev=OPEN,dir='undetermined',cur=cur))
    funds.append(dict(id=f,name=name.replace('®',''),issuer='State Street Global Advisors',asof=asof.replace('As of ',''),src=f'{f} daily holdings file',url=URL.format(f.lower()),rows=rows,count=len(rows)))
out=[]
for F in funds:
    rows=sorted(F['rows'],key=lambda r:-r['w'])
    keep=[r for r in rows if r['tier']=='assessed']+[r for r in rows if r['tier']=='screened'][:40]+[r for r in rows if r['tier']=='open'][:12]
    ks={id(r) for r in keep}; rest=collections.defaultdict(lambda:dict(w=0,n=0))
    for r in rows:
        if id(r) in ks: continue
        rest[r['tier']+'|'+(r.get('cur') if r['tier']=='screened' else '')]['w']+=r['w']; rest[r['tier']+'|'+(r.get('cur') if r['tier']=='screened' else '')]['n']+=1
    agg=[]
    for k,v in rest.items():
        tier,cur=k.split('|'); sev=RULES[cur] if tier=='screened' else (OPEN if tier=='open' else None)
        assert sev, k
        agg.append(dict(t='',n1=f"Other {'screened '+cur+'-listed' if tier=='screened' else 'not-yet-assessed'} holdings",w=v['w'],tol=5e-7*v['n'],tier=tier,sev=sev,dir='downside' if tier=='screened' else 'undetermined',n=v['n'],group=True))
    full=calc(rows); comp=calc(keep+agg); assert abs(full[0]-comp[0])<0.02 and abs(full[1]-comp[1])<0.02,(F['id'],full,comp)
    cov={tier:round(sum(r['w'] for r in rows if r['tier']==tier),2) for tier in ['assessed','screened','open']}
    cnt={tier:sum(1 for r in rows if r['tier']==tier) for tier in ['assessed','screened','open']}
    out.append(dict({k:F[k] for k in ['id','name','issuer','asof','src','url','count']},coverage=cov,counts=cnt,
        rows=[{k:round(v,4) if k in('w','tol') else v for k,v in r.items() if k!='cur'}|({'cur':r['cur']} if 'cur' in r else {}) for r in keep+agg]))
    print(F['id'],F['count'],cov,'base',full,'noPOL',calc(rows,('POL',)))
# shared holdings across funds (assessed tier only)
sh=collections.defaultdict(list)
for F in funds:
    for r in F['rows']:
        if r['tier']=='assessed': sh[r['t']].append([F['id'],round(r['w'],3)])
shared=[dict(t=k,name=G[k]['name'],funds=v,dir=G[k]['dir'],status=G[k]['status']) for k,v in sh.items() if len(v)>=3]
shared.sort(key=lambda s:(-len(s['funds']),-sum(x[1] for x in s['funds'])))
# calibration evidence for rules
cal={}
for cur,dom in [('TWD','ENV'),('CNY','POL'),('HKD','POL')]:
    names=[]
    for F in funds[1:]:
        for r in F['rows']:
            if r['tier']=='assessed' and r.get('cur')==cur and r['t'] not in [n[0] for n in names]: names.append([r['t'],G[r['t']]['name'],ROWS[G[r['t']]['id']][dom]])
    cal[cur]=dict(domain=dom,observed=names)
json.dump(dict(coef=COEF,rules=RULES,calibration=cal,funds=out,shared=shared),open(R+'causeway/client/src/data/treasury.json','w'))
print(len(shared),'shared'); print(json.dumps(cal)[:900])
