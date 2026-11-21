"""Persistent fine-comparison memoization; policy and verdicts remain in matching.py."""
import copy
import hashlib
import json
from pathlib import Path
from .integrity import atomic_json,artifact_lock


def matcher_version():
    root=Path(__file__).resolve().parents[2]/'reverse_edit'
    paths=sorted(root.glob('*.py'))+[Path(__file__).with_name(name) for name in ('matching.py','matching_v2.py','asr_retrieval.py')]
    return hashlib.sha256(b''.join(p.name.encode()+p.read_bytes() for p in paths)).hexdigest()


def pair_key(short,source,context,version):
    return hashlib.sha256(json.dumps([version,context,short.to_dict(),source.to_dict()],sort_keys=True,allow_nan=False).encode()).hexdigest()


class AlignmentCache:
    def __init__(self,assets,context,source_versions=None):
        self.assets=assets;self.context=context;self.source_versions=source_versions or {};self.version=matcher_version()
        self.root=assets.root.parent/'matching_cache_v1';self.root.mkdir(exist_ok=True)
        self.hits=0;self.misses=0

    def __call__(self,compute,**kwargs):
        context={**self.context,'source_artifact_sha256':self.source_versions.get(kwargs['source'].asset_id)}
        if 'search_windows' in kwargs:context['search_windows']=kwargs['search_windows']
        key=pair_key(kwargs['short'],kwargs['source'],context,self.version)
        path=self.root/(key+'.json')
        with artifact_lock(self.assets.root,'pair-'+key):
            if path.is_file():
                try:
                    entry=json.loads(path.read_text())
                    if entry['key']==key:
                        result=self.assets.read(entry['artifact'])
                        self.hits+=1
                        return copy.deepcopy(result)
                except (ValueError,OSError,KeyError):pass
            result=compute(**kwargs)
            ref=self.assets.json(result,'source_pair_alignment_v1')
            atomic_json(path,{'schema_version':'source_pair_cache_v1','key':key,'artifact':ref})
            self.misses+=1
            return result
