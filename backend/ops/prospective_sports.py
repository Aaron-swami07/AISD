"""Exact review-only operational source overlay; fresh test processes only."""
from contextlib import contextmanager
import hashlib
import json
import sys
from ops.prospective_inspection import Overlay
from ops.prepare_sports_patch import ROOT,proposed_sources


def verified_sources():
    sources=proposed_sources()
    manifest=json.loads((ROOT/'ops/sports-activation.manifest.json').read_text())
    patch=(ROOT/'ops/sports-activation.review.patch').read_text(encoding='utf-8')
    if manifest['status']!='REVIEW_ONLY_NOT_APPLIED' or set(sources)!=set(manifest['changes']):raise RuntimeError('Sports review manifest mismatch.')
    if hashlib.sha256(patch.encode()).hexdigest()!=manifest['patch_sha256']:raise RuntimeError('Sports patch drift.')
    for name,value in sources.items():
        path=ROOT/name;entry=manifest['changes'][name]
        before=hashlib.sha256(path.read_text(encoding='utf-8').encode()).hexdigest() if path.exists() else None
        if before!=entry['current_sha256'] or hashlib.sha256(value.encode()).hexdigest()!=entry['proposed_sha256']:
            raise RuntimeError('Reviewed sports sources drifted.')
    return sources


@contextmanager
def load_overlay():
    overlay=Overlay(verified_sources())
    if any(name in sys.modules for name in overlay.sources):raise RuntimeError('Fresh sports acceptance process required.')
    sys.meta_path.insert(0,overlay)
    try:yield
    finally:sys.meta_path.remove(overlay)
