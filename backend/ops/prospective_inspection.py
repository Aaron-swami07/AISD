"""Test-process-only exact source overlay; never applies the review patch.

The guarded runner verifies the manifest first and blocks application connections
before installing this finder. Only seven prospective modules are redirected;
all other project modules load unchanged from the real backend source tree.
"""
from contextlib import contextmanager
import hashlib
import importlib.abc
import importlib.util
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]


def verified_sources():
    from ops.prepare_inspection_patch import proposed_sources
    result=proposed_sources()
    manifest=json.loads((ROOT/'ops/inspection-activation.manifest.json').read_text(encoding='utf-8'))
    if manifest['status']!='REVIEW_ONLY_NOT_APPLIED' or set(result)!=set(manifest['changes']):
        raise RuntimeError('Prospective manifest mismatch.')
    patch=(ROOT/'ops/inspection-activation.review.patch').read_text(encoding='utf-8')
    if hashlib.sha256(patch.encode()).hexdigest()!=manifest.get('patch_sha256'):
        raise RuntimeError('Review patch content differs from its manifest.')
    for name,source in result.items():
        entry=manifest['changes'][name];path=ROOT/name
        actual=hashlib.sha256(path.read_text(encoding='utf-8').encode()).hexdigest() if path.exists() else None
        if actual!=entry['current_sha256'] or hashlib.sha256(source.encode()).hexdigest()!=entry['proposed_sha256']:
            raise RuntimeError('Source drift; do not test a different patch.')
    return result


class Overlay(importlib.abc.MetaPathFinder,importlib.abc.Loader):
    def __init__(self,sources):self.sources={name[:-3].replace('/','.'):source for name,source in sources.items()}
    def find_spec(self,fullname,path=None,target=None):
        if fullname in self.sources:return importlib.util.spec_from_loader(fullname,self)
    def create_module(self,spec):return None
    def exec_module(self,module):
        module.__file__=str(ROOT/(module.__name__.replace('.','/')+'.py'))
        exec(compile(self.sources[module.__name__],'<prospective:'+module.__name__+'>','exec'),module.__dict__)


@contextmanager
def load_overlay():
    overlay=Overlay(verified_sources())
    # Never attempt unsafe partial reload of services holding cached class refs.
    if any(name in sys.modules for name in overlay.sources):
        raise RuntimeError('Run prospective acceptance in a fresh Python process.')
    sys.meta_path.insert(0,overlay)
    try:yield
    finally:sys.meta_path.remove(overlay)
