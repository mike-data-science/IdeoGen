"""Compare JUnit failures without concealing known failures or new IDs."""
import argparse
import json
import xml.etree.ElementTree as ET
from pathlib import Path


def failures(path):
    root=ET.parse(path).getroot();out={}
    for case in root.iter('testcase'):
        for tag in ('failure','error'):
            node=case.find(tag)
            if node is not None:
                key=case.get('classname','')+'::'+case.get('name','')
                out[key]={'kind':tag,'message':node.get('message',''),'detail':node.text or ''}
    for suite in root.iter('testsuite'):
        for node in suite.findall('error'):
            out['collection::'+suite.get('name','')+'::'+node.get('message','')]={'kind':'error','detail':node.text or ''}
    return out


def main():
    parser=argparse.ArgumentParser();parser.add_argument('baseline');parser.add_argument('current');parser.add_argument('--json')
    args=parser.parse_args();before,after=failures(args.baseline),failures(args.current)
    result={'known_failure_ids':sorted(before),'remaining_known_ids':sorted(set(before)&set(after)),
            'resolved_ids':sorted(set(before)-set(after)),'new_failing_ids':sorted(set(after)-set(before))}
    if args.json:Path(args.json).write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2));return int(bool(result['new_failing_ids']))

if __name__=='__main__':raise SystemExit(main())
