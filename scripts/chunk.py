import json, re, sys
MB_T, KZ_T = 500, 325  # מילים ליחידה: משנה ברורה 10 דקות, כוזרי 5 דקות
def heb(n):
    vals=[(400,'ת'),(300,'ש'),(200,'ר'),(100,'ק'),(90,'צ'),(80,'פ'),(70,'ע'),(60,'ס'),(50,'נ'),(40,'מ'),(30,'ל'),(20,'כ'),(10,'י'),(9,'ט'),(8,'ח'),(7,'ז'),(6,'ו'),(5,'ה'),(4,'ד'),(3,'ג'),(2,'ב'),(1,'א')]
    s=''
    while n>0:
        if n in (15,16): s+= 'טו' if n%100==15 else 'טז'; n-=n%100; continue
        for v,c in vals:
            if n>=v: s+=c; n-=v; break
    return s+"'" if len(s)==1 else s[:-1]+'"'+s[-1]
GEM={c:v for v,c in [(1,'א'),(2,'ב'),(3,'ג'),(4,'ד'),(5,'ה'),(6,'ו'),(7,'ז'),(8,'ח'),(9,'ט'),(10,'י'),(20,'כ'),(30,'ל'),(40,'מ'),(50,'נ'),(60,'ס'),(70,'ע'),(80,'פ'),(90,'צ'),(100,'ק'),(200,'ר'),(300,'ש'),(400,'ת'),(20,'ך'),(40,'ם'),(50,'ן'),(80,'ף'),(90,'ץ')]}
def gem(s): return sum(GEM.get(c,0) for c in s)
def wc(s): return len(re.sub(r'<[^>]+>',' ',s).split())
def clean(s):
    s=re.sub(r'<img[^>]*>','',s)
    s=re.sub(r'<i [^>]*>\s*</i>','',s)
    s=re.sub(r'</?(?!b>|/b>|br|small|/small|sup)[a-z][^>]*>','',s)
    return s.strip()
def split_long(text,target):
    if wc(text)<=target*1.4: return [text]
    sents=re.split(r'(?<=[.:;?!])\s+',text); out=[];cur=''
    for s in sents:
        if cur and wc(cur)+wc(s)>target*0.9: out.append(cur); cur=s
        else: cur=(cur+' '+s).strip()
    if cur:
        if out and wc(cur)<target*0.25: out[-1]+=' '+cur
        else: out.append(cur)
    return out
def pack(atoms,target):
    # atom: dict(text, words, boundary: 0 none,1 seif,2 siman/maamar)
    sess=[];cur=[];w=0
    for a in atoms:
        if cur:
            b=a['boundary']
            if (w>=target) or (w+a['words']>target*1.25 and w>=target*0.6) or (b>=1 and w>=target*0.8) or (b>=2 and w>=target*0.45):
                sess.append(cur);cur=[];w=0
        cur.append(a);w+=a['words']
    if cur:
        if sess and w<target*0.3: sess[-1]+=cur
        else: sess.append(cur)
    return sess

def build_mb(mbp,sap):
    mbd=json.load(open(mbp))['text']; sa=json.load(open(sap))['text']; mb=mbd['']
    atoms=[]
    # הלימוד מתחיל מסימן א' (בלי הקדמת המחבר)
    for si,seifim in enumerate(sa):
        sn=si+1
        if sn==242:
            for i,p in enumerate(mbd['Introduction to the Laws of Shabbat']):
                atoms.append(dict(kind='intro',label='הקדמה להלכות שבת',siman=sn,seif=0,sk=0,text=clean(p),boundary=2 if i==0 else 0))
        sks=[x for x in mb[si]]
        def sknum(j,t):
            m=re.match(r'\s*\(([א-ת"\']+)\)',t)
            return gem(m.group(1)) if m else j+1
        sk_items=[(sknum(j,t),t) for j,t in enumerate(sks) if t and t.strip()]
        pos=0
        for ji,seif in enumerate(seifim):
            if not seif or not seif.strip(): continue
            labels=re.findall(r'data-commentator="?Mishnah Berurah"[^>]*?data-label="([^"]+)"',seif)
            txt=re.sub(r'<i data-commentator="?Mishnah Berurah"[^>]*?data-label="([^"]+)"[^>]*>\s*</i>',r'<sup class="mbref">(\1)</sup>',seif)
            first=not any(a['siman']==sn and a['kind']=='sa' for a in atoms[-50:])
            for k,part in enumerate(split_long(clean(txt),MB_T)):
                atoms.append(dict(kind='sa',siman=sn,seif=ji+1,sk=0,text=part,boundary=(2 if first and k==0 else (1 if k==0 else 0))))
            last = ji==len(seifim)-1
            maxl = max([gem(l) for l in labels],default=None)
            while pos<len(sk_items) and (last or (maxl is not None and sk_items[pos][0]<=maxl)):
                n,t=sk_items[pos]
                for part in split_long(clean(t),MB_T):
                    atoms.append(dict(kind='mb',siman=sn,seif=ji+1,sk=n,text=part,boundary=0))
                pos+=1
    for a in atoms: a['words']=wc(a['text'])
    return atoms

