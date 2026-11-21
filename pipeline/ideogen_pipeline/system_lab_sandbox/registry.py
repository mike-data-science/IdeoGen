"""Repository-backed boundaries and proposals; registration never executes a model."""
from pathlib import Path
import hashlib
import json
import re
from .contracts import node_contract, implementation_registry, architecture_snapshot, architecture_diff

ROOT=Path(__file__).resolve().parents[3]
RESEARCH=['docs/research/source-notes/claude.txt','docs/research/source-notes/claudev2.md','docs/research/source-notes/gemini.txt','docs/research/source-notes/gemini_deep.txt','docs/research/source-notes/geminiv2.md','docs/research/source-notes/perplexity.md','docs/research/source-notes/perplexity2.md']
REASONS={
 'media':'Ingest/download/decode has external side effects; only saved inputs may be selected.',
 'asr':'Saved transcript contract exists; model execution/caching and stage context need a dedicated adapter.',
 'audio':'Saved features exist; model/DSP scheduling and caches are not isolated by this runner.',
 'scenes':'Shot evidence exists; decoder and stage context require a bounded adapter.',
 'text':'Text tracks combine OCR/style/speech inputs; no isolated installed replay adapter yet.',
 'motion':'Affine primitives exist, but frame extraction and detector context are not replay-adapted.',
 'layout':'Layout and temporal evidence contracts exist; production fusion is not replayed here.',
 'matching':'Source alignment spans multiple modalities; EXACT protection must stay outside experiments.',
 'identity':'Old regional provenance failed; E2 remains experimental and does not prove whole-region coverage.',
 'multimodal':'ReferenceDNA is composite; selecting a current implementation does not reconstruct historical execution.',
 'fusion':'Production temporal fusion has broader inputs than the small E2 interval substage exposed here.',
 'reverse':'KEEP/REMOVE/MOVE semantics are protected; no experimental write-through adapter.',
 'planning':'Planner may call reasoning models and must remain separate from Best Clip selection.',
 'timeline':'Canonical EditTimeline contract survives; caller/render side effects need an explicit adapter.',
 'render':'Renderer writes media and can launch external processes; not admitted to v1 replay.'}
UNSAFE={'media','matching','reverse','planning','render'}


def read(path): return json.loads(Path(path).read_text())

def proof(root,path):
    p=root/path
    return {'path':path,'sha256':hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None}


