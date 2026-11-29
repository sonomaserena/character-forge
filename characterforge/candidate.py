"""Read-only candidate replay against the pinned Workshop and recorded baseline."""
import argparse
import json
from pathlib import Path
import subprocess
import struct
import sys
import tempfile

from .meshops import GLB, require, sha


def samples(detail):
    rows={('motion',k,0):v for k,v in detail['motions'].items()}
    for k,steps in detail['transitions'].items():
        for i,v in enumerate(steps,1): rows[('transition',k,i)]=v
    if 'rest' in detail: rows[('rest','rest',0)]=detail['rest']
    return rows


def compare(before,after):
    a,b=map(samples,(before,after)); missing=sorted(a.keys()-b.keys()); extra=sorted(b.keys()-a.keys())
    regressions=[]; improvements=[]; changes=[]
    for key in sorted(a.keys()&b.keys()):
        old,new=a[key],b[key]; delta={}
        for metric in ('stretched','crushed','leaked'):
            if old.get(metric) is not None and new.get(metric) is not None:
                delta[metric]=new[metric]-old[metric]
        row={'sample':key,'before_pass':old['pass'],'after_pass':new['pass'],'count_delta':delta}
        if old['pass'] and not new['pass']: regressions.append(key)
        if not old['pass'] and new['pass']: improvements.append(key)
        if old!=new: changes.append(row)
    return {'same_samples':not missing and not extra,'missing':missing,'extra':extra,'newly_failed':regressions,'newly_passed':improvements,'changed_samples':changes,'scope':'pose/transition counts and pass flags; inspect complete attachments and props in the replay'}


def profile(raw):
    g=GLB(raw).doc
    require(len(g['meshes'])==1 and len(g['meshes'][0]['primitives'])==1 and len(g['skins'])==1,'Workshop body replay only supports one mesh, primitive and skin')
    nodes=[n for n in g['nodes'] if 'mesh' in n]
    require(len(nodes)==1 and nodes[0].get('skin')==0 and nodes[0]['mesh']==0,'ambiguous skinned body node')


def evaluate(case_id,client,source,expected,poses):
    from . import astral
    from .cli import ROOT, snapshot, canonical, digest
    from . import cli
    cases={c['case_id']:c for c in json.loads((ROOT/'docs/foundation/cases.json').read_bytes())['cases']}
    case=cases[case_id]; client=client.resolve(); source=source.resolve()
    require(not source.is_relative_to(client),'candidate must be outside client checkout')
    raw=source.read_bytes(); require(sha(raw)==expected,'candidate SHA-256 mismatch'); profile(raw)
    report={'case':case_id,'revision':case['revision'],'candidate_sha256':expected,'baseline_sha256':case['model_sha256'],'inputs':{},'missing':[],'unmeasured':['visual review','runtime/device','release approval'],'runner':{p.name:sha(p.read_bytes()) for p in (Path(__file__),Path(cli.__file__),Path(astral.__file__),Path(__file__).with_name('pose_worker.py'))}}
    baseline=json.loads((ROOT/'benchmarks'/f'{case_id}.json').read_bytes()); bid=baseline.pop('report_id')
    require(digest(canonical(baseline))==bid and baseline['case']==case_id and baseline['revision']==case['revision'] and baseline['operation']=='evaluate' and baseline['expected_model']==case['model_sha256'] and not baseline['missing'],'baseline report integrity mismatch')
    with tempfile.TemporaryDirectory() as td:
        scratch=Path(td); snapshot(client,case,scratch,report)
        require(not report['missing'],'pinned client inputs missing')
        require(baseline['inputs']==report['inputs'],'baseline input hashes differ')
        model=scratch/case['path']; model.write_bytes(raw)
        for name in ('manifest.json','check-final.txt'):
            p=model.parent/name
            if p.exists(): p.unlink()
        cmd=[sys.executable,'-IB',str(Path(astral.__file__).resolve()),'evaluate']
        run=subprocess.run(cmd,cwd=td,input=canonical(case),capture_output=True,timeout=600,check=True)
        result,status=json.loads(run.stdout)
        if 'structure' in result: require(result['structure']['file']['sha256']==expected,'candidate replay digest mismatch')
        report.update(status=status,measurements=result,baseline_report_id=bid)
        if 'replay' in result:
            report['comparison']=compare(baseline['measurements']['replay']['detail'],result['replay']['detail'])
            if not report['comparison']['same_samples'] and status!='fail': report['status']='incomplete'
        elif status!='fail': report['status']='incomplete'
        if poses:
            command=[sys.executable,'-IB',str(Path(__file__).with_name('pose_worker.py').resolve())]
            payload={'case':case,'poses':poses}
            run=subprocess.run(command,cwd=td,input=canonical(payload),capture_output=True,timeout=600,check=True)
            report['localized']=json.loads(run.stdout)
    report['report_id']=digest(canonical(report)); return report


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--case',required=True); p.add_argument('--client',required=True,type=Path); p.add_argument('--candidate',required=True,type=Path); p.add_argument('--sha256',required=True); p.add_argument('--pose',action='append',default=[]); a=p.parse_args()
    try:
        report=evaluate(a.case,a.client,a.candidate,a.sha256,a.pose); print(json.dumps(report,sort_keys=True,allow_nan=False)); return {'pass':0,'fail':2,'incomplete':3}[report['status']]
    except (ValueError,KeyError,TypeError,IndexError,OSError,struct.error,subprocess.SubprocessError) as e:
        print(json.dumps({'status':'incomplete-or-refused','reason':str(e)})); return 4


if __name__=='__main__': raise SystemExit(main())
