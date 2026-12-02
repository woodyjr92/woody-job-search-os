"""Deterministic workflow core. Model output may select evidence IDs, not invent facts."""
from dataclasses import dataclass, asdict
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
import hashlib, json, sqlite3

@dataclass(frozen=True)
class Policy:
    fit_min: int = 75
    qa_min: int = 90
    max_per_day: int = 5
    max_revisions: int = 2
    base_min: int = 120000
    hourly_min: int = 65
    timezone: str = 'America/New_York'
    pilot: bool = True

WEIGHTS = {'role':25,'technical':25,'customer':20,'enterprise':15,'geography':10,'pay':5}
QA_WEIGHTS = {'evidence':25,'alignment':25,'achievements':20,'ats':15,'writing':10,'format':5}
TERMINAL = {'applied','follow up','interview','offer','rejected','withdrawn','closed','do not apply'}

def canonical(url):
    p=urlsplit(url); q=[(k,v) for k,v in parse_qsl(p.query) if not k.lower().startswith('utm_') and k.lower() not in {'gh_src','ref','source'}]
    return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path.rstrip('/'),urlencode(sorted(q)),''))

def norm(s): return ' '.join(s.casefold().split())
def identity(job):
    return (norm(job['company']), norm(job.get('requisition') or job['title']))
def fingerprint(job):
    payload=json.dumps({k:job.get(k) for k in ('description','requirements','preferred','title','requisition')},sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]

def gate(job, policy):
    failures=[]
    if not job.get('verified_open'): failures.append('posting not verified open')
    if not job.get('location_eligible'): failures.append('location eligibility not confirmed')
    if job.get('hard_blockers'): failures.extend(job['hard_blockers'])
    if norm(job.get('status','new')) in TERMINAL: failures.append('already applied or excluded')
    kind=job.get('comp_kind'); amount=job.get('guaranteed_pay')
    if kind not in {'base','w2_hourly'} or not isinstance(amount,(int,float)) or isinstance(amount,bool): failures.append('guaranteed pay not verified')
    elif amount < (policy.base_min if kind=='base' else policy.hourly_min): failures.append('below compensation floor')
    return failures

def fit(job):
    parts=job['fit_parts']
    if set(parts)!=set(WEIGHTS) or any(type(parts[k]) is not int or not 0<=parts[k]<=WEIGHTS[k] for k in WEIGHTS): raise ValueError('Invalid fit breakdown')
    return sum(parts.values())

def select_evidence(job, evidence):
    tags={norm(x) for x in job.get('requirements',[])+job.get('preferred',[])}
    allowed=[e for e in evidence if e.get('approved') is True and e.get('external_ok') is True and e.get('source') and tags.intersection(map(norm,e['tags']))]
    return [e['id'] for e in sorted(allowed,key=lambda e:(-len(tags.intersection(map(norm,e['tags']))),e['id']))]

def review(job,evidence,ids,doc_check=None):
    """Conservative structural rubric. Not an employer ATS prediction or independent LLM assessment."""
    byid={e['id']:e for e in evidence}; failures=[]; rows=[]
    if len(set(ids))!=len(ids): failures.append('duplicate evidence')
    for k in ids:
        e=byid.get(k)
        if not e or e.get('approved') is not True or e.get('external_ok') is not True or not e.get('source'):
            failures.append('unsupported or restricted evidence: '+k); continue
        rows.append(e)
    if not rows: failures.append('no approved evidence selected')
    tags={norm(t) for e in rows for t in e['tags']}; required={norm(t) for t in job.get('requirements',[])}
    # Coverage is reported separately. Hard eligibility is controlled by verified job intake.
    missing=sorted(required-tags); alignment=round(25*len(required&tags)/max(1,len(required)))
    achievements=20 if len(rows)>=3 else 10 if rows else 0
    writing=10 if rows and all(12<=len(e['claim'])<=420 for e in rows) else 0
    parts={'evidence':25 if not failures else 0,'alignment':alignment,'achievements':achievements,'ats':15 if doc_check else 0,'writing':writing,'format':5 if doc_check else 0}
    return {'parts':parts,'score':sum(parts.values()),'evidence_gate':not failures,'failures':failures,'missing_requirements':missing,'document_checks_passed':bool(doc_check),'review_type':'deterministic evidence and structure checks; human review required'}

class Store:
    def __init__(self,path):
        self.db=sqlite3.connect(path); self.db.row_factory=sqlite3.Row
        self.db.executescript('''CREATE TABLE IF NOT EXISTS jobs (key TEXT PRIMARY KEY, identity TEXT NOT NULL, url TEXT NOT NULL, fingerprint TEXT NOT NULL, state TEXT NOT NULL, payload TEXT NOT NULL, day TEXT NOT NULL, qa TEXT, artifacts TEXT, approved INTEGER DEFAULT 0); CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, job_key TEXT NOT NULL, stage TEXT NOT NULL, note TEXT NOT NULL, ts TEXT NOT NULL); CREATE TABLE IF NOT EXISTS controls (key TEXT PRIMARY KEY, value TEXT NOT NULL);'''); self.db.commit()
    def claim(self,job,policy):
        day=datetime.now(ZoneInfo(policy.timezone)).date().isoformat(); ident=json.dumps(identity(job)); url=canonical(job['url']); fp=fingerprint(job); key=hashlib.sha256((ident+fp+'resume').encode()).hexdigest()[:24]
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            existing=self.db.execute('SELECT key,state FROM jobs WHERE (identity=? OR url=?) AND fingerprint=?',(ident,url,fp)).fetchone()
            if existing:return existing['key'],False,existing['state']
            count=self.db.execute('SELECT count(*) FROM jobs WHERE day=?',(day,)).fetchone()[0]
            limit=1 if policy.pilot else policy.max_per_day
            if count>=limit:return key,False,'daily cap reached'
            self.db.execute('INSERT INTO jobs(key,identity,url,fingerprint,state,payload,day) VALUES(?,?,?,?,?,?,?)',(key,ident,url,fp,'Drafting',json.dumps(job),day))
        self.event(key,'Drafting','Claimed unique job version'); return key,True,'Drafting'
    def event(self,key,stage,note,qa=None,artifacts=None):
        with self.db:
            self.db.execute('UPDATE jobs SET state=?,qa=COALESCE(?,qa),artifacts=COALESCE(?,artifacts) WHERE key=?',(stage,json.dumps(qa) if qa is not None else None,json.dumps(artifacts) if artifacts is not None else None,key))
            self.db.execute('INSERT INTO events(job_key,stage,note,ts) VALUES(?,?,?,?)',(key,stage,note,datetime.now(ZoneInfo('UTC')).isoformat()))
    def approve(self,key):
        with self.db:
            cur=self.db.execute("UPDATE jobs SET approved=1,state='Human Approved' WHERE key=? AND state='Awaiting Human Review'",(key,))
            if not cur.rowcount: raise ValueError('Only verified documents awaiting human review can be approved')
        # No email, application or other external action is implemented.
    def records(self):return [dict(r) for r in self.db.execute('SELECT * FROM jobs ORDER BY day,key')]
