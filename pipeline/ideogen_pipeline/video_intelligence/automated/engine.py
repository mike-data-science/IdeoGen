"""Resumable collection orchestration over existing acquisition, jobs and Dataset Factory."""
from __future__ import annotations
import copy
import hashlib
from ideogen_pipeline.file_locks import acquire_file_lock
import json
import logging
from pathlib import Path
import tempfile
import time
import os
import shutil
from ... import config
from ...dataset_factory.contracts import SourceRecord, ShortRecord, ArtifactRef
from ...dataset_factory.registry import DatasetRegistry, sha256_file
from ...reverse_edit.alignment import stable_id
from ...reverse_edit.signatures import AssetSignature
from ...video_intelligence.identity import bridge_id
from .assets import Assets
from .adapters import PublicPlatformAdapter, AdapterError
from .contracts import PROFILE, coverage
from .matching_v2 import source_match_v2 as source_match
from .asr_retrieval import TranscriptIndex
from .store import CollectionStore, now
from .scheduling import choose_stage

logger=logging.getLogger(__name__)

class CollectionEngine:
    def __init__(self, store, registry, adapter=None):
        self.store=store; self.registry=registry; self.assets=Assets(registry)
        self.adapter=adapter or PublicPlatformAdapter(store.path)
        self._coarse_cache={}
        self._matching_library=None
        self.work=registry.root/'analysis_work'; self.work.mkdir(parents=True,exist_ok=True)

    def _new_job(self,*args,**kwargs):
        from ...jobs import queue
        if self.store.path.resolve()!=config.db_path().resolve():
            raise ValueError('Analysis jobs must share the collection jobs DB; set IDEOGEN_HOME for an isolated runtime')
        return queue.create_job(*args,**kwargs)

    def discover(self, cid, *, refresh=False):
        collection=self.store.get(cid); found=[]; diagnostics=[]
        for input in collection['inputs']:
            try:
                selected_platform=collection['policy'].get('platform')
                host=input.get('platform') or next((p for p in ['youtube','instagram','tiktok'] if p in input['value']),None)
                if selected_platform and host!=selected_platform:continue
                rows=self.adapter.discover(input,refresh=refresh,max_items=collection['policy'].get('max_items'))
                since=collection['policy'].get('since')
                if since:
                    from datetime import datetime,timezone
                    def keep(row):
                        stamp=row.get('publish_time')
                        if isinstance(stamp,(int,float)):stamp=datetime.fromtimestamp(stamp,timezone.utc).strftime('%Y%m%d')
                        return not stamp or str(stamp)[:10].replace('-','')>=since.replace('-','')
                    rows=[r for r in rows if keep(r)]
                found.extend(rows)
                diagnostics.append({'input':input,'status':'SUPPORTED','discovered':len(rows),'created_at':now()})
            except AdapterError as error:
                if collection['status']=='RUNNING' and error.code in {'AUTH_REQUIRED','RATE_LIMITED','PLATFORM_BLOCKED'}:
                    from .acquisition import AcquisitionCoordinator
                    acq=AcquisitionCoordinator(self.store)
                    if host and any(w['connected'] and host+'_discovery' in w['capabilities'] for w in acq.workers(cid)):
                        acq.enqueue(cid,input=input)
                diagnostics.append({'input':input,'status':error.code,'message':str(error),'created_at':now()})
        existing={r['item_id']:r for r in self.store.items(cid)}
        maximum=collection['policy']['max_items']
        for row in found:
            if row['item_id'] in existing:
                previous=existing[row['item_id']]
                if previous['role']!=row['role']:
                    diagnostics.append({'status':'CONFLICT','message':'Same item requested as source and reference','item_id':row['item_id']})
                if previous.get('creator_id') and row.get('creator_id') and previous['creator_id']!=row['creator_id']:
                    diagnostics.append({'status':'CONFLICT','message':'Creator identity changed; old item preserved','item_id':row['item_id']})
                    continue
                if row.get('raw_metadata'):
                    previous.setdefault('metadata_snapshots',[]).append(previous['artifact_refs']['metadata'])
                    previous['artifact_refs']['metadata']=self.assets.json(row['raw_metadata'],'platform_metadata_v1')
                    for key in ['captured_at','engagement_snapshot','title','description','hashtags','publish_time','duration_s','dimensions','thumbnail','audio_metadata','content_class','classification_basis','creator_id','creator_handle','creator']:
                        if row.get(key) is not None:previous[key]=row[key]
                previous['discovery_provenance']+= [p for p in row['discovery_provenance'] if p not in previous['discovery_provenance']]
                self.store.save_item(cid,previous)
                continue
            if maximum is not None and len(existing)>=maximum:continue
            row['artifact_refs']['metadata']=self.assets.json(row.pop('raw_metadata'), 'platform_metadata_v1')
            cached=self.cached_item(row) or self.adapter.cached_item(row)
            if cached:
                row['cache']=cached
                for key in ['duration_s','dimensions']:
                    if row.get(key) is None and cached.get(key) is not None:row[key]=cached[key]
            existing[row['item_id']]=self.store.save_item(cid,row)
        self.store.update(cid,discovery=diagnostics,discovery_mode='public_metadata' if refresh else 'cached',
                          discovery_truncated=max(0,len({r['item_id'] for r in found})-maximum) if maximum is not None else 0)
        return self.store.report(cid)

    def cached_item(self,item):
        collection='sources' if item['role']=='source' else 'shorts'
        url_field='source_url' if item['role']=='source' else 'short_url'
        matches=[r for r in self.registry.read(collection) if item.get('canonical_url') and r.get(url_field)==item['canonical_url']]
        if len(matches)!=1:return None
        native=matches[0]
        try:path=self.assets.path(native['media'])
        except (OSError,ValueError):return None
        completed=None
        for c in self.store.list():
            completed=next((r for r in self.store.items(c['collection_id']) if r.get('record_id')==native.get('source_id',native.get('short_id'))
                           and r.get('media',{}).get('sha256')==native['media']['sha256'] and r.get('analysis')),None)
            if completed:break
        return {'media_path':str(path),'completed':completed}

    def dry_run(self, cid):
        from .preview import collection_preview
        return collection_preview(self, cid)

    def _save(self,cid,item,state,**changes):
        item.update(changes,state=state,last_successful_state=state,error=None)
        self.store.save_item(cid,item)

    def _register(self,item,path,*,source_id=None):
        from ...ingest.normalize import probe
        ref=self.assets.put(path,'source_media' if item['role']=='source' else 'reference_media')
        collection='sources' if item['role']=='source' else 'shorts'
        idfield='source_id' if item['role']=='source' else 'short_id'
        existing=next((r for r in self.registry.read(collection) if r['media']['sha256']==ref['sha256']),None)
        item.update(media=ref,download_timestamp=now(),duplicate_state='EXACT_DUPLICATE' if existing else 'SEPARATE')
        if existing:
            item.update(record_id=existing[idfield],duration_s=existing['duration_s'],
                        matched_source_id=existing.get('source_id') if item['role']=='reference' else None)
            for key,value in (existing.get('artifact_refs') or existing.get('provenance',{}).get('artifact_refs') or {}).items():
                item['artifact_refs'].setdefault(key,value)
        else:
            info=probe(Path(path)); item.update(duration_s=info.duration_sec,dimensions=[info.width,info.height])
            rid=stable_id('source' if item['role']=='source' else 'reference',ref['sha256'])
            provenance={'analysis_collection_id':item.get('collection_id'), 'display_title':item.get('title'),
                        'creator':item.get('creator'), 'platform_metadata':item['artifact_refs'].get('metadata'),
                        'discovery_provenance':item.get('discovery_provenance',[]),
                        'professional_provenance':{'status':'unknown'}, 'artifact_refs':copy.deepcopy(item['artifact_refs'])}
            if item['role']=='source':
                record=SourceRecord('source_record_v1',rid,ArtifactRef.from_dict(ref),info.duration_sec,info.fps,
                    [info.width,info.height],None,item.get('canonical_url'),{},now(),provenance)
            else:
                record=ShortRecord('short_record_v1',rid,source_id,ArtifactRef.from_dict(ref),info.duration_sec,
                    item.get('origin','unknown'),item.get('platform'),item.get('canonical_url'),
                    str(item['publish_time']) if item.get('publish_time') else None,None,'partial',now(),provenance)
            self.registry.append(collection,record); item['record_id']=rid
        if item['role']=='reference' and item.get('engagement_snapshot') and item.get('platform'):
            from ...dataset_factory.contracts import PerformanceRecord
            values={k:v if type(v) is int and v>=0 else None for k,v in item['engagement_snapshot'].items()}
            if any(v is not None for v in values.values()):
                pid=stable_id('performance',item['record_id'],item['artifact_refs'].get('metadata'))
                if not any(r['performance_id']==pid for r in self.registry.read('performance')):
                    self.registry.append('performance',PerformanceRecord('performance_record_v1',pid,item['record_id'],item['platform'],
                        now(),str(item['publish_time']) if item.get('publish_time') else None,None,
                        values.get('views'),values.get('likes'),values.get('comments'),values.get('shares'),values.get('saves'),
                        None,None,None,None,{'method':'recorded_platform_metadata','metadata_ref':item['artifact_refs'].get('metadata')}))
        if item['role']=='source':
            from ...video_intelligence.identity_index import overlay_dataset_sources
            root=Path(__file__).resolve().parents[4]
            index_path=Path(os.environ.get('IDEOGEN_SOURCE_IDENTITY_INDEX',str(root/'data/video_intelligence/source_identity_index_v1.json')))
            item['source_identity_id']=bridge_id([f"dataset_source:{item['record_id']}"])
            item['identity_state']='unresolved'
            if index_path.is_file():
                index=overlay_dataset_sources(json.loads(index_path.read_text()),self.registry.root)
                owner=next((r for r in index['source_identities'] if item['record_id'] in r['dataset_source_ids']),None)
                if owner:item.update(source_identity_id=owner['source_id'],identity_state=owner['match_status'])
        return item

    def _acquired(self,item,path):
        if item['role']=='source': return self._register(item,path)
        item['media']=self.assets.put(path,'reference_media')
        existing=next((r for r in self.registry.read('shorts') if r['media']['sha256']==item['media']['sha256']),None)
        item.update(record_id=existing['short_id'] if existing else stable_id('reference',item['media']['sha256']),
                    download_timestamp=now(),duplicate_state='EXACT_DUPLICATE' if existing else 'SEPARATE')
        if existing:item['duration_s']=existing['duration_s']
        else:
            from ...ingest.normalize import probe
            info=probe(Path(path));item.update(duration_s=info.duration_sec,dimensions=[info.width,info.height])
        return item

    def _download(self,cid,item):
        from .acquisition import AcquisitionCoordinator
        pending=next((j for j in AcquisitionCoordinator(self.store).jobs(cid) if j.get('item_id')==item['item_id'] and j['status'] not in {'FAILED','COMPLETE','AUTH_REQUIRED','RATE_LIMITED','UNAVAILABLE','UNSUPPORTED','USER_INTERACTION_REQUIRED'}),None)
        if pending:raise AdapterError('LOCAL_WORKER_PENDING','Acquisition is queued on the laptop; cloud retry skipped')
        item['collection_id']=cid
        cached=item.get('cache',{})
        path=Path(cached.get('media_path',''))
        if path.is_file():
            self._acquired(item,path)
        else:
            if self.store.get(cid)['policy']['download_policy']=='cached_only':
                raise AdapterError('UNAVAILABLE','Cached media unavailable; collection forbids external download')
            # An explicit collection start authorizes public per-item acquisition, never cookies.
            preview=self.adapter.inspect_url(item['canonical_url'],item['role'])
            item.update({k:v for k,v in preview.items() if k not in {'item_id','state','role','artifact_refs','discovery_provenance','raw_metadata'}})
            item['artifact_refs']['metadata']=self.assets.json(preview['raw_metadata'],'platform_metadata_v1')
            with tempfile.TemporaryDirectory(prefix='acquire-',dir=self.work) as tmp:
                path=Path(tmp)/'media.mkv'; self.adapter.download_media(item,path)
                self._acquired(item,path)
            from .acquisition_contract import acquisition_result
            item['acquisition']=acquisition_result(preview['raw_metadata'],media=item['media'])
        if cached.get('completed'):
            previous=cached['completed']
            for key in ['analysis','coverage','analysis_job_id','deep_analysis_status']:
                if key in previous:item[key]=copy.deepcopy(previous[key])
            item['artifact_refs'].update(copy.deepcopy(previous.get('artifact_refs',{})))
        self._save(cid,item,'DOWNLOADED')

    def _fast(self,cid,item):
        from ...jobs import queue
        from ...video_intelligence.analysis import stages
        from ...reverse_edit.preparation import prepare_asset,prepare_short_observations
        from ...reverse_edit.visual_grammar import analyze_visual_grammar
        path=self.assets.path(item['media']); cache=item.get('cache',{})
        original=Path(cache.get('media_path',''))
        if original.is_file() and sha256_file(original)==item['media']['sha256']:path=original
        job=queue.get_job(cache['job_id']) if cache.get('job_id') else None
        job_dir=job.dir if job else None
        data={stage.name:queue.read_checkpoint(job,stage.name,stage.schema_version) for stage in stages()} if job else {}
        asr_reused=bool(data.get('asr'))
        if item['role']=='source' and isinstance(job,queue.Job) and all(data.get(stage) for stage in PROFILE['fast_stages']):
            old=job
            provenance=json.loads(job.source_provenance_json or '{}')
            if provenance.get('source_ref')!=f"dataset_source:{item['record_id']}":
                job=self._new_job('file',str(path),json.dumps(config.Settings().to_json()),job_mode='research',title=item.get('title'),
                    source_provenance={'analysis_collection_id':cid,'source_ref':f"dataset_source:{item['record_id']}",
                    'source_identity_id':item.get('source_identity_id'),'media_sha256':item['media']['sha256'],
                    'video_intelligence_profile':'video_intelligence_analysis_v1','cached_from_job':old.id})
                for stage in stages():
                    if data.get(stage.name):
                        clone=copy.deepcopy(data[stage.name])
                        if stage.name=='ingest':
                            for key in ['media_path','audio_path']:
                                ref=Path(clone.get(key) or '')
                                if not ref.is_absolute():ref=old.dir/ref
                                if ref.is_file():clone[key]=str(ref)
                        queue.write_checkpoint(job,stage.name,stage.schema_version,clone)
                for name in ['curves.json','diar_embeddings.npy']:
                    if (old.dir/name).is_file():
                        target=job.dir/name
                        try:os.link(old.dir/name,target)
                        except OSError:shutil.copyfile(old.dir/name,target)
                queue.set_job_status(job.id,'done')
                if data.get('source_analysis'):
                    from ... import analysis_runs
                    from backend.analyzer_views import source_video_dna
                    run=analysis_runs.create_analysis_run(job);item['analysis_run_id']=run['analysis_run_id']
                    dna=source_video_dna(queue.get_job(job.id),run)
                    if dna:analysis_runs.complete_analysis_run(queue.get_job(job.id),run['analysis_run_id'],dna)
                    else:analysis_runs.mark_analysis_run_unavailable(run['analysis_run_id'],'Cached DNA unavailable')
                job_dir=job.dir
        if not all(data.get(stage) for stage in PROFILE['fast_stages']):
            job=queue.get_job(item.get('analysis_job_id','')) if item.get('analysis_job_id') else None
            if job and not Path(job.source).is_file():job=None
            if job is None:
                job=self._new_job('file',str(path),json.dumps(config.Settings().to_json()),job_mode='research',
                    title=item.get('title'),source_provenance={'analysis_collection_id':cid,'media_sha256':item['media']['sha256'],
                        'source_ref':f"dataset_source:{item['record_id']}" if item['role']=='source' else None,
                        'source_identity_id':item.get('source_identity_id'),'canonical_url':item.get('canonical_url'),
                        'external_video_id':item.get('platform_item_id'),
                        'video_intelligence_profile':'video_intelligence_analysis_v1'})
                item['analysis_job_id']=job.id
                self.store.save_item(cid,item)
                # Compatible byte-bound checkpoints may seed the new job; old jobs stay read-only.
                for stage in stages():
                    if stage.name=='asr' and not data.get('asr') and item['artifact_refs'].get('asr') and item.get('analysis_versions',{}).get('asr')==stage.schema_version:
                        data['asr']=self.assets.read(item['artifact_refs']['asr'])
                    if stage.name in PROFILE['fast_stages'] and data.get(stage.name):
                        queue.write_checkpoint(job,stage.name,stage.schema_version,data[stage.name])
            asr_stage=next(s for s in stages() if s.name=='asr')
            asr_reused=bool(queue.read_checkpoint(job,'asr',asr_stage.schema_version))
            progress=lambda stage,f,msg:self.store.update(cid,current_stage=stage,current_item_id=item['item_id'])
            try:
                data=queue.run_stages(job,[s for s in stages() if s.name in PROFILE['fast_stages']],progress)
            except queue.StageError as error:
                if 'No speech was found' not in str(error):raise
                # The speech detector abstained: retain its failure reason, still analyze observable sound/visuals.
                asr_stage=next(s for s in stages() if s.name=='asr')
                queue.write_checkpoint(job,'asr',asr_stage.schema_version,{'segments':[],'availability':'unavailable',
                    'reason':'ASR returned no usable speech; absence of speech is not asserted'})
                data=queue.run_stages(job,[s for s in stages() if s.name in {'ingest','asr','events'}],progress)
                item['speech_status']='UNAVAILABLE'

            job_dir=job.dir
        for name in ['asr','diarize','events']:
            if data.get(name):item['artifact_refs'][name]=self.assets.json(data[name],name+'_v1')
        item['analysis_versions']={s.name:s.schema_version for s in stages()}
        self._save(cid,item,'DOWNLOADED' if item.get('speech_status')=='UNAVAILABLE' else 'TRANSCRIBED',analysis_job_id=job.id if job else None)
        self.store.update(cid,current_stage='visual_observations')
        directory=self.work/item['record_id']; directory.mkdir(parents=True,exist_ok=True)
        from ...reverse_edit.preparation import file_fingerprint
        asr_path=directory/'bound_asr_v1.json'
        bound=json.dumps({'schema_version':'reverse_asr_v1','media_fingerprint':file_fingerprint(path),
            'data':data.get('asr') or {'segments':[]},'provenance':{'job_id':job.id if job else None,'method':'existing_ingest_audio_timing'}},sort_keys=True)
        if not asr_path.is_file() or asr_path.read_text()!=bound:asr_path.write_text(bound)
        prepared=prepare_asset(media_path=path,asset_id=item['record_id'],role='source' if item['role']=='source' else 'short',
                               artifact_dir=directory,job_dir=job_dir,asr_path=asr_path,generate_asr=False,include_visual=item['role']=='reference')
        final=prepared.short_analysis or data.get('source_analysis')
        if not final:
            final,_,_=prepare_short_observations(prepared=prepared,media_path=path,artifact_dir=directory)
        if not final.get('story_semantics'):
            from ...source_analysis.story import build_story_semantics
            final={**final,'story_semantics':build_story_semantics(duration=item['duration_s'],
                transcript_segments=prepared.transcript_segments,source_editing=final.get('source_editing') or {},
                visual_units=(final.get('visual_understanding') or {}).get('visual_units',[]),
                caption_tracks=(final.get('caption_system') or {}).get('caption_tracks',[]),
                emphasis_events=[],title_hooks=[],audio_events=[],llm_client=None)}
        editing=final.get('source_editing') or {}
        cuts=[r['start_ms'] for r in editing.get('cuts',[])] if editing.get('status')=='available' else None
        grammar,_=analyze_visual_grammar(path,reference_id=item['record_id'],duration_ms=prepared.signature.duration_ms,
                                       cached_analysis=final,cached_cuts=cuts,speech_spans=[(round(s['start']*1000),round(s['end']*1000)) for s in prepared.transcript_segments])
        audio=(data.get('source_analysis') or {}).get('audio_intelligence')
        events=data.get('events') or {}; curves={}
        cp=Path(events.get('curves_path') or '')
        if cp.is_file():curves=json.loads(cp.read_text())
        from .audio import project_audio
        audio=project_audio(duration_s=item['duration_s'],transcript=data.get('asr') or {'segments':prepared.transcript_segments},events=events,curves=curves,existing=audio)
        item['artifact_refs'].update(signature=self.assets.json(prepared.signature.to_dict(),'source_signature_v1'),
            transcript=self.assets.json(data.get('asr') or {'segments':prepared.transcript_segments},'transcript_v1'),
            audio=self.assets.json(audio,'audio_intelligence_v1'),observations=self.assets.json(final,'final_observations_v1'),
            visual_grammar=self.assets.json(grammar,'visual_editing_grammar_v1'))
        for stage in ['diarize','events','source_analysis']:
            if data.get(stage):item['artifact_refs'][stage]=self.assets.json(data[stage],stage+'_v1')
        availability=coverage(duration_s=item['duration_s'],transcript=self.assets.read(item['artifact_refs']['transcript']),audio=audio,grammar=grammar)
        self._save(cid,item,'FAST_ANALYZED',analysis={'profile':PROFILE['profile_id'],'coverage':availability,'status':'partial',
                   'cache_hits':{'asr':asr_reused,'signature':prepared.cache_hit}},coverage=availability)

    def _source_catalog_revision(self,cid):
        import hashlib
        rows=[(r.get('record_id'),r.get('artifact_refs',{}).get('signature',{}).get('sha256')) for r in self.store.items(cid)
              if r['role']=='source' and r.get('artifact_refs',{}).get('signature') and r['state']!='FAILED' and r.get('identity_state')!='conflict']
        return hashlib.sha256(json.dumps(sorted(rows)).encode()).hexdigest(),len(rows)

    def _queue_source_rematches(self,cid):
        revision,count=self._source_catalog_revision(cid)
        if not count:return []
        rows=[r for r in self.store.items(cid) if r['role']=='reference' and r.get('analysis') and r['state']!='FAILED'
              and (r.get('match') or {}).get('verdict') in {'NO_MATCH','PROBABLE_SOURCE','AMBIGUOUS'} and r.get('match_catalog_revision')!=revision]
        if not rows:return []
        pending=[]
        sources=[]
        for row in self.store.items(cid):
            if row['role']=='source' and row.get('artifact_refs',{}).get('signature') and row['state']!='FAILED':
                try:sources.append(AssetSignature.from_dict(self.assets.read(row['artifact_refs']['signature'])))
                except (OSError,ValueError):continue
        index=TranscriptIndex(sources)
        for row in rows:
            if row['role']!='reference' or not row.get('analysis') or row['state']=='FAILED':continue
            if (row.get('match') or {}).get('verdict') not in {'NO_MATCH','PROBABLE_SOURCE','AMBIGUOUS'}:continue
            if row.get('match_catalog_revision')==revision:continue
            try:
                short=AssetSignature.from_dict(self.assets.read(row['artifact_refs']['signature']))
                ranked,_=index.retrieve(short,cache=self.registry.root/'matching_retrieval_v2',top_k=3)
                old=self.assets.read(row['artifact_refs']['source_match']).get('candidates',[])
            except (OSError,ValueError,KeyError):continue
            old_scores={r['source_id']:r['score'] for r in old}
            new_scores={r['source_id']:r['score'] for r in ranked if r['score']>=.28}
            # A new catalog member outside this shortlist cannot change the verdict.
            changed=new_scores!={k:v for k,v in old_scores.items() if v>=.28}
            hashes={r.asset_id:hashlib.sha256(json.dumps(r.to_dict(),sort_keys=True).encode()).hexdigest() for r in sources if r.asset_id in new_scores}
            if row.get('match_source_versions') and any(row['match_source_versions'].get(k)!=v for k,v in hashes.items()):changed=True
            row['match_catalog_revision']=revision
            if changed:
                row.update(state='FAST_ANALYZED',source_match_pending=True,acquisition_analysis_pending=True)
                pending.append(row['item_id'])
            self.store.save_item(cid,row)
        return pending

    def scheduled_stage(self,cid):
        rows=self.store.items(cid);coarse={}
        for row in rows:
            if row['role']!='reference' or (row.get('match') or {}).get('verdict')=='EXACT_SOURCE' or not row.get('artifact_refs',{}).get('source_match'):continue
            ref=row['artifact_refs']['source_match'];cached=self._coarse_cache.get(row['item_id'])
            try:
                if not cached or cached[0]!=ref['sha256']:
                    cached=(ref['sha256'],[r['source_id'] for r in self.assets.read(ref).get('candidates',[])])
                    self._coarse_cache[row['item_id']]=cached
                coarse[row['item_id']]=cached[1]
            except (OSError,ValueError,KeyError):continue
        return choose_stage(rows,cursor=self.store.get(cid).get('scheduling_cursor',0),coarse_candidates=coarse)

    def _repair_artifacts(self,cid):
        from .recovery import recover_item
        rows=self.store.items(cid)
        failed=[r for r in rows if r['state']=='FAILED' and (r.get('error') or {}).get('phase') in {'fast','match','deep','reverse'}]
        messages=' '.join(str(r.get('error')) for r in failed)
        for row in rows:
            owns_failed_artifact=any(ref.get('sha256','_') in messages for ref in row.get('artifact_refs',{}).values())
            if row not in failed and not owns_failed_artifact:continue
            try:result=recover_item(self.assets,row,self.work)
            except (OSError,ValueError,KeyError) as error:
                result={'schema_version':'artifact_integrity_v1','status':'NEEDS_ATTENTION','repairs':[],
                    'failures':[{'status':'UNKNOWN','error':type(error).__name__}]}
            row['integrity']=result
            self.store.save_item(cid,row)
        # Retry only the failed consumer after every upstream repair has completed.
        for row in self.store.items(cid):
            if row['state']!='FAILED':continue
            error=row.get('error') or {};phase=error.get('phase')
            required={'match':['signature','transcript','observations'],'reverse':['signature','transcript','observations','reverse_alignment']}.get(phase)
            corruption='verified local copy' in str(error) or bool(row.get('integrity',{}).get('repairs'))
            if not required or not corruption:continue
            try:
                ready=all(row.get('artifact_refs',{}).get(k) and self.assets.integrity(row['artifact_refs'][k])['status']=='VALID' for k in required)
                if phase=='match':
                    ready=ready and all(self.assets.integrity(r['artifact_refs']['signature'])['status']=='VALID' for r in rows if r['role']=='source' and r.get('artifact_refs',{}).get('signature'))
            except (OSError,ValueError,KeyError):ready=False
            if ready:
                row.update(state='FAST_ANALYZED' if phase=='match' else 'DEEP_ANALYZED',error=None,acquisition_analysis_pending=True)
                if phase=='match':row['source_match_pending']=True
                else:row['reference_dna']=None
                self.store.save_item(cid,row)
        hashes={ref['sha256'] for r in self.store.items(cid) for ref in r.get('artifact_refs',{}).values() if isinstance(ref,dict) and ref.get('sha256')}
        receipts=[]
        for path in (self.registry.root/'integrity_repairs').glob('*.json'):
            if path.stem not in hashes:continue
            try:
                if json.loads(path.read_text()).get('status')=='COMPLETED':receipts.append(path)
            except (ValueError,OSError):continue
        self.store.update(cid,integrity_summary={'repaired':len(receipts),'needs_attention':sum(bool(r.get('integrity',{}).get('failures')) for r in self.store.items(cid))})

    def _match(self,cid,item):
        if (item.get('match') or {}).get('verdict')=='EXACT_SOURCE':
            # A new retrieval policy cannot downgrade or rewrite an already verified pair.
            item.pop('source_match_pending',None)
            self.store.save_item(cid,item)
            return
        previous_artifacts=copy.deepcopy(item['artifact_refs'])
        revision,source_count=self._source_catalog_revision(cid)
        short=AssetSignature.from_dict(self.assets.read(item['artifact_refs']['signature']))
        sources=[r for r in self.store.items(cid) if r['role']=='source' and r.get('artifact_refs',{}).get('signature') and r['state']!='FAILED' and r.get('identity_state')!='conflict']
        transcript=self.assets.read(item['artifact_refs']['transcript'])
        from .alignment_cache import AlignmentCache
        cache=AlignmentCache(self.assets,{'observations':item['artifact_refs']['observations']['sha256'],
            'transcript':item['artifact_refs']['transcript']['sha256'],
            'reference_signature':item['artifact_refs']['signature']['sha256']},
            source_versions={r['record_id']:r['artifact_refs']['signature']['sha256'] for r in sources})
        key=tuple(sorted((r['record_id'],r['artifact_refs']['signature']['sha256']) for r in sources))
        if not self._matching_library or self._matching_library[0]!=key:
            signatures=[AssetSignature.from_dict(self.assets.read(r['artifact_refs']['signature'])) for r in sources]
            self._matching_library=(key,signatures,TranscriptIndex(signatures),{r.asset_id:hashlib.sha256(json.dumps(r.to_dict(),sort_keys=True).encode()).hexdigest() for r in signatures})
        _,signatures,index,source_versions=self._matching_library
        all_sources=[r for r in self.store.items(cid) if r['role']=='source']
        catalog_complete=bool(all_sources) and all(r.get('artifact_refs',{}).get('signature') and r['state']!='FAILED' and r.get('identity_state')!='conflict' for r in all_sources) and not self.store.get(cid).get('discovery_truncated')
        result,reverse=source_match(short,signatures,
            short_analysis=self.assets.read(item['artifact_refs']['observations']),transcript_segments=transcript.get('segments',[]),alignment_cache=cache,
            transcript_index=index,retrieval_cache=self.registry.root/'matching_retrieval_v2',catalog_complete=catalog_complete)
        result['timing'].update(pair_cache_hits=cache.hits,pair_cache_misses=cache.misses)
        item['match_source_versions']=source_versions
        if result['verdict']=='EXACT_SOURCE':
            from ...reverse_edit.gap_validation import validate_document
            parent=next(r for r in sources if r['record_id']==result['source_id'])
            reverse['dataset_provenance']={'short_id':item['record_id'],'origin':item.get('origin','unknown'),'gold':False}
            validated=validate_document(reverse,self.assets.read(parent['artifact_refs']['transcript']),transcript)
            item['artifact_refs']['validated_gaps']=self.assets.json(validated,'reverse_edit_validated_v1')
        if item.pop('source_match_pending',False):
            item.setdefault('previous_match_evidence',[]).append({**{k:item.get(k) for k in ('match','reference_dna')},
                'artifact_refs':previous_artifacts})
            if item.get('reference_dna'):item.setdefault('previous_reference_dna',[]).append(item['reference_dna'])
            item['reference_dna']=None;item['deep_analysis_status']=None
        item['match_catalog_revision']=revision
        item['waiting_for_sources']=result['verdict']=='WAITING_FOR_SOURCE'
        item['artifact_refs']['reverse_alignment']=self.assets.json(reverse,'reverse_edit_analysis_v1')
        item['artifact_refs']['source_match']=self.assets.json(result,result.get('schema_version','source_match_v1'))
        if result['verdict']=='EXACT_SOURCE':
            parent=next(r for r in sources if r['record_id']==result['source_id'])
            if parent['state']=='COMPLETE' and not parent['artifact_refs'].get('source_analysis'):
                parent.update(state='FAST_ANALYZED',deep_analysis_status=None);self.store.save_item(cid,parent)
        summary={key:value for key,value in result.items() if key not in {'similarity_evidence','candidates'}}
        self._save(cid,item,'MATCHED',match=summary,matched_source_id=result['source_id'] if result['verdict']=='EXACT_SOURCE' else None)

    def _deep(self,cid,item):
        from ...jobs import queue
        from ...video_intelligence.analysis import stages
        wanted=(item['role']=='source' and any(r.get('matched_source_id')==item['record_id'] for r in self.store.items(cid))) or item.get('deep_requested') or item.get('training_selected') or (item.get('match') or {}).get('verdict') in {'EXACT_SOURCE','AMBIGUOUS'}
        if wanted and not item['artifact_refs'].get('source_analysis'):
            job=queue.get_job(item['analysis_job_id']) if item.get('analysis_job_id') else None
            if job is None:
                job=self._new_job('file',str(self.assets.path(item['media'])),json.dumps(config.Settings().to_json()),job_mode='research',
                    title=item.get('title'),source_provenance={'analysis_collection_id':cid,
                    'source_ref':f"dataset_source:{item['record_id']}" if item['role']=='source' else None,
                    'source_identity_id':item.get('source_identity_id'),'media_sha256':item['media']['sha256'],
                    'video_intelligence_profile':'video_intelligence_analysis_v1'})
                item['analysis_job_id']=job.id;self.store.save_item(cid,item)
                for stage in stages():
                    if item.get('analysis_versions',{}).get(stage.name)==stage.schema_version and item['artifact_refs'].get(stage.name):
                        queue.write_checkpoint(job,stage.name,stage.schema_version,self.assets.read(item['artifact_refs'][stage.name]))

            provenance=json.loads(job.source_provenance_json or '{}') if hasattr(job,'source_provenance_json') else (job.source_provenance or {})
            if isinstance(provenance,str):provenance=json.loads(provenance)
            if provenance.get('analysis_collection_id')!=cid:
                old=job
                job=self._new_job('file',str(self.assets.path(item['media'])),json.dumps(config.Settings().to_json()),job_mode='research',
                    title=item.get('title'),source_provenance={'analysis_collection_id':cid,
                    'source_ref':f"dataset_source:{item['record_id']}" if item['role']=='source' else None,
                    'source_identity_id':item.get('source_identity_id'),'media_sha256':item['media']['sha256'],
                    'video_intelligence_profile':'video_intelligence_analysis_v1'})
                for stage in stages():
                    cached=queue.read_checkpoint(old,stage.name,stage.schema_version)
                    if cached:queue.write_checkpoint(job,stage.name,stage.schema_version,cached)
                item['analysis_job_id']=job.id;self.store.save_item(cid,item)
            from ... import analysis_runs
            run=analysis_runs.create_analysis_run(job)
            item['analysis_run_id']=run['analysis_run_id'];self.store.save_item(cid,item)
            result=queue.run_stages(job,stages(),lambda stage,f,msg:self.store.update(cid,current_stage=stage,current_item_id=item['item_id']))
            from backend.analyzer_views import source_video_dna
            dna=source_video_dna(queue.get_job(job.id),run)
            if dna:analysis_runs.complete_analysis_run(queue.get_job(job.id),run['analysis_run_id'],dna)
            else:analysis_runs.mark_analysis_run_unavailable(run['analysis_run_id'],'Required DNA evidence unavailable')
            item['artifact_refs']['source_analysis']=self.assets.json(result['source_analysis'],'source_analysis_v1')
            item['artifact_refs']['observations']=item['artifact_refs']['source_analysis']
            from ...reverse_edit.visual_grammar import analyze_visual_grammar
            from .audio import project_audio
            final=result['source_analysis'];editing=final.get('source_editing') or {}
            transcript=self.assets.read(item['artifact_refs']['transcript'])
            grammar,_=analyze_visual_grammar(self.assets.path(item['media']),reference_id=item['record_id'],
                duration_ms=round(item['duration_s']*1000),cached_analysis=final,
                cached_cuts=[r['start_ms'] for r in editing.get('cuts',[])] if editing.get('status')=='available' else None,
                speech_spans=[(round(s['start']*1000),round(s['end']*1000)) for s in transcript.get('segments',[])])
            previous_audio=self.assets.read(item['artifact_refs']['audio']) if item['artifact_refs'].get('audio') else {}
            audio=project_audio(duration_s=item['duration_s'],transcript=transcript,events=result.get('events'),existing=final.get('audio_intelligence'))
            if previous_audio.get('beat_observations'):audio['beat_observations']=previous_audio['beat_observations']
            item['artifact_refs'].update(visual_grammar=self.assets.json(grammar,'visual_editing_grammar_v1'),audio=self.assets.json(audio,'audio_intelligence_v1'))
            item['coverage']=coverage(duration_s=item['duration_s'],transcript=transcript,audio=audio,grammar=grammar,match=item.get('match'))
            if item.get('analysis'):item['analysis']['coverage']=copy.deepcopy(item['coverage'])
        self._save(cid,item,'DEEP_ANALYZED',deep_analysis_status='available' if item['artifact_refs'].get('source_analysis') else 'not_requested' if not wanted else 'unavailable')

    def _reverse(self,cid,item):
        from ...dataset_factory.reference_dna import build_reference_dna
        from ...reverse_edit import analyze
        refs=item['artifact_refs']; match=item.get('match') or {'verdict':'NO_MATCH'}
        reverse=self.assets.read(refs['reverse_alignment']) if refs.get('reverse_alignment') else analyze(
            short=AssetSignature.from_dict(self.assets.read(refs['signature'])),mode='source_unavailable',
            short_analysis=self.assets.read(refs['observations']),short_transcript_segments=self.assets.read(refs['transcript']).get('segments',[]))
        if not refs.get('reverse_alignment'):refs['reverse_alignment']=self.assets.json(reverse,'reverse_edit_analysis_v1')
        refs['reverse_edit']=refs['reverse_alignment']
        source=next((r for r in self.registry.read('sources') if r['source_id']==item.get('matched_source_id')),None)
        binding=None
        if source and match['verdict']=='EXACT_SOURCE':
            binding={'schema_version':'reference_media_binding_v1','state':'verified','source_id':source['source_id'],
                'short_id':item['record_id'],'source_sha256':source['media']['sha256'],'final_sha256':item['media']['sha256'],
                'evidence_refs':[refs.get('source_match') or refs['reverse_alignment']],
                'method':'independent_transcript_audio_alignment_or_imported_exact_pair'}
        matched_id=item.get('matched_source_id')
        self._register(item,self.assets.path(item['media']),source_id=source['source_id'] if source else None)
        item['matched_source_id']=matched_id
        native=next(r for r in self.registry.read('shorts') if r['short_id']==item['record_id'])
        if source and native.get('source_id')==source['source_id'] and not any(e['short_id']==item['record_id'] for e in self.registry.read('examples')):
            from ...dataset_factory.importers import build_example_from_artifacts
            example=build_example_from_artifacts(registry=self.registry,source_id=source['source_id'],short_id=item['record_id'],
                reverse_edit_path=self.assets.path(refs['reverse_alignment']),
                validated_gaps_path=self.assets.path(refs['validated_gaps']) if refs.get('validated_gaps') else None)
            item['training_example_id']=example.example_id
        short={**native,'source_id':source['source_id'] if source else None}
        # A match record can provide a pair without rewriting immutable native short provenance.
        dna=build_reference_dna(short,analysis=reverse,final_analysis=self.assets.read(refs['observations']),source=source,
              source_binding=binding,validated_gaps=self.assets.read(refs['validated_gaps']) if refs.get('validated_gaps') else None,
              visual_grammar=self.assets.read(refs['visual_grammar']) if refs.get('visual_grammar') else None,
              review=next((l for l in reversed(self.registry.read('human_labels')) if l['short_id']==item['record_id']),None),
              history_count=sum(l['short_id']==item['record_id'] for l in self.registry.read('human_labels')))
        refs['reference_dna']=self.assets.json(dna,'reference_dna_v1')
        refs['reference_timeline']=self.assets.json(dna['reference_timeline'],'reference_timeline_v1')
        # Additive cache-only enrichment; existing reverse/trust contracts retain authority.
        try:
            from ...reverse_edit.multimodal_cache import enrich
            enriched, cached=enrich(self.registry.root,row=item,source=source)
            refs['multimodal_v2']=cached['result_ref']
            refs['reference_dna_v2']=enriched['artifact_refs']['dna']
            refs['multimodal_editing_timeline_v2']=enriched['artifact_refs']['timeline']
            refs['observed_edit_operations_v1']=enriched['artifact_refs']['operations']
        except (OSError,ValueError,KeyError) as error:
            logger.warning('Optional multimodal enrichment unavailable: %s',type(error).__name__)
        item.setdefault('coverage',{})['source_match_coverage']={'status':match['verdict'],'ratio':match.get('alignment_coverage')}
        if item.get('analysis'):item['analysis']['coverage']=copy.deepcopy(item['coverage'])
        item.update(reference_dna=refs['reference_dna'],trust_tier=dna['trust']['tier'],eligibility=dna['eligibility'])
        self._save(cid,item,'REVERSE_ENGINEERED')

    def run(self,cid,item_ids=None,*,max_steps=None):
        if item_ids is not None:item_ids=set(item_ids)
        # One persistent OS lock bounds all collection resource stages, including restart recovery.
        with (self.work/'collection_worker.lock').open('a') as lock:
            try:acquire_file_lock(lock, blocking=False)
            except BlockingIOError: return {'status':'QUEUED','message':'Another collection worker owns the bounded resource slot'}
            if self.store.get(cid)['status']=='PAUSED':return self.store.report(cid)
            self.store.update(cid,status='RUNNING')
            self._repair_artifacts(cid)
            steps=0
            collection=self.store.get(cid)
            if item_ids is None and collection['policy']['download_policy']=='public_only' and collection.get('discovery_mode')!='public_metadata':self.discover(cid,refresh=True)
            elif item_ids is None and not self.store.items(cid):self.discover(cid,refresh=False)
            if not self.store.items(cid):return self.store.update(cid,status='BLOCKED',errors=self.store.get(cid)['discovery'])
            for phase in ['download','fast','match','deep','reverse']:
                for item in sorted(self.store.items(cid),key=lambda r:(r['role']!='source',r['item_id'])):
                    if self.store.get(cid)['status']=='PAUSED':return self.store.report(cid)
                    if item_ids is not None and item['item_id'] not in item_ids:continue
                    state=item['state']
                    if state in {'FAILED','COMPLETE'}:continue
                    if phase=='download' and item.get('media'):continue
                    if phase=='fast' and item.get('analysis'):continue
                    if phase=='match' and (item['role']=='source' or item.get('match') and not item.get('source_match_pending')):continue
                    if phase=='deep' and item.get('deep_analysis_status'):continue
                    if phase=='reverse' and (item['role']=='source' or item.get('reference_dna')):continue
                    phase_started=time.perf_counter();started_at=now()
                    try:
                        self.store.update(cid,current_stage={'download':'downloading','fast':'fast_analysis','match':'matching_shorts_to_sources','deep':'deep_analysis','reverse':'reverse_engineering'}[phase],current_item_id=item['item_id'])
                        getattr(self,'_'+phase)(cid,item)
                    except Exception as error:
                        if item.get('analysis_run_id'):
                            from ... import analysis_runs
                            analysis_runs.fail_analysis_run(item['analysis_run_id'],str(error)[:300])
                        logger.exception('Collection item failed: %s / %s',cid,item['item_id'])
                        if phase=='download' and getattr(error,'code',None) in {'AUTH_REQUIRED','RATE_LIMITED','PLATFORM_BLOCKED'}:
                            from .acquisition import AcquisitionCoordinator
                            acq=AcquisitionCoordinator(self.store)
                            if any(w['connected'] and item['platform']+'_download' in w['capabilities'] for w in acq.workers(cid)):
                                acq.enqueue(cid,item=item)
                        item.update(state='FAILED',error={'code':getattr(error,'code','ANALYSIS_FAILED'),'message':str(error)[:400],'phase':phase})
                        self.store.save_item(cid,item)
                    finally:
                        item.setdefault('stage_timings',{})[phase]={'started_at':started_at,'ended_at':now(),
                            'wall_ms':round((time.perf_counter()-phase_started)*1000,3)}
                        self.store.save_item(cid,item)
                    steps+=1
                    if max_steps is not None and steps>=max_steps:
                        if phase=='fast':self._queue_source_rematches(cid)
                        cursor=self.store.get(cid).get('scheduling_cursor',0)
                        item['scheduled_at']=now();self.store.save_item(cid,item)
                        return self.store.update(cid,scheduling_cursor=cursor+1,status='RUNNING',current_stage=None,current_item_id=None)
                if phase=='fast':
                    rematches=self._queue_source_rematches(cid)
                    if item_ids is not None:item_ids.update(rematches)
            if self.store.get(cid)['status']=='PAUSED':return self.store.report(cid)
            for item in self.store.items(cid):
                if item_ids is not None and item['item_id'] not in item_ids:continue
                if item.get('acquisition_analysis_pending'):
                    item['acquisition_analysis_pending']=False;self.store.save_item(cid,item)
                if item['state']!='FAILED':
                    # COMPLETE means orchestration finished, never all modalities known.
                    self._save(cid,item,'COMPLETE')
            from .scheduling import next_phase
            unfinished=any(next_phase(r) for r in self.store.items(cid))
            if max_steps is not None:self.store.update(cid,scheduling_cursor=self.store.get(cid).get('scheduling_cursor',0)+1)
            return self.store.update(cid,status='RUNNING' if unfinished else 'PARTIAL' if any(r['state']=='FAILED' for r in self.store.items(cid)) or any(d['status'] not in {'AVAILABLE','SUPPORTED'} for d in self.store.get(cid)['discovery']) else 'COMPLETE',current_stage=None,current_item_id=None,analyzer_acquired_pending=any(r.get('acquisition_analysis_pending') for r in self.store.items(cid)))