def research_matrix(root=ROOT):
    proposals=[
      ('SSCD','source_retrieval','Copy-specific image descriptor','RGB region → fixed embedding','Top-1/5 retrieval and verified precision/recall on source-group holdout','CPU/T4 sparse offline; VRAM UNKNOWN','RESEARCH_CANDIDATE','No weights installed/tested; freeze truth and checkpoint/license first.'),
      ('DINOv2','source_retrieval','Regional patch retrieval','RGB patches → descriptors','Crop-stratified recall at fixed false attribution','T4 batch; patch storage may dominate','RESEARCH_CANDIDATE','Reserve for crop failures the copy-specific baseline misses.'),
      ('CLIP','source_retrieval','Semantic asset retrieval','RGB/text → semantic embedding','Separate semantic retrieval benchmark','CPU/T4 cached model','IMPLEMENTED','Offline semantic adapter exists; semantic similarity is not copy identity.'),
      ('OpenCLIP','source_retrieval','Alternative semantic encoder','RGB/text → embedding','Semantic retrieval holdout','CPU/T4; UNKNOWN measured cost','RESEARCH_CANDIDATE','No current regional provenance evidence.'),
      ('FAISS','source_retrieval','Top-K vector search','Vectors/query → neighbor ids/scores','Recall/latency against exact matrix search','CPU flat index first','RESEARCH_CANDIDATE','Search infrastructure, not correspondence proof; tiny sets may need only matrix multiplication.'),
      ('TransNetV2','scenes','Shot transitions','Frames → cut probabilities','Boundary tolerance F1 on frozen shots','CPU/T4 low resolution','RESEARCH_CANDIDATE','Check installed stage evidence before adoption; not installed by this task.'),
      ('AutoShot','scenes','Shot boundaries','Frames → shot intervals','Boundary tolerance F1','T4 batch; measured cost UNKNOWN','RESEARCH_CANDIDATE','One shot baseline first; no new weights here.'),
      ('docTR','text','Text detection/recognition','Image → boxes/text','Text ownership/track agreement','CPU/GPU; UNKNOWN cost','RESEARCH_CANDIDATE','Existing OCR remains; no second OCR required now.'),
      ('YOLO','sports_detection','Player/ball proposals','Frames → class boxes','Player/ball AP plus tracking errors','T4 sparse/batch','RESEARCH_CANDIDATE','Generic weights do not prove ball/player identity or editorial layout.'),
      ('SigLIP','source_retrieval','Semantic visual features','RGB/text → embedding','Retrieval holdout at controlled false matches','T4 batch','RESEARCH_CANDIDATE','Not copy-specific; do not add another encoder before one bounded benchmark.'),
      ('Chromaprint','audio','Repeated audio fingerprints','Audio → fingerprint','Source-offset precision on negative pairs','CPU','RESEARCH_CANDIDATE','Does not prove visual origin; existing audio/source alignment is protected.'),
      ('PDQ','source_retrieval','Perceptual image hash','Frame → compact fingerprint','Near-copy recall/false-match controls','CPU; compact','RESEARCH_CANDIDATE','Whole-frame hashes have regional crop limitations.'),
      ('Demucs','audio','Stem separation','Audio → stems','Downstream event improvement vs runtime','GPU/batch','EXPERIMENTAL','Existing optional separation paths are not proof every run used them; expensive compared with cached evidence.'),
      ('Remotion','render','Programmatic video rendering','Timeline/components → media','Render equivalence/performance','CPU/GPU workload dependent','RESEARCH_CANDIDATE','Do not replace canonical EditTimeline/FFmpeg renderer.'),
      ('HyperFrames','render','Programmatic rendering proposal','Structured plan → render','Render parity and deployment cost','UNKNOWN','RESEARCH_CANDIDATE','Saved research is not an implemented IDEOGEN renderer.'),
      ('OpenTimelineIO','timeline','Timeline interchange','EditTimeline → interchange document','Round-trip operation equivalence','CPU','RESEARCH_CANDIDATE','Interchange adapter may help later; canonical contract stays.'),
      ('Supoclip','planning','Competitor architecture ideas','Architecture comparison, not executable adapter','No model benchmark applicable','NOT APPLICABLE','RESEARCH_CANDIDATE','Reference product is not an installed stage.'),
      ('audio embeddings','audio','Audio event/asset retrieval','Audio window → descriptor','SFX retrieval precision/timing','CPU/T4 batch','RESEARCH_CANDIDATE','Reuse recorded PANNs evidence first; no exact SFX truth yet.'),
      ('video embeddings','story','Long-context retrieval','Sampled clip → temporal features','Source-group semantic retrieval','T4 batch; storage UNKNOWN','RESEARCH_CANDIDATE','Long-form blueprint; dense encoders are premature.'),
      ('ORB','source_retrieval','Local visual candidates','Frame/region → binary keypoints/descriptors','E2 retrieval vs v2 truth','CPU','EXPERIMENTAL','Installed E2 baseline; partial matches do not prove all selected pixels.'),
      ('RANSAC','geometric_verification','Geometric consistency','Matched points → affine/inlier evidence','Verified precision/recall and spatial support','CPU','EXPERIMENTAL','Geometric agreement is correspondence evidence, not semantic provenance or full coverage.')]
    result=[]
    for name,node,purpose,contract,benchmark,cost,status,why in proposals:
        refs=[]
        for file in RESEARCH:
            p=root/file
            if not p.is_file():continue
            for line_no,line in enumerate(p.read_text(errors='replace').splitlines(),1):
                if re.search(re.escape(name),line,re.I):
                    refs.append({'path':file,'line':line_no,'sha256':proof(root,file)['sha256']});break
        paths={'CLIP':'pipeline/ideogen_pipeline/reverse_edit/visual_embeddings.py','ORB':'pipeline/ideogen_pipeline/visual_provenance/retrieval.py','RANSAC':'pipeline/ideogen_pipeline/visual_provenance/local_verify.py','Demucs':'pipeline/ideogen_pipeline/reverse_edit/vocals.py'}
        if name in paths:refs.append(proof(root,paths[name]))
        result.append({'id':name.lower().replace(' ','_'),'name':name,'node':node,'purpose':purpose,'input_output_contract':contract,'benchmark':benchmark,'compute':cost,'status':status,'availability':'NOT_INSTALLED' if name=='SSCD' else 'AVAILABLE' if name in {'CLIP','ORB','RANSAC'} else 'UNKNOWN','benchmark_status':'RECORDED' if name in {'ORB','RANSAC'} else 'NOT_TESTED','why_not_now':why,'evidence':refs,'evidence_kind':'REPOSITORY_IMPLEMENTATION_AND_SAVED_RESEARCH' if name in paths else 'SAVED_RESEARCH_PROPOSAL','cannot_prove':'Retrieval/similarity alone cannot establish pixel provenance.' if node=='source_retrieval' else why})
    return result


