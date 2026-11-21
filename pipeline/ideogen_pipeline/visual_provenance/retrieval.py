"""Bounded source index: signatures + existing ORB features, no duplicate frame files."""
from dataclasses import dataclass
import hashlib,json
from pathlib import Path
import cv2
import numpy as np
from ..run_evidence_manifest import digest,canonical_bytes
from ..reverse_edit.visual_alignment import describe_frame,FrameFeatures
from .fingerprint import views,distance
from .schema import VERSION,POLICY


@dataclass
class SourceIndex:
    identity:dict
    samples:list
    path:Path
    cache_hit:bool=False

    @property
    def index_id(self):return 'source_visual_index_'+digest(self.identity)[:24]
    @property
    def storage_bytes(self):return self.path.stat().st_size


def identity_for(source_id,source_hash,timestamps,source_version):
    return {'version':VERSION,'source_id':source_id,'source_sha256':source_hash,'timestamps_ms':sorted(timestamps),
            'source_version':source_version,'opencv':cv2.__version__,'descriptor':'existing_orb_900_512','fingerprint':'dct64_v1','decode_width':POLICY['decode_width']}


def load_index(identity,directory):
    path=Path(directory)/('source_visual_index_'+digest(identity)[:24]+'.npz')
    if not path.is_file():return None
    with np.load(path,allow_pickle=False) as packed:
        metadata=json.loads(str(packed['metadata']));samples=[]
        if metadata['identity']!=identity:raise ValueError('Index identity mismatch')
        for i,row in enumerate(metadata['samples']):
            n=int(packed['counts'][i]);samples.append({**row,'features':FrameFeatures(row['timestamp_ms'],packed['points'][i,:n].copy(),packed['descriptors'][i,:n].copy() if n else None)})
    return SourceIndex(identity,samples,path,True)


def build_index(source_id,source_hash,frames,directory,*,source_version):
    identity=identity_for(source_id,source_hash,frames,source_version);cached=load_index(identity,directory)
    if cached:return cached
    metadata=[];points=np.zeros((len(frames),900,2),np.float32);descriptors=np.zeros((len(frames),900,32),np.uint8);counts=[]
    for i,(t,frame) in enumerate(sorted(frames.items())):
        feature=describe_frame(frame,t);n=min(900,len(feature.points));counts.append(n);points[i,:n]=feature.points[:n]
        if feature.descriptors is not None:descriptors[i,:n]=feature.descriptors[:n]
        metadata.append({'timestamp_ms':t,'views':views(frame),'image_dimensions':[frame.shape[1],frame.shape[0]]})
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True);path=directory/('source_visual_index_'+digest(identity)[:24]+'.npz')
    # Exclusive publication; the NPZ owns descriptors, the input videos remain untouched.
    with path.open('xb') as stream:np.savez_compressed(stream,metadata=np.array(json.dumps({'identity':identity,'samples':metadata},sort_keys=True)),points=points,descriptors=descriptors,counts=np.array(counts,np.int32))
    result=load_index(identity,directory);result.cache_hit=False;return result


def source_time_prior(timestamp_ms,anchors):
    for a in anchors:
        if a.get('decision') in {'KEEP','MOVE'} and a.get('source_start_ms') is not None and a['final_start_ms']<=timestamp_ms<a['final_end_ms']:
            return round(a['source_start_ms']+(timestamp_ms-a['final_start_ms'])*(a['source_end_ms']-a['source_start_ms'])/max(1,a['final_end_ms']-a['final_start_ms']))
    return None


def candidates(index,expected_ms,*,use_prior):
    if index is None:return []
    if use_prior and expected_ms is None:return []
    return [r for r in index.samples if not use_prior or abs(r['timestamp_ms']-expected_ms)<=POLICY['source_radius_ms']]


def phash_rank(query,rows):
    return sorted([(min(distance(query,v) for v in row['views'].values()),row) for row in rows],key=lambda pair:(pair[0],pair[1]['timestamp_ms']))
