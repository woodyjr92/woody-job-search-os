"""Stateful staged workflow. Jobs and evidence are input records; source verification is explicit."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
from .core import Policy,fit,gate,review,select_evidence,canonical,identity
from .publisher import render

def run(jobs,evidence,profile,store,output,policy=Policy(),selector=select_evidence,critic=None):
    result=[]; seen_ids=set(); seen_urls=set()
    for job in sorted(jobs,key=fit,reverse=True):
        i=identity(job); u=canonical(job['url'])
        if i in seen_ids or u in seen_urls:continue
        seen_ids.add(i); seen_urls.add(u)
        blockers=gate(job,policy)
        if fit(job)<policy.fit_min: blockers.append('fit below threshold')
        if blockers: result.append({'title':job['title'],'state':'Ineligible','blockers':blockers});continue
        key,claimed,state=store.claim(job,policy)
        if not claimed:result.append({'key':key,'state':state,'reused_or_skipped':True});continue
        try:
            ids=selector(job,evidence); qa=None
            for revision in range(policy.max_revisions+1):
                store.event(key,'QA Review',f'Attempt {revision+1}')
                qa=review(job,evidence,ids)
                if not qa['evidence_gate']:
                    store.event(key,'Blocked','Evidence gate failed',qa);break
                with TemporaryDirectory() as tmp:
                    artifacts=render(profile,[e for e in evidence if e['id'] in ids],Path(tmp))
                    qa=review(job,evidence,ids,doc_check=artifacts['text_parity'])
                    if critic is not None:
                        qa['model_review']=critic(job,evidence,ids)
                    if qa['score']>=policy.qa_min and qa.get('model_review',{}).get('pass',True):
                        final=Path(output)/key; final.mkdir(parents=True,exist_ok=False)
                        for k in ('word','pdf'):
                            f=Path(artifacts[k]); shutil.copy2(f,final/f.name); artifacts[k]=str(final/f.name)
                        store.event(key,'Awaiting Human Review','Validated files; visual and factual human review still required',qa,artifacts);break
                if revision==policy.max_revisions:store.event(key,'Needs Input','Quality threshold not met',qa);break
                store.event(key,'Revising','Re-select evidence; no generated facts',qa); ids=selector(job,evidence)
            result.append({'key':key,'title':job['title'],'qa':qa,'state':store.db.execute('SELECT state FROM jobs WHERE key=?',(key,)).fetchone()[0]})
        except Exception as exc:
            store.event(key,'Blocked',str(exc)[:500]);result.append({'key':key,'state':'Blocked','reason':str(exc)[:500]})
    return result
