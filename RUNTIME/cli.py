import argparse
import json
from .engine import run

def main():
    p=argparse.ArgumentParser(description='Offline synthetic AI-QC MVP')
    p.add_argument('--root',default='.')
    p.add_argument('--brief',required=True)
    p.add_argument('--trigger',action='append')
    p.add_argument('--output',required=True)
    p.add_argument('--max-calls',type=int,default=36)
    a=p.parse_args()
    result=run(a.root,a.brief,a.trigger,a.output,a.max_calls)
    print(json.dumps(result,indent=2))
    return 0 if result.get('synthetic_gate') in ('PASS','PASS WITH NOTES') and result['release_status']!='BLOCKED' else 2

if __name__=='__main__':
    raise SystemExit(main())
