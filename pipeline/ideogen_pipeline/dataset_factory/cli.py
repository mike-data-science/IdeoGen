"""Local-only Dataset Factory v1 CLI; no downloading, models, or media rendering."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

from .contracts import ArtifactRef, ShortRecord, SourceRecord
from .importers import build_example_from_artifacts, import_generated_job
from .registry import DatasetRegistry, artifact_ref
from .backup import backup, mark_restore_verified, restore, snapshot_manifest, verify_backup
from .object_store import AzureBlobObjectStore, LocalObjectStore
from .batches import add_short, build_batch, create_batch, list_batches


def _probe(path: Path) -> dict:
    result = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                             "format=duration:stream=codec_type,width,height,r_frame_rate", "-of", "json", str(path)],
                            check=True, capture_output=True, text=True)
    data=json.loads(result.stdout);video=next((x for x in data.get('streams',[]) if x.get('codec_type')=='video'),{})
    numerator,denominator=(video.get('r_frame_rate') or '0/1').split('/')
    return {'duration':float(data['format']['duration']),'width':video.get('width'),
            'height':video.get('height'),'fps':float(numerator)/float(denominator) if float(denominator) else None}


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry',required=True)
    commands=parser.add_subparsers(dest='command',required=True)
    source=commands.add_parser('ingest-source');source.add_argument('--source-id',required=True)
    source.add_argument('--media',required=True);source.add_argument('--source-url')
    for name in ('asr','diarization','semantic-timeline','scenes','camera'):
        source.add_argument('--'+name)
    short=commands.add_parser('ingest-short');short.add_argument('--short-id',required=True)
    short.add_argument('--source-id');short.add_argument('--media',required=True)
    short.add_argument('--origin',required=True);short.add_argument('--platform');short.add_argument('--short-url')
    example=commands.add_parser('build-example');example.add_argument('--source-id',required=True)
    example.add_argument('--short-id',required=True);example.add_argument('--story-id')
    for name in ('timeline','reverse-edit','validated-gaps','framing-plan','review-packet','review-decision','render-validation'):
        example.add_argument('--'+name)
    job=commands.add_parser('import-generated-job');job.add_argument('--job-dir',required=True)
    job.add_argument('--candidate-id',required=True);job.add_argument('--timeline',required=True)
    job.add_argument('--render',required=True);job.add_argument('--render-validation',required=True)
    job.add_argument('--review-packet',required=True);job.add_argument('--framing-plan');job.add_argument('--recut-analysis')
    commands.add_parser('summary')
    batch_create=commands.add_parser('batch-create')
    batch_create.add_argument('--batch-id',required=True);batch_create.add_argument('--source-id',required=True)
    batch_create.add_argument('--source-media');batch_create.add_argument('--source-url');batch_create.add_argument('--notes')
    batch_add=commands.add_parser('batch-add-short')
    batch_add.add_argument('--batch-id',required=True);batch_add.add_argument('--short-id',required=True)
    batch_add.add_argument('--media');batch_add.add_argument('--url')
    batch_add.add_argument('--origin',choices=('human','opus','vizard','submagic','ideogen','unknown'),default='unknown')
    batch_add.add_argument('--platform');batch_add.add_argument('--views',type=int)
    batch_add.add_argument('--likes',type=int);batch_add.add_argument('--comments',type=int)
    batch_add.add_argument('--shares',type=int);batch_add.add_argument('--uploaded-at')
    batch_add.add_argument('--creator-json');batch_add.add_argument('--notes');batch_add.add_argument('--short-job-dir')
    batch_build=commands.add_parser('batch-build');batch_build.add_argument('--batch-id',required=True)
    batch_build.add_argument('--source-job-dir');batch_build.add_argument('--generate-asr',action='store_true')
    batch_build.add_argument('--vocal-isolation',action='store_true');batch_build.add_argument('--local-visual',action='store_true')
    commands.add_parser('batch-list')
    snapshot=commands.add_parser('snapshot');snapshot.add_argument('--dry-run',action='store_true')
    for command in ('backup','verify-backup','restore'):
        action=commands.add_parser(command)
        action.add_argument('--backend',choices=('local','azure'),required=True)
        action.add_argument('--store-root',help='required for local backend')
        if command=='backup': action.add_argument('--dry-run',action='store_true')
        else: action.add_argument('--snapshot-id',required=True)
        if command=='restore':
            action.add_argument('--output',required=True)
            action.add_argument('--metadata-only',action='store_true')
    args=parser.parse_args();registry=DatasetRegistry(args.registry);now=datetime.now(timezone.utc).isoformat()
    if args.command=='ingest-source':
        media=Path(args.media);probe=_probe(media)
        refs={name.replace('-','_'):artifact_ref(getattr(args,name.replace('-','_')),name.replace('-','_'))
              for name in ('asr','diarization','semantic-timeline','scenes','camera')
              if getattr(args,name.replace('-','_'))}
        row=SourceRecord('source_record_v1',args.source_id,artifact_ref(media,'source_video'),probe['duration'],
                         probe['fps'],[probe['width'],probe['height']] if probe['width'] else None,
                         None,args.source_url,refs,now,{'ingest':'local_cli_v1'})
        registry.append('sources',row);out=row.to_dict()
        registry.register_local_asset(row.media,media)
        for name,ref in refs.items():
            registry.register_local_asset(ref,getattr(args,name))
    elif args.command=='ingest-short':
        media=Path(args.media);probe=_probe(media)
        row=ShortRecord('short_record_v1',args.short_id,args.source_id,artifact_ref(media,'short_video'),
                        probe['duration'],args.origin,args.platform,args.short_url,None,None,'ingested_unanalyzed',
                        now,{'ingest':'local_cli_v1'})
        registry.append('shorts',row);out=row.to_dict()
        registry.register_local_asset(row.media,media)
    elif args.command=='build-example':
        row=build_example_from_artifacts(registry=registry,source_id=args.source_id,short_id=args.short_id,
            story_id=args.story_id,timeline_path=args.timeline,reverse_edit_path=args.reverse_edit,
            validated_gaps_path=args.validated_gaps,framing_plan_path=args.framing_plan,
            review_packet_path=args.review_packet,review_decision_path=args.review_decision,
            render_validation_path=args.render_validation)
        out={'example_id':row.example_id,'schema_version':row.schema_version}
    elif args.command=='import-generated-job':
        row=import_generated_job(registry=registry,job_dir=args.job_dir,candidate_id=args.candidate_id,
            timeline_path=args.timeline,render_path=args.render,render_validation_path=args.render_validation,
            review_packet_path=args.review_packet,framing_plan_path=args.framing_plan,
            recut_analysis_path=args.recut_analysis)
        out={'example_id':row.example_id,'schema_version':row.schema_version}
    elif args.command=='snapshot':
        manifest=snapshot_manifest(registry,dry_run=args.dry_run)
        out={'snapshot_id':manifest['snapshot_id'],'collections':len(manifest['registry_schema_versions']),
             'portable_files':len(manifest['files']),'artifacts':len(manifest['artifacts']),
             'total_bytes':manifest['total_bytes'],'dry_run':args.dry_run}
    elif args.command=='batch-create':
        out=create_batch(registry,batch_id=args.batch_id,source_id=args.source_id,
                         source_media=args.source_media,source_url=args.source_url,notes=args.notes)
    elif args.command=='batch-add-short':
        out=add_short(registry,batch_id=args.batch_id,short_id=args.short_id,media=args.media,url=args.url,
                      origin=args.origin,platform=args.platform,views=args.views,likes=args.likes,
                      comments=args.comments,shares=args.shares,uploaded_at=args.uploaded_at,
                      creator=json.loads(args.creator_json) if args.creator_json else None,
                      notes=args.notes,short_job_dir=args.short_job_dir)
    elif args.command=='batch-build':
        out=build_batch(registry,args.batch_id,source_job_dir=args.source_job_dir,
                        generate_asr=args.generate_asr,vocal_isolation=args.vocal_isolation,
                        local_visual=args.local_visual)
    elif args.command=='batch-list':
        out=list_batches(registry)
    elif args.command in {'backup','verify-backup','restore'}:
        if args.backend=='local':
            if not args.store_root: parser.error('--store-root is required for local backend')
            store=LocalObjectStore(args.store_root)
        else:
            store=AzureBlobObjectStore.from_environment()
        if args.command=='backup':
            out=backup(registry,store,dry_run=args.dry_run,durable_backend=args.backend=='azure')
        elif args.command=='verify-backup':
            manifest=verify_backup(store,args.snapshot_id)
            out={'snapshot_id':manifest['snapshot_id'],'verified':True,
                 'artifacts':len(manifest['artifacts']),'portable_files':len(manifest['files'])}
        else:
            out=restore(store,args.snapshot_id,args.output,artifacts=not args.metadata_only)
            if args.backend=='azure' and not args.metadata_only:
                mark_restore_verified(registry,args.snapshot_id)
    else: out=registry.summary()
    print(json.dumps(out,sort_keys=True))


if __name__=='__main__':
    try:
        main()
    except (ValueError, FileNotFoundError, FileExistsError, RuntimeError) as exc:
        raise SystemExit(f"Dataset Factory: {exc}") from None
