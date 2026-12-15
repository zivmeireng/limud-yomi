import json, urllib.request, sys, os
U='https://noexdpbfksinvywmeied.supabase.co/functions/v1/admin-seed'
K=sys.argv[1]; S=open(os.path.expanduser('~/.seed_secret')).read().strip(); d=json.load(open(sys.argv[2]))
def post(b):
    r=urllib.request.Request(U,data=json.dumps(b,ensure_ascii=False).encode(),headers={'apikey':K,'Authorization':'Bearer '+K,'Content-Type':'application/json','x-seed-secret':S})
    return json.load(urllib.request.urlopen(r,timeout=120))
for t,rows in d.items():
    for i in range(0,len(rows),100):
        b=[{k:r[k] for k in ('track','seq','title','words','blocks')} for r in rows[i:i+100]]
        post({'action':'upsert','rows':b})
    print(t,post({'action':'finalize','track':t,'count':len(rows)}),len(rows))
