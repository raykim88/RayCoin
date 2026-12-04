import json,re,time,datetime as dt,urllib.request,os
S='/tmp/claude-0/-home-user-RayCoin/74d0d56b-49f7-585d-87f6-2378cf212a06/scratchpad'
KST=dt.timezone(dt.timedelta(hours=9))
d=json.load(open('aggr/status.json'))
okx={i['instId'].split('-')[0] for i in json.load(open(S+'/okx.json'))['data'] if i['instId'].endswith('USDT-SWAP')}
# anchor
ref=[p for p in d['positions'] if p['symbol']=='PONS' and p['status']=='OPEN'][0]
anchor=dt.datetime(2026,12,4,6,26,26,tzinfo=KST)-dt.timedelta(minutes=ref['bought_min'])
def sym(c):
    for s in (c, re.sub(r'2$','',c)):
        if s in okx: return s
cache=S+'/okxc'; os.makedirs(cache,exist_ok=True)
def candles(inst,t0,t1):
    fn=f'{cache}/{inst}_{t0}.json'
    if os.path.exists(fn): return json.load(open(fn))
    out={}; after=t1+60_000
    while True:
        u=f'https://www.okx.com/api/v5/market/history-candles?instId={inst}&bar=1m&limit=100&after={after}'
        r={}
        for k in range(4):
            try: r=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'curl/8.0'}),timeout=20)); break
            except Exception as e: time.sleep(2)
        rows=r.get('data',[])
        if not rows: break
        for x in rows: out[int(x[0])]=[float(x[1]),float(x[2]),float(x[3]),float(x[4])]
        after=int(rows[-1][0])
        time.sleep(0.12)
        if after<=t0: break
    res=sorted([[k]+v for k,v in out.items() if t0<=k<=t1])
    json.dump(res,open(fn,'w')); return res
SL,TP,TA,TG,H=6,8,4,2,360
rows=[]
for p in d['positions']:
    if p['status']!='CLOSED' or p.get('side')!='SHORT': continue
    s=sym(p['symbol'])
    roe_up=p['series'][-1] if p['series'] else 0
    if not s: rows.append((p['symbol'],None,roe_up,p['cost_usd'])); continue
    t=anchor+dt.timedelta(minutes=p['bought_min'])
    # align with bought_time seconds
    bt=dt.datetime.strptime(p['bought_time'],'%H:%M:%S').time()
    t=t.replace(hour=bt.hour,minute=bt.minute,second=bt.second) if abs((t.replace(hour=bt.hour,minute=bt.minute,second=bt.second)-t).total_seconds())<3600 else t
    t0=int(t.timestamp()//60*60*1000)+60_000  # next full minute open
    c=candles(f'{s}-USDT-SWAP',t0,t0+H*60_000)
    if not c: rows.append((p['symbol'],'nodata',roe_up,p['cost_usd'])); continue
    e=c[0][1]; peak=0; ex=None
    for k,o,h,l,cl in c:
        adv=(h/e-1)*100; fav=(1-l/e)*100
        if adv>=SL: ex=-SL; break
        peak=max(peak,fav)
        if fav>=TP: ex=TP; break
        if peak>=TA and (1-cl/e)*100<=peak-TG: ex=(1-cl/e)*100; break
    if ex is None: ex=(1-c[-1][4]/e)*100
    roe=ex*5-0.05*2*5   # taker fee 0.05% each side
    rows.append((p['symbol'],roe,roe_up,p['cost_usd']))
json.dump(rows,open(S+'/okx_replay.json','w'))
have=[r for r in rows if isinstance(r[1],float)]
no=[r for r in rows if r[1] is None]; nd=[r for r in rows if r[1]=='nodata']
f=lambda L,i: sum(r[i]*r[3]/100 for r in L)
print('total closed',len(rows),'| okx perp',len(have),'| no perp',len(no),'| no data',len(nd))
print('perp coins  : upbit pnl $%.0f  -> okx replay $%.0f  win %.0f%% (upbit win %.0f%%)'%(f(have,2),f(have,1),100*sum(r[1]>0 for r in have)/len(have),100*sum(r[2]>0 for r in have)/len(have)))
print('no-perp coins upbit pnl $%.0f'%f(no,2), ' nodata $%.0f'%f(nd,2))
