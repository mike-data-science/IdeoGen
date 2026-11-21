"""Operational entry point: python -m ideogen_pipeline.video_intelligence.automated.cli."""
import argparse
import json
import os
from pathlib import Path
from .store import CollectionStore
from .engine import CollectionEngine
from ... import config
from ...dataset_factory.registry import DatasetRegistry


def runtime(db=None,registry=None):
    return CollectionEngine(CollectionStore(db or config.db_path()),DatasetRegistry(registry or
        os.environ.get('IDEOGEN_DATASET_REGISTRY',str(Path(__file__).resolve().parents[4]/'data/dataset_registry/ideogen_dataset'))))


def load_config(path):
    value=json.loads(Path(path).read_text())
    for row in value.get('inputs',[]):
        text=row.get('value') or ''
        if text.startswith('${') and text.endswith('}'):
            variable=text[2:-1]
            if not os.environ.get(variable):raise ValueError('Set '+variable+' to the verified public channel URL')
            row['value']=os.environ[variable]
    return value


def work(engine,only=None):
    result=[]
    while True:
        pending=[c for c in engine.store.list() if (only is None or c['collection_id'] in only) and (c['status'] in {'QUEUED','RUNNING'} or engine.store.pending_acquisitions(c['collection_id']) and c['status']!='PAUSED')]
        if not pending:break
        c=pending[-1];cid=c['collection_id']
        choice=engine.scheduled_stage(cid)
        r=engine.run(cid,item_ids=[choice['item_id']],max_steps=1) if choice else engine.run(cid)
        result.append(r)
        if r.get('status')=='QUEUED':break
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description='Resumable public Video Intelligence collections')
    parser.add_argument('--db',type=Path); parser.add_argument('--registry',type=Path)
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('work')
    sub.add_parser('snapshot').add_argument('--output',type=Path,required=True)
    sub.add_parser('restore-metadata').add_argument('--manifest',type=Path,required=True)
    create=sub.add_parser('create');create.add_argument('--config',type=Path,required=True)
    create.add_argument('--max-items',type=int);create.add_argument('--since');create.add_argument('--platform',choices=['instagram','tiktok','youtube'])
    for name in ['discover','dry-run','start','pause','resume','retry','status','report','import']:
        cmd=sub.add_parser(name);cmd.add_argument('collection_id')
        if name=='discover':cmd.add_argument('--refresh',action='store_true',help='Fetch public catalog metadata, never media')
        if name=='import':cmd.add_argument('--manifest',type=Path,required=True)
    args=parser.parse_args(argv);engine=runtime(args.db,args.registry)
    try:
        if args.command=='snapshot':
            from .portability import snapshot
            result=snapshot(engine);args.output.write_text(json.dumps(result,indent=2)+'\n')
        elif args.command=='restore-metadata':
            from .portability import restore_metadata
            result=restore_metadata(engine,json.loads(args.manifest.read_text()))
        elif args.command=='work':
            result=work(engine)
        elif args.command=='create':
            value=load_config(args.config);policy=value.setdefault('policy',{})
            for key in ['max_items','since','platform']:
                if getattr(args,key) is not None:policy[key]=getattr(args,key)
            result=engine.store.create(value)
        elif args.command=='discover':result=engine.discover(args.collection_id,refresh=args.refresh)
        elif args.command=='dry-run':result=engine.dry_run(args.collection_id)
        elif args.command in {'status','report'}:result=engine.store.report(args.collection_id)
        elif args.command=='pause':result=engine.store.command(args.collection_id,'pause')
        elif args.command=='import':
            from .migration import import_cached_pair
            result=[import_cached_pair(engine,args.collection_id,row) for row in json.loads(args.manifest.read_text())['items']]
        else:
            engine.store.command(args.collection_id,args.command)
            result=work(engine,{args.collection_id})
    except (ValueError,KeyError,OSError) as error:
        parser.exit(1,str(error)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
