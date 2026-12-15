"""Offline route inventory: no app imports, connections, source activation or workers."""
import ast
from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from ops.sports_activation_policy import rules

ROOT=Path(__file__).resolve().parents[1]


def source_routes():
    result=set()
    for path in (ROOT/'app/api/v1').glob('*.py'):
        tree=ast.parse(path.read_text(encoding='utf-8'));prefix=''
        for node in ast.walk(tree):
            if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='APIRouter':
                prefix=next((ast.literal_eval(k.value) for k in node.keywords if k.arg=='prefix'),'')
        for node in ast.walk(tree):
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                for item in node.decorator_list:
                    if isinstance(item,ast.Call) and isinstance(item.func,ast.Attribute) and isinstance(item.func.value,ast.Name) and item.func.value.id=='router' and item.func.attr in ('get','post','put','patch','delete'):
                        result.add((item.func.attr.upper(),prefix+ast.literal_eval(item.args[0])))
    return result


def main():
    actual=source_routes();proposed=rules()
    if actual!=set(proposed):
        raise RuntimeError('Route coverage mismatch: '+repr(dict(unclassified=sorted(actual-set(proposed)),stale=sorted(set(proposed)-actual))))
    files=sorted((ROOT/'app/api/v1').glob('*.py'))
    report=dict(status='REVIEW_ONLY_NOT_WIRED',routes=len(actual),
        capabilities=dict(Counter(r.capability for r in proposed.values())),
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
        rules=[dict(method=method,path=path,**asdict(rule)) for (method,path),rule in sorted(proposed.items())],
        database_connections=0,worker_started=False,activation=False)
    (ROOT/'docs/sports-route-review.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('rules','source_sha256')}))


if __name__=='__main__':main()