def build_kz(kp):
    # אטום = משפט. pen = כמה לא רצוי להתחיל יחידה חדשה לפניו
    t=json.load(open(kp))['text']; atoms=[]
    for mi,m in enumerate(t):
        for si,s in enumerate(m):
            if not s or not s.strip(): continue
            prev=''
            for k,part in enumerate(re.split(r'(?<=[.:;?!])\s+',clean(s))):
                if k==0:
                    head=re.sub('[\u0591-\u05c7]','',part)[:40]
                    pen=0 if si==0 or 'הכוזרי' in head else 0.15  # עדיף להתחיל בשאלת הכוזרי, לא בין שאלה לתשובה
                else: pen=0.3 if prev[-1] in '.?!' else 0.6
                atoms.append(dict(kind='kz',maamar=mi+1,seif=si+1,text=part,words=wc(part),pen=pen)); prev=part
    return atoms

# גבולות שחייבים להישמר: הקבוצה הקיימת עמדה כאן כשהחלוקה שונתה מ-10 ל-5 דקות
KZ_KEEP={(1,3)}

def pack_even(atoms,target):
    # חלוקה אופטימלית: יחידות באורך אחיד ככל האפשר, עם העדפה לשבירה בסוף סעיף ובלי לערבב מאמרים
    n=len(atoms); best=[0]+[float('inf')]*n; back=[0]*(n+1)
    for e in range(1,n+1):
        w=0
        for b in range(e-1,-1,-1):
            if atoms[b]['maamar']!=atoms[e-1]['maamar']: break
            if b<e-1 and (atoms[b+1]['maamar'],atoms[b+1]['seif']) in KZ_KEEP and atoms[b]['seif']!=atoms[b+1]['seif']: break
            w+=atoms[b]['words']
            if w>target*1.6 and b<e-1: break
            c=best[b]+3*((w-target)/target)**2+(atoms[b]['pen'] if b else 0)
            if c<best[e]: best[e]=c; back[e]=b
    sess=[]; e=n
    while e: sess.append(atoms[back[e]:e]); e=back[e]
    out=[]
    for c in reversed(sess):  # איחוד משפטים של אותו סעיף לפסקה אחת
        u=[]
        for a in c:
            if u and u[-1]['seif']==a['seif']: u[-1]['text']+=' '+a['text']; u[-1]['words']+=a['words']
            else: u.append(dict(a))
        out.append(u)
    return out

def mb_title(c):
    def loc(a):
        if a['kind']=='intro': return a['label']
        s=f"סימן {heb(a['siman'])} סעיף {heb(a['seif'])}"
        return s
    a,b=c[0],c[-1]
    if a['kind']=='intro' and b['kind']=='intro': return a['label']
    la,lb=loc(a),loc(b)
    if a['kind']!='intro' and b['kind']!='intro' and a['siman']==b['siman']:
        if a['seif']==b['seif']: return la
        return f"סימן {heb(a['siman'])} סעיפים {heb(a['seif'])}–{heb(b['seif'])}"
    return f"{la} – {lb}"
def kz_title(c):
    a,b=c[0],c[-1]
    if a['maamar']==b['maamar']:
        return f"מאמר {heb(a['maamar'])} סעיף {heb(a['seif'])}" if a['seif']==b['seif'] else f"מאמר {heb(a['maamar'])} סעיפים {heb(a['seif'])}–{heb(b['seif'])}"
    return f"מאמר {heb(a['maamar'])} סעיף {heb(a['seif'])} – מאמר {heb(b['maamar'])} סעיף {heb(b['seif'])}"

out=sys.argv[4]
# '-' במקום קובצי המשנה ברורה: לחלק רק את הכוזרי
mb=pack(build_mb(sys.argv[1],sys.argv[2]),MB_T) if sys.argv[1]!='-' else []
kz=pack_even(build_kz(sys.argv[3]),KZ_T)
def ser(sess,titlef,track):
    res=[]
    for i,c in enumerate(sess):
        blocks=[{k:v for k,v in a.items() if k not in ('boundary','words','label','pen')} for a in c]
        res.append(dict(track=track,seq=i+1,title=titlef(c),words=sum(a['words'] for a in c),blocks=blocks))
    return res
data={'mb':ser(mb,mb_title,'mb'),'kz':ser(kz,kz_title,'kz')}
data={k:v for k,v in data.items() if v}
# סעיף ארוך שנחלק לכמה יחידות: יחידה שכולה מתוכו מקבלת את מספר החלק
from collections import defaultdict
where=defaultdict(list)
for r in data['kz']:
    for b in r['blocks']: where[b['maamar'],b['seif']].append(r['seq'])
for r in data['kz']:
    b=r['blocks']; w=where[b[0]['maamar'],b[0]['seif']]
    if len(b)==1 and len(w)>1: r['title']+=f" (חלק {heb(w.index(r['seq'])+1)})"
json.dump(data,open(out,'w'),ensure_ascii=False)
import statistics
for k,v in data.items():
    w=[s['words'] for s in v]; print(k,len(v),'mean',int(statistics.mean(w)),'min',min(w),'max',max(w),'p10',sorted(w)[len(w)//10],'p90',sorted(w)[9*len(w)//10])
