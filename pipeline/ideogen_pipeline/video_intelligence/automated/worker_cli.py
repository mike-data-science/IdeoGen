"""Server-local operator commands. Uses the existing jobs DB, never browser credentials."""
import argparse
import json
from .cli import runtime
from .acquisition import AcquisitionCoordinator


def main(argv=None):
    p=argparse.ArgumentParser(description='Laptop acquisition operator commands (run on Azure)')
    sub=p.add_subparsers(dest='command',required=True)
    pair=sub.add_parser('pairing');pair.add_argument('--name',required=True);pair.add_argument('--collection',action='append',required=True)
    for name in ('route-to-worker','worker-status','retry-worker-failures'):
        s=sub.add_parser(name);s.add_argument('collection_id')
        if name!='worker-status':
            s.add_argument('--item-id',action='append');s.add_argument('--platform',choices=['youtube','instagram','tiktok']);s.add_argument('--preview',action='store_true')
    for name in ('revoke','rotate'):
        s=sub.add_parser(name);s.add_argument('worker_id')
    cleanup=sub.add_parser('cleanup-uploads');cleanup.add_argument('--older-than-days',type=int,default=7)
    args=p.parse_args(argv);e=runtime();c=AcquisitionCoordinator(e.store)
    if args.command=='pairing':
        print('One-time code (10 minutes; paste into laptop pairing prompt):\n'+c.pairing(args.name,args.collection));return
    if args.command in {'revoke','rotate'}:result=c.worker_action(args.worker_id,args.command)
    elif args.command=='worker-status':result=c.status(args.collection_id)
    elif args.command=='cleanup-uploads':
        import time
        if args.older_than_days<1:raise ValueError('Minimum cleanup age is one day')
        active={j['job_id'] for col in e.store.list() for j in c.jobs(col['collection_id']) if j['status'] not in {'COMPLETE','FAILED','UNAVAILABLE','UNSUPPORTED'}}
        removed=[]
        for path in (e.work/'worker_uploads').glob('acquire_*.part'):
            if path.stem not in active and time.time()-path.stat().st_mtime>args.older_than_days*86400:path.unlink();removed.append(path.name)
        result={'removed':removed}
    else:result=c.route(args.collection_id,item_ids=args.item_id,platform=args.platform,retry=args.command=='retry-worker-failures',preview=args.preview)
    # Worker auth hashes, pairing codes and lease tokens never appear in status reports.
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
