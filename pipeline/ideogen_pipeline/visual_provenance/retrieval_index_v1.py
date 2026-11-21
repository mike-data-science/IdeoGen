"""Exact NumPy index over supplied vectors. Synthetic tests only in this task; no encoder."""
import json
import hashlib
from pathlib import Path
import numpy as np
from .retrieval_benchmark_v1 import digest


class NumpyVisualRetrievalIndex:
    def __init__(self,representation):
        if not isinstance(representation,str) or not representation:raise ValueError('Representation identity required')
        self.representation=representation;self.ids=[];self.vectors=None;self.sealed=False

    def build_index(self,frame_ids,vectors):
        if self.ids or self.sealed:raise ValueError('Index already built')
        vectors=np.asarray(vectors,dtype=np.float64)
        if vectors.ndim!=2 or len(frame_ids)!=len(vectors) or not len(vectors):raise ValueError('Nonempty ID/vector rows required')
        for key,value in zip(frame_ids,vectors):self.add(key,value)
        return self

    def add(self,frame_id,vector):
        if self.sealed:raise ValueError('Loaded/saved indexes are immutable')
        if not isinstance(frame_id,str) or not frame_id or frame_id in self.ids:raise ValueError('Unique frame ID required')
        value=self._vector(vector)
        if self.vectors is not None and value.shape[0]!=self.vectors.shape[1]:raise ValueError('Vector dimensions differ')
        self.ids.append(frame_id);self.vectors=value[None,:] if self.vectors is None else np.vstack([self.vectors,value])

    @staticmethod
    def _vector(vector):
        v=np.asarray(vector,dtype=np.float64)
        if v.ndim!=1 or not len(v) or not np.isfinite(v).all() or not np.any(v):raise ValueError('Finite nonzero vector required')
        v=v/np.max(np.abs(v))
        return v/np.linalg.norm(v)

    def query(self,vector,top_k=10):
        if self.vectors is None:raise ValueError('Build/load index first')
        if isinstance(top_k,bool) or not isinstance(top_k,int) or top_k<1:raise ValueError('Positive top-K required')
        v=self._vector(vector)
        if v.shape[0]!=self.vectors.shape[1]:raise ValueError('Query dimensions differ')
        scores=self.vectors@v
        order=sorted(range(len(scores)),key=lambda i:(-float(scores[i]),self.ids[i]))[:top_k]
        return [{'frame_id':self.ids[i],'score':float(scores[i]),'rank':rank+1,'preverification_status':'NOT_VERIFIED'} for rank,i in enumerate(order)]

    def metadata(self):
        return {'backend':'NUMPY_EXACT','representation':self.representation,'ids':self.ids,'metric':'cosine','dimension':self.vectors.shape[1] if self.vectors is not None else None,
                'count':len(self.ids),'vector_bytes':self.vectors.nbytes if self.vectors is not None else 0,'faiss_used':False,
                'vectors_sha256':hashlib.sha256(self.vectors.tobytes()).hexdigest() if self.vectors is not None else None}

    def save(self,path):
        if self.vectors is None:raise ValueError('Empty index')
        metadata=self.metadata();metadata['metadata_sha256']=digest(metadata)
        with Path(path).open('xb') as stream:np.savez_compressed(stream,vectors=self.vectors,metadata=np.array(json.dumps(metadata)))
        self.sealed=True

    @classmethod
    def load(cls,path):
        with np.load(path,allow_pickle=False) as packed:
            metadata=json.loads(str(packed['metadata']));expected=metadata.pop('metadata_sha256')
            if digest(metadata)!=expected:raise ValueError('Index metadata hash mismatch')
            obj=cls(metadata['representation']);obj.vectors=packed['vectors'].copy();obj.ids=metadata['ids']
        if obj.vectors.ndim!=2 or not np.isfinite(obj.vectors).all() or len(obj.ids)!=len(obj.vectors) or len(set(obj.ids))!=len(obj.ids):raise ValueError('Corrupt index rows')
        if obj.metadata()!=metadata:raise ValueError('Index vector hash/metadata mismatch')
        obj.sealed=True;return obj
