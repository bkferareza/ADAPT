"""Process restart qualification. No human credentials or live target selector."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import fixtures
import test_framework_adoption as old
import test_recovery_operational as ops

FW = fixtures.FRAMEWORK
sys.path.insert(0,str(FW/'TOOLS'))
sys.path.insert(0,str(FW/'VALIDATION'))
import framework_deployment as dep
R = ops.load(FW)
V13="ADAPT-FW-0014"
V11,V12 = 'ADAPT-FW-0011','ADAPT-FW-0012'
LAB = FW.parent/'restart'
ROLES = {'Human Framework Maintainer':'Synthetic Maintainer','Human Director':'Synthetic Director'}


def read(path):
    return json.loads(path.read_bytes())


def write(path,data):
    dep.seal(path,dep.encode(data))


def identity(root,version,patch):
    binding = read(root/dep.BIND) if version in (V12,V13) else dict(frameworkVersion=version,resolutionMode='STANDALONE')
    return dict(version=version,release=version,patch=patch,binding=binding,image=dep.digest(dep.encode(R.snapshot(root))))


class Synthetic:
    evidence_class = 'TECHNICAL_TEST'

    def __init__(self,base,stop=None):
        self.base,self.stop=base,stop

    def admit(self,report,old,new):
        return read(self.base/'admission')

    def trusted(self,key,folder):
        return folder==self.base/'case' and key==(self.base/'review').read_text()

    def review(self,plan,request):
        return dict(request,reference='Synthetic-'+request['observation'])

    def prior(self,data,key):
        return json.loads(data)['review']==key

    def current(self,response):
        return response['class']==self.evidence_class

    def validate_destination(self,path,dst,after):
        return identity(path,dst['version'],dst['patch'])==dst

    def verify(self,plan,root):
        if plan['destination']['version']==V13:
            fixtures.distribution.distribute(FW,root,verify=True)
        return old.inventory(root) == dict(plan['after'], **{dep.OWNER:old.digest((root/dep.OWNER).read_bytes())})

    def accepted(self,ref,installation):
        return ref['sha256'] in installation['deployment_history']

    def checkpoint(self,label):
        if label==self.stop:
            os._exit(73)


def anchor(p):
    return {'class':'TECHNICAL_TEST','review':dep.digest(dep.encode(p)),
            'source':p['source'],'destination':p['destination']}


def installation(p,ref):
    return dict(evidence_class='TECHNICAL_TEST',deployment_history={ref['sha256']:anchor(p)},
                framework_transitions=[ref], deployment_identity=p['destination'],
                framework_binding=p['destination']['binding'],version=p['destination']['version'],
                installed_hashes={'TOOLS/MANIFEST.json':p['after']['TOOLS/MANIFEST.json']})


def reopen(base,stop=None):
    dep.need(base.resolve().parent==LAB and base.name.startswith('test-'),'fixture')
    return dep.Deployment(R,Synthetic(base,stop),base/'case',read(base/'approved'))


def child(base,stop):
    op=reopen(base,stop)
    if (op.folder/'receipt').exists():
        op.handback(installation(op.p,op.reference()))
    else:
        op.run(reconcile=(op.folder/'approval.json').exists())


class Restart(unittest.TestCase):
    def setUp(self):
        LAB.mkdir(exist_ok=True)
        self.base=Path(tempfile.mkdtemp(dir=LAB,prefix='test-'))
        self.root=self.base/'instance'
        self.ledger=self.base/'ledger'
        self.ledger.mkdir()

    def prepare(self,src,dst,source,destination,n):
        base=Path(tempfile.mkdtemp(dir=LAB,prefix='test-'))
        (base/'case').mkdir()
        report=dep.assess(R,self.root,self.ledger)
        write(base/'admission',dict(report,roles=ROLES,scope='Qualification',executor='Test',
              gates=['Synthetic'],exclusive=True,source=source,destination=destination,
              **{'class':'TECHNICAL_TEST'}))
        plan=dep.plan(R,Synthetic(base),self.root,self.ledger,src,dst,
             f'| DEC-{n} | Deployment | Trial | Director | 2026-12-17 | Framework | Hold | ACTIVE | Test |')
        write(base/'approved',plan)
        (base/'review').write_text(dep.digest(dep.encode(plan)))
        return base,plan

    def sequence(self,base,p,stop):
        result=subprocess.run([sys.executable,'-B',__file__,str(base),stop],timeout=120)
        self.assertEqual(result.returncode,73,stop)
        write(base/('observed-'+stop),dict(exit=result.returncode,stop=stop))
        if (self.root/dep.OWNER).exists():
            from supporting_modules import operation_guard
            with self.assertRaises(operation_guard.GuardError):
                operation_guard.check(self.root)

    def test_restart(self):
        src,dst=self.base/'issued',self.base/'patched'
        fx=old.module(FW.parents[1]/'12/ADAPT/TOOLS/tests/fixtures.py')
        fx.fresh_instance(src)
        fixtures.fresh_instance(dst)
        shutil.copytree(src,self.root)
        base,p=self.prepare(src,dst,identity(src,V12,'issued'),identity(dst,V13,'candidate'),927)
        events=['approval.json','plan.json','backup.json']+[f'stage-{i}' for i in range(len(p['changes']))]+['owner','intent']
        for i in range(len(p['changes'])):
            events.extend([f'intent-{i}',f'write-{i}',f'done-{i}'])
        events+=['validated','receipt','handback','release']
        for event in events:
            for side in ('before','after'):
                self.sequence(base,p,side+'-'+event)
        op=reopen(base)
        ref=op.reference()
        with self.assertRaises(ValueError):
            op.run(reconcile=True)
        self.assertFalse(op.owner.exists())
        R.recovery_continuity(p['before'],R.snapshot(self.root),installation(p,ref),p['target'],self.ledger)
        write(base/'verified',dict(ref=ref,stops=len(events)*2))

    def test_shared_upgrade(self):
        src,dst=self.base/'issued',self.base/'shared'
        fx=old.module(FW.parents[1]/'12/ADAPT/TOOLS/tests/fixtures.py')
        fx.fresh_instance(src)
        fixtures.fresh_instance(dst)
        shutil.copytree(src,self.root)
        binding=read(dst/dep.BIND)
        binding['resolutionMode']='SHARED_RUNTIME'
        (dst/dep.BIND).write_bytes(dep.encode(binding))
        before=R.snapshot(self.root)
        with self.assertRaisesRegex(ValueError,'standalone only'):
            self.prepare(src,dst,identity(src,V12,'issued'),identity(dst,V13,'candidate'),930)
        self.assertEqual(R.snapshot(self.root),before)

    def test_chain(self):
        src,mid,dst=[self.base/k for k in ('issued','patch','candidate')]
        fx=old.module(FW.parents[1]/'12/ADAPT/TOOLS/tests/fixtures.py')
        fx.fresh_instance(src)
        shutil.copytree(src,self.root)
        shutil.copytree(src,mid)
        registry=mid/'15_COMMANDS_AND_DRIVERS/COMMAND_REGISTRY.md'
        registry.write_bytes(registry.read_bytes()+b'\n<!-- synthetic continuity patch -->\n')
        fixtures.fresh_instance(dst)
        first=identity(src,V12,'issued')
        second=identity(mid,V12,'qualification-only')
        third=identity(dst,V13,'candidate')
        refs=[]
        history={}
        for i,(a,b,x,y) in enumerate(((src,mid,first,second),(mid,dst,second,third))):
            base,p=self.prepare(a,b,x,y,928+i)
            if not i:
                initial=p['before']
            op=reopen(base)
            ref=op.run()
            refs.append(ref)
            rec=installation(p,ref)
            history.update(rec['deployment_history'])
            op.handback(rec)
        rec.update(framework_transitions=refs,deployment_history=history)
        final=R.snapshot(self.root)
        self.assertEqual(R.recovery_continuity(initial,final,rec,p['target'],self.ledger)['transitions'],2)
        for wrong in (refs[::-1],refs[:1],refs[1:],refs+refs):
            with self.assertRaises(ValueError):
                R.recovery_continuity(initial,final,dict(rec,framework_transitions=wrong),p['target'],self.ledger)
        with self.assertRaises(ValueError):
            R.framework_transition(refs[0],p['target'],self.ledger,installation=dict(rec,evidence_class='HUMAN_SUPERVISED'))
        write(self.base/'verified',dict(refs=refs,history=history))


if __name__=='__main__':
    child(Path(sys.argv[1]),sys.argv[2])

