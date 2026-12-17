"""Bounded synthetic transition qualification. No live target selector."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import unittest

import fixtures
import test_recovery_operational as ops
import test_recovery_continuity as history


FW = fixtures.FRAMEWORK
LAB = FW.parent.parent
GATE = '15_COMMANDS_AND_DRIVERS/HUMAN_APPROVAL_GATES.md'
INIT = 'TOOLS/supporting_modules/__init__.py'
BIND = '.adapt-framework.json'
DEC = '02_DIRECTOR_LANE/DECISION_LOG.md'
OWNER = '.adapt-operations/OWNER.json'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()


def persist(path, data):
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def image(root):
    out = {}
    for p in root.rglob('*'):
        st = p.lstat()
        require(not p.is_symlink() and not getattr(st, 'st_file_attributes', 0) & 1024, 'alias')
        if p.is_file():
            require(st.st_nlink == 1, 'linked')
            out[p.relative_to(root).as_posix()] = p.read_bytes()
    return out


def hashes(data):
    return {k:digest(v) for k,v in data.items()}


def inventory(root):
    return hashes(image(root))


def module(path):
    spec = importlib.util.spec_from_file_location('issued', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Adoption(unittest.TestCase):
    mode = 'MODE_B_REQUIREMENTS_ONLY'
    context_request = history.ContinuityCases.context_request
    structural_request = ops.OperationalAcceptance.structural_request

    def qualify(self, tag, shared=False, interrupt=False):
        import test_deployment_restart as runner
        old = LAB/tag/'ADAPT'
        for base in (old, FW, LAB/'12'/'ADAPT'):
            self.assertTrue(inventory(base)==json.loads((base.parent/'image.json').read_bytes()))
        fx = module(old/'TOOLS/tests/fixtures.py')
        legacy = module(old/'TOOLS/tests/test_recovery_operational.py')
        legacy.fresh_instance = fx.fresh_instance
        legacy.OperationalAcceptance.setUp(self)
        persist(self.root/'14_MEMORY_BANK/local.md', b'Local customization')
        persist(self.root/'06_HANDOFFS/ARCHIVE/HO-916.md',
                b'# HO-916\nSTATUS: CONSUMED\nHistorical only. CP-916. No dispatch.\n')
        persist(self.root/'10_CONTEXT_ECONOMY/CONTEXT_SUMMARIES/CS-916.md',
                b'# CS-916\nArchived CP-916 for HO-916. Superseded.\n')
        for field in ('ids','writes','completion'):
            value = json.dumps(self.f.packet[field])
            self.f.packet[field] = json.loads(value.replace('HO-001','HO-917').replace('CP-001','CP-917'))
        dec = self.root/DEC
        dec.write_bytes(dec.read_bytes().replace(b'\n## Status Values',
            b'| DEC-916 | Preserve | History | Fixture | 2026-10-15 | Source | NONE | ACTIVE | Prior |\n\n## Status Values'))
        prior = self.entry.preview(self.structural_request())
        result = self.entry.execute(prior)
        self.assertEqual(result['status'],'TECHNICAL_EXECUTION_ACCEPTED',result)
        claim = result['claim']
        self.entry.audit(claim)
        stale = self.host.authorization
        pending = self.entry.preview(self.context_request())
        before = image(self.root)
        a,b = self.root.parent/'old',self.root.parent/'new'
        fx.fresh_instance(a,mode=self.mode)
        fixtures.fresh_instance(b,mode=self.mode)
        host = ops.TestHost(ops.load(b),b,self.ledger)
        runner.LAB.mkdir(exist_ok=True)
        base,plan=runner.Restart.prepare(self,a,b,runner.identity(a,runner.V12,'issued'),
                                          runner.identity(b,runner.V13,'candidate'),917)
        op=runner.reopen(base)
        ref=op.run()
        rec=runner.installation(plan,ref)
        op.handback(rec)
        after=image(self.root)
        self.assertEqual(before[DEC],b''.join(line for line in after[DEC].splitlines(True)
                                              if not line.startswith(b'| DEC-917 |')))
        for k in before:
            if k.startswith(('01_SOURCE_TRUTH/','06_HANDOFFS/','14_MEMORY_BANK/')) or k.endswith('BLOCKER_REGISTER.md'):
                self.assertEqual(before[k],after[k])
        self.m=ops.load(self.root)
        host.root=self.root
        host.module=self.m
        host.scope['target']=plan['target']
        r=host.record
        rec.pop('installed_hashes')
        r.update(rec,target=plan['target'])
        stops=[]
        self.host = host
        self.entry = self.m.MaintenanceEntry(host)
        self.entry.audit_historical(claim)
        self.entry.audit(claim)
        with self.assertRaises(ValueError):
            self.m.framework_transition(ref,plan['target'],self.ledger,
                installation=dict(r,deployment_history={ref['sha256']:dict(r['deployment_history'][ref['sha256']],review='0'*64)}))
        with self.assertRaises(ValueError):
            self.m.framework_transition(ref,plan['target'],self.ledger,
                installation=dict(r,evidence_class='HUMAN_SUPERVISED'))
        refusal = self.entry.execute(pending)
        self.assertNotEqual(refusal['status'],'TECHNICAL_EXECUTION_ACCEPTED')
        self.request = self.context_request()
        fresh = self.entry.preview(self.request)
        host.alter = lambda a: stale
        refused = self.entry.execute(fresh)
        self.assertNotEqual(refused['status'],'TECHNICAL_EXECUTION_ACCEPTED')
        self.assertTrue(image(self.root)==after)
        host.alter = lambda a:a
        fresh = self.entry.preview(self.context_request())
        current = self.entry.execute(fresh)
        self.assertEqual(current['status'],'TECHNICAL_EXECUTION_ACCEPTED',current)
        self.entry.audit(current['claim'])
        self.entry.audit_historical(claim)
        persist(self.root.parent/'qualified.json',encode(dict(prior=result,post=current,
             stalePlan=refusal,staleApproval=refused,receipt=ref,interruptions=stops)))

    def test_upgrade(self):
        self.qualify('12')


class ExistingSolution(Adoption):
    mode='MODE_A_EXISTING_SOLUTION'
