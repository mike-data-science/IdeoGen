"""Portable collection metadata beside the existing Dataset/object backup boundary."""
from .contracts import collection_config
from ...dataset_factory.contracts import ArtifactRef,HASH
from ...dataset_factory.registry import sha256_file


def snapshot(engine):
    import json
    import os
    from pathlib import Path
    collections=engine.store.list()
    items={c['collection_id']:engine.store.items(c['collection_id']) for c in collections}
    root=Path(__file__).resolve().parents[4]
    identity=Path(os.environ.get('IDEOGEN_SOURCE_IDENTITY_INDEX',str(root/'data/video_intelligence/source_identity_index_v1.json')))
    intake=Path(os.environ.get('IDEOGEN_VIDEO_INTELLIGENCE_INTAKE',str(root/'data/video_intelligence/library_sources_v1.jsonl')))
    supplementary=[]
    for kind,path in [('SourceIdentity',identity),('Library intake',intake),('Library visibility',intake.parent/'library_visibility_v1.jsonl')]:
        supplementary.append({'kind':kind,'path':str(path),'available':path.is_file(),
            'sha256':sha256_file(path) if path.is_file() else None,
            'records':json.loads(path.read_text()) if path.is_file() and path.suffix=='.json' else
                [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else None})
    dependencies={}
    for rows in items.values():
        for row in rows:
            cache=row.get('cache',{})
            directory=cache.get('job_dir')
            if directory and directory not in dependencies:
                directory=Path(directory)
                dependencies[str(directory)]={'job_id':cache.get('job_id'),
                    'files':{p.name:{'sha256':sha256_file(p),'bytes':p.stat().st_size} for p in sorted(directory.glob('*.json'))},
                    'media_path':cache.get('media_path'),'media_exists':Path(cache.get('media_path','')).is_file(),
                    'warning':'Cached job/media must also be backed up until copied to Dataset objects'}
    manifest={'schema_version':'analysis_collections_snapshot_v1',
            'collections':collections,'items':items,'objects':engine.assets.inventory(),
            'dataset':engine.registry.snapshot_manifest(),'supplementary':supplementary,
            'cached_job_dependencies':dependencies,
            'included_evidence':['platform metadata/snapshots','source/media hashes','analysis artifact refs',
                'source-edit matches','ReferenceDNA','ReferenceTimeline','review/performance registry checksums'],
            'protection_status':'LOCAL_ONLY_NOT_DURABLE','requires':['Dataset registry','objects','jobs DB','job artifacts','SourceIdentity index','Library intake records'],
            'warning':'An inventory is not a verified remote backup; restore Dataset objects and registry before collection metadata'}
    manifest['readiness']={'metadata_exported':True,'remote_backup_verified':False,
        'dataset_record_files':len(manifest['dataset']['collections']),
        'content_objects':len(manifest['objects']),'cached_job_dependencies':len(dependencies),
        'missing_cached_media':sum(not r['media_exists'] for r in dependencies.values()),
        'source_identity_available':identity.is_file(),
        'status':'LOCAL_EXPORT_READY_REMOTE_BACKUP_REQUIRED'}
    return manifest


def restore_metadata(engine,manifest):
    if manifest.get('schema_version')!='analysis_collections_snapshot_v1':raise ValueError('Invalid collection snapshot')
    for obj in manifest['objects']:
        if not HASH.fullmatch(obj.get('sha256','')):raise ValueError('Invalid content hash')
        path=engine.registry.root/'objects'/obj['sha256'][:2]/obj['sha256']
        if not path.is_file() or sha256_file(path)!=obj['sha256']:raise ValueError('Restore missing/corrupt content object')
    def register(value):
        if isinstance(value,dict):
            if value.get('uri','').startswith('artifact:sha256:') and value.get('kind'):
                ref=ArtifactRef.from_dict({k:value.get(k) for k in ['uri','sha256','kind','object_uri']})
                path=engine.registry.root/'objects'/ref.sha256[:2]/ref.sha256
                engine.registry.register_local_asset(ref,path)
            else:
                for child in value.values():register(child)
        elif isinstance(value,list):
            for child in value:register(child)
    for c in manifest['collections']:
        collection_config(c)
        register(manifest['items'][c['collection_id']])
    import json
    with engine.store.connect() as db:
        for c in manifest['collections']:
            row=db.execute('SELECT document FROM analysis_collections_v1 WHERE id=?',(c['collection_id'],)).fetchone()
            if row and json.loads(row[0])!=c:raise ValueError('Collection restore conflict; existing metadata preserved')
            db.execute('INSERT OR IGNORE INTO analysis_collections_v1 VALUES (?,?)',(c['collection_id'],json.dumps(c)))
            for item in manifest['items'][c['collection_id']]:
                existing=db.execute('SELECT document FROM analysis_collection_items_v1 WHERE collection_id=? AND item_id=?',(c['collection_id'],item['item_id'])).fetchone()
                if existing and json.loads(existing[0])!=item:raise ValueError('Item restore conflict')
                db.execute('INSERT OR IGNORE INTO analysis_collection_items_v1 VALUES (?,?,?)',(c['collection_id'],item['item_id'],json.dumps(item)))
    return {'restored_collections':len(manifest['collections']),'content_hashes_verified':len(manifest['objects'])}