def catalog(root=ROOT):
    source=read(root/'app/src/generated/systemLabRegistry.json');nodes=[];impl=[]
    for n in source['nodes']:
        if n['id'] not in REASONS:continue
        files=[e['path'] for e in n['implementation_files']]
        iid=n['id']+'_registered_current'
        nodes.append(node_contract({'id':n['id'],'name':n['name'],'category':n['category'],'input_contract':n['inputs'],'output_contract':n['outputs'],'implementation_id':iid,'implementation_version':n['version'],'determinism':'MIXED_OR_UNKNOWN','required_artifacts':n['inputs'],'optional_artifacts':[], 'compute_requirements':{'cpu':'UNKNOWN','gpu':'UNKNOWN','vram':None,'network':'UNKNOWN'},'supports_cached_input':True,'side_effect_policy':'EXPERIMENT_ROOT_ONLY','evaluation_contract':{'motion':['event_agreement','timestamp_deviation_ms','transform_consistency','false_positive_rate','runtime_ms'],'text':['track_agreement','bbox_iou','role_agreement','coverage','false_positive_rate','runtime_ms'],'audio':['event_timing_agreement','music_coverage','accent_precision','runtime_ms']}.get(n['id'],['runtime_ms']),'visualization_contract':{'kind':'EXISTING_RECORDED_EVIDENCE','system_lab_node':n['id']},'readiness':'NOT_SAFE_YET' if n['id'] in UNSAFE else 'NEEDS_ADAPTER','reason':REASONS[n['id']],'implementation_files':[proof(root,p) for p in files]}))
        impl.append({'id':iid,'node':n['id'],'name':n['name']+' · repository implementation','tools':n['technologies'],'status':'FAILED' if n['status']=='FAILED' else 'EXPERIMENTAL' if n['status'] in {'EXPERIMENTAL','RESEARCH'} else 'IMPLEMENTED','availability':'AVAILABLE' if files else 'UNKNOWN','benchmark_status':'NOT_TESTED','executable':False,'version':n['version'],'files':[proof(root,p) for p in files],'not_replayable_reason':REASONS[n['id']]})
    for id,name,inp,out,file,metrics in [
      ('provenance_temporal','Provenance interval fusion',['E2 regional events','saved child cuts'],['visual intervals'],'pipeline/ideogen_pipeline/visual_provenance/temporal.py',['output_agreement','interval_count','runtime_ms']),
      ('provenance_evaluator','Provenance truth evaluator',['v2 review snapshot','E2 saved predictions'],['independent evaluation metrics'],'pipeline/ideogen_pipeline/regional_ground_truth/evaluation.py',['output_agreement','precision','recall','abstention','runtime_ms']),
      ('source_retrieval','Source visual retrieval',['normalized edited region','bounded source index'],['candidate source windows'],'pipeline/ideogen_pipeline/visual_provenance/retrieval.py',['top_1_recall','top_5_recall','precision','recall','abstention','runtime_ms','vram']),
      ('geometric_verification','Local geometric verification',['candidate frames','keypoint matches'],['inliers','affine transform','spatial support'],'pipeline/ideogen_pipeline/visual_provenance/local_verify.py',['precision','recall','runtime_ms'])]:
        ready=id.startswith('provenance_');iid=id+'_v1'
        nodes.append(node_contract({'id':id,'name':name,'category':'experiment','input_contract':inp,'output_contract':out,'implementation_id':iid,'implementation_version':proof(root,file)['sha256'],'determinism':'DETERMINISTIC' if ready else 'SEE_FROZEN_E2_POLICY','required_artifacts':inp,'optional_artifacts':[],'compute_requirements':{'cpu':True,'gpu':False,'vram':0 if ready else None,'network':False},'supports_cached_input':True,'side_effect_policy':'EXPERIMENT_ROOT_ONLY','evaluation_contract':metrics,'visualization_contract':{'kind':'INTERVAL_COMPARISON' if id=='provenance_temporal' else 'METRICS_AND_RECORDED_FRAME','system_lab_node':'fusion' if ready else 'matching'},'readiness':'SANDBOX_READY' if ready else 'NEEDS_ADAPTER','reason':'Closed deterministic JSON replay; no inference.' if ready else 'Frozen experimental primitive; inference is not admitted to v1 runner.','implementation_files':[proof(root,file)]}))
        impl.append({'id':iid,'node':id,'name':{'source_retrieval':'pHash / ORB retrieval · E2 frozen baseline','geometric_verification':'ORB / RANSAC · E2 verifier'}.get(id,name+' · frozen baseline'),'status':'EXPERIMENTAL','availability':'AVAILABLE','benchmark_status':'RECORDED','executable':ready,'version':proof(root,file)['sha256'],'files':[proof(root,file)],'not_replayable_reason':None if ready else 'No bounded media execution adapter in v1.'})
    impl.append({'id':'sscd_faiss_v1','node':'source_retrieval','name':'SSCD + FAISS · contract only','status':'RESEARCH_CANDIDATE','availability':'NOT_INSTALLED','benchmark_status':'NOT_TESTED','executable':False,'version':'contract_v1','files':[],'dependencies':['SSCD pinned checkpoint (not installed)','FAISS vector index (not benchmarked)'],'not_replayable_reason':'Weights/index adapter not installed or tested; preparation only.','adapter_contract':{'input':'normalized RGB edited region','output':'fixed embedding; dimension/checkpoint identity must be pinned before execution','downstream':['FAISS top-K source windows','existing ORB/RANSAC verification'],'network':False}})
    implementation_registry(impl)
    ids={n['id'] for n in nodes}
    edges=[{'source':e['source'],'target':e['target'],'edge_type':'architectural_dependency','basis':'System Lab registry; not an execution claim'} for e in source['edges'] if e['source'] in ids and e['target'] in ids]
    edges += [{'source':'source_retrieval','target':'geometric_verification','edge_type':'data_flow','basis':'Frozen E2 retrieve/verify boundary'},{'source':'geometric_verification','target':'provenance_temporal','edge_type':'evidence_flow','basis':'Frozen E2 events to interval fusion'},{'source':'provenance_temporal','target':'provenance_evaluator','edge_type':'artifact_dependency','basis':'Saved interval predictions may be evaluated, never become truth'}]
    current=architecture_snapshot(nodes,impl,edges);assign={**current['assignments'],'source_retrieval':'sscd_faiss_v1'}
    candidate=architecture_snapshot(nodes,impl,edges,assign)
    refs=read(root/'artifacts/regional_visual_provenance_v1/benchmark_manifest.json')['references']
    runs=read(root/'app/public/system-lab-v2/catalog.json')['runs'];titles={r['id']:r['title'] for r in runs}
    truth_version=read(root/'data/experiments/regional_visual_ground_truth_v1/ground_truth_manifest.json')['benchmark_version']
    datasets=[{'id':'e2_all','name':'Frozen E2 · all 40 regions','kind':'FROZEN_BENCHMARK','reference_ids':sorted(refs),'truth_version':truth_version}]+[{'id':key,'name':titles.get(key,key),'kind':'RECORDED_REFERENCE','reference_ids':[key],'truth_version':truth_version} for key in sorted(refs)]
    return {'schema_version':'SystemLabSandboxCatalogV1','nodes':nodes,'implementations':impl,'datasets':datasets,'research_candidates':research_matrix(root),'architecture_snapshot':current,'candidate_snapshot':candidate,'architecture_diff':architecture_diff(current,candidate),'blueprints':[
      {'id':'sports','name':'Sports intelligence','status':'RESEARCH_BLUEPRINT','implemented':False,'branches':['player detection','ball detection','tracking','scoreboard OCR','action recognition','replay detection','highlight segmentation','camera/event detection'],'candidate_tools':['YOLO'],'contracts':'frames → detections/tracks/events; independent truth required','evidence':['docs/research/source-notes/claude.txt','docs/research/source-notes/perplexity.md']},
      {'id':'long_form','name':'Long-form intelligence','status':'RESEARCH_BLUEPRINT','implemented':False,'branches':['hierarchical temporal context','story memory','topic segments','chapters','semantic retrieval','multi-hour context'],'candidate_tools':['video embeddings'],'contracts':'timestamped evidence → hierarchical semantic views; never overwrite raw evidence','evidence':['docs/research/source-notes/gemini_deep.txt','docs/research/source-notes/perplexity.md']}], 'execution_policy':'CPU closed replay allowlist; Linux Landlock + seccomp required. No production promotion.'}
