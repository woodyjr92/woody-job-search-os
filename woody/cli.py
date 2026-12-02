import argparse,json
from pathlib import Path
from .core import Store,Policy
from .workflow import run

def main():
    p=argparse.ArgumentParser(description='WOODY local workflow; no auto-apply or external messaging')
    p.add_argument('--db',default='output/state.sqlite'); sub=p.add_subparsers(dest='cmd',required=True)
    r=sub.add_parser('run'); r.add_argument('--input',default='examples/demo.json'); r.add_argument('--output',default='output'); r.add_argument('--model',help='Opt-in remote model; sends approved evidence externally, requires authorization'); r.add_argument('--live',action='store_true',help='Explicitly leave one-job pilot only after local validation')
    sub.add_parser('status'); a=sub.add_parser('approve'); a.add_argument('key')
    args=p.parse_args(); Path(args.db).parent.mkdir(parents=True,exist_ok=True); store=Store(args.db)
    if args.cmd=='run':
        payload=json.loads(Path(args.input).read_text()); options={}
        if args.model:
            from openai import OpenAI
            from .providers import ModelSelector,ModelReviewer
            client=OpenAI(timeout=30,max_retries=1); options={'selector':ModelSelector(client,args.model),'critic':ModelReviewer(client,args.model)}
        result=run(payload['jobs'],payload['evidence'],payload['profile'],store,args.output,Policy(pilot=not args.live),**options); print(json.dumps(result,indent=2))
    elif args.cmd=='approve':store.approve(args.key);print('Human review recorded; no external action taken.')
    else: print(json.dumps(store.records(),indent=2))
if __name__=='__main__':main()
