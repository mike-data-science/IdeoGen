"""Optional sparse embeddings using the already installed CLIP model, strictly offline."""
from pathlib import Path
import time
import numpy as np
from .. import config
from ..source_analysis.visual import CLIP_MODEL_ID


def model_version():
    from importlib.metadata import version
    root=config.models_dir()/'hf'/('models--'+CLIP_MODEL_ID.replace('/','--'))
    revision=root/'refs/main'
    return {'model':CLIP_MODEL_ID,'revision':revision.read_text().strip() if revision.is_file() else 'LOCAL_UNKNOWN',
            'transformers':version('transformers'),'sampling_version':'sparse-eight-v1'}


def embed_sparse(media,*,frames=(),duration_ms):
    started=time.perf_counter()
    import torch
    from transformers import CLIPModel,CLIPProcessor
    from PIL import Image
    cached=config.models_dir()/'hf'
    try:
        processor=CLIPProcessor.from_pretrained(CLIP_MODEL_ID,cache_dir=cached,local_files_only=True,use_fast=False)
        model=CLIPModel.from_pretrained(CLIP_MODEL_ID,cache_dir=cached,local_files_only=True).to('cpu').eval()
    except (OSError,ValueError):return {'status':'NOT_AVAILABLE','model':CLIP_MODEL_ID,'reason':'Compatible local model missing; no download attempted','vectors':[],'runtime_ms':(time.perf_counter()-started)*1000}
    if not len(frames):
        from .visual_grammar import sample_frames
        frames,step=sample_frames(media,duration_ms)
    else:step=duration_ms/len(frames)
    indices=sorted(set(round(v) for v in np.linspace(0,len(frames)-1,min(8,len(frames)))))
    images=[Image.fromarray(frames[i][:,:,::-1]) for i in indices]
    prompts=['a podcast interview with a speaker and a microphone','a screen recording of a software interface',
             'a photograph of a product','a graphic title card with large text','sports action footage']
    previous_threads=torch.get_num_threads();torch.set_num_threads(min(2,previous_threads))
    try:
        batch=processor(images=images,text=prompts,padding=True,return_tensors='pt')
        with torch.inference_mode():
            output=model(**batch);vectors=output.image_embeds.cpu().numpy();scores=output.logits_per_image.softmax(-1).cpu().numpy()
    finally:torch.set_num_threads(previous_threads)
    observations=[]
    for i,index in enumerate(indices):
        rank=np.argsort(scores[i])[::-1];confidence=float(scores[i][rank[0]])
        observations.append({'timestamp_ms':round(index*step),'concept_candidate':prompts[int(rank[0])],
            'relative_prompt_score':round(confidence,4),'warning':'Prompt-relative similarity, not calibrated probability or source provenance'})
    return {'schema_version':'visual_semantic_embeddings_v1','status':'AVAILABLE','model':CLIP_MODEL_ID,'model_version':model_version(),'device':'cpu','sample_count':len(indices),
            'timestamp_ms':[round(i*step) for i in indices],'vectors':vectors.tolist(),'observations':observations,
            'adjacent_cosine_similarity':[round(float(vectors[i]@vectors[i-1]),5) for i in range(1,len(vectors))],
            'runtime_ms':(time.perf_counter()-started)*1000,'downloads':0,'model_calls':1,'purpose':'similarity/retrieval support, not VLM reasoning'}
