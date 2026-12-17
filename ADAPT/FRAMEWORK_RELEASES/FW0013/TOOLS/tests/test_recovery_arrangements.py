"""FLC-016 synthetic installations only. All authority responses are test data."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from fixtures import FRAMEWORK, distribution
import test_recovery_operational as operating
import test_recovery_continuity as continuity


class ArrangementCases:
    setUp = operating.OperationalAcceptance.setUp
    context_request = continuity.ContinuityCases.context_request
    structural_request = operating.OperationalAcceptance.structural_request
    normal_entry = operating.OperationalAcceptance.normal_entry

    def configure(self, shared):
        # The fixture starts as a complete disposable standalone installation.
        # Construct the shared form BEFORE any approval, claim or review.
        m = self.m
        self.assertTrue(self.root.is_relative_to(operating.QUALIFICATION))
        if shared:
            from adapt_mcp.shared_instance import selection
            trusted = selection('SHARED_RUNTIME', 'EXPLICIT_OPERATOR_SELECTION')
            path = self.root / m.BINDING
            path.write_bytes(m.rt._encoded(trusted))
            self.host.record['framework_binding'] = trusted
            hashes = self.host.record['installed_hashes']
            hashes[m.BINDING] = m.pre.digest(path.read_bytes())
            for ref in (m.INITIALIZER, m.GATES):
                (self.root / ref).unlink()
                del hashes[ref]
        self.assertTrue(distribution.distribute(FRAMEWORK, self.root, verify=True)['verified'])
        self.assertEqual(m.op.state(self.root)['DeploymentMode'], self.mode)

    def sequence(self, shared):
        self.configure(shared)
        m = self.m
        sibling = self.root.parent / 'sibling'
        sibling.mkdir()
        (sibling / 'owner.md').write_bytes(b'Another project')
        # An instance-local customization and unresolved incident must survive.
        (self.root / '14_MEMORY_BANK/NOTES.md').write_bytes(b'Local note: incident remains open.\n')
        request = self.structural_request()
        self.normal_entry()
        responses = self.decisions
        reviews = []

        def capture(review):
            reviews.append(review['plan_sha256'])
            return responses(review)

        self.decisions = capture
        sibling_before = m.snapshot(sibling)
        baseline = m.snapshot(self.root)
        original_rows = (self.root / m.pre.BLOCKERS).read_bytes().splitlines()
        evidence = []
        for kind in ('STRUCTURAL', 'CONTEXT'):
            if kind == 'CONTEXT':
                request = self.context_request()
            before = m.snapshot(self.root)
            plan = self.entry.preview(request)
            self.assertIn(self.host.record['framework_binding']['resolutionMode'], plan['text'])
            self.assertIn(m.FW12_GATES, plan['text'])
            self.assertEqual(before, m.snapshot(self.root))
            self.assertEqual(plan['request']['kind'], kind)
            if evidence:
                self.assertNotEqual(plan['plan_sha256'], reviews[0])
                self.assertNotEqual(plan['authorization_binding'], first_binding)
                # The first response must fail even when presented to the second action.
                self.decisions = lambda _: responses(first_plan)
                denied = self.entry.execute(plan)
                self.assertEqual(denied['status'], 'REFUSED', denied)
                self.assertEqual(m.snapshot(self.root), before)
                self.assertEqual(m.snapshot(self.ledger), first_history)
                self.decisions = capture
            else:
                first_plan = plan
                first_binding = plan['authorization_binding']
            result = self.entry.execute(plan)
            self.assertEqual(result['recovery_status'], 'RECOVERY_VALIDATED', result)
            self.assertEqual(result['action'], 'STOP')
            self.assertFalse(result['operational_authority'])
            after = m.snapshot(self.root)
            self.assertEqual(after, result['final_hashes'])
            self.assertEqual(after, self.entry.audit(result['claim'])['final_hashes'])
            changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
            self.assertEqual(changed, sorted(f['path'] for f in plan['files']))
            if kind == 'STRUCTURAL':
                self.assertEqual(changed, [m.pre.BLOCKERS])
                new_rows = (self.root / m.pre.BLOCKERS).read_bytes().splitlines()
                self.assertEqual(sorted(original_rows), sorted(new_rows))
                first_history = m.snapshot(self.ledger)
            else:
                self.assertEqual(m.op.table(m.op.text(self.root, m.pre.INDEX),
                                            'Index', ['Status'])[-1]['Status'], 'ARCHIVED')
                self.assertEqual(len(changed), 6)
                self.assertTrue(first_history.items() <= m.snapshot(self.ledger).items())
            self.assertEqual(sibling_before, m.snapshot(sibling))
            self.assertEqual(m.op.state(self.root)['Blocked'], 'YES')
            self.assertIn('| OPEN |', (self.root / m.pre.BLOCKERS).read_text())
            evidence.append(dict(kind=kind, plan=plan['plan_sha256'], changed=changed,
                                 claim=result['claim'], journal=result['journal'],
                                 status=result['recovery_status'], action=result['action']))
        self.assertEqual(reviews, [x['plan'] for x in evidence])
        self.assertEqual(len(set(reviews)), 2)
        with self.assertRaises(m.op.Problem):
            m.op.prompt_next(self.root)
        self.assertTrue(self.entry.audit(evidence[0]['claim'])['current_state_checked'])
        self.assertTrue(distribution.distribute(FRAMEWORK, self.root, verify=True)['verified'])
        report = dict(mode=self.mode, binding=self.host.record['framework_binding'],
                      synthetic=True, identity=self.host.record['target'], ordinaryExecution=False,
                      priorResponseRejected=True, preservedHistory=True, siblingUnchanged=True,
                      reviews=reviews, actions=evidence, before=baseline, after=m.snapshot(self.root))
        (self.root.parent / 'qualification.json').write_bytes(m.rt._encoded(report))

    def test_standalone_sequence(self):
        self.sequence(False)

    def test_shared_refused(self):
        path=self.root/self.m.BINDING
        record=json.loads(path.read_bytes())
        record['resolutionMode']='SHARED_RUNTIME'
        path.write_bytes(self.m.rt._encoded(record))
        self.host.record['framework_binding']=record
        with self.assertRaisesRegex(ValueError,'UNSUPPORTED_RESOURCE_ARRANGEMENT'):
            self.entry._installation(self.host.scope['target'])
        with self.assertRaisesRegex(ValueError,'exact standalone'):
            distribution.distribute(FRAMEWORK,self.root,verify=True)


class ModeA(ArrangementCases, unittest.TestCase):
    mode = 'MODE_A_EXISTING_SOLUTION'


class ModeB(ArrangementCases, unittest.TestCase):
    mode = 'MODE_B_REQUIREMENTS_ONLY'


class Refusals(unittest.TestCase):
    setUp = ArrangementCases.setUp
    configure = ArrangementCases.configure
    structural_request = ArrangementCases.structural_request
    context_request = ArrangementCases.context_request
    mode = 'MODE_B_REQUIREMENTS_ONLY'

    def test_standalone_trust_and_inventory(self):
        record=self.host.record
        m=self.m
        target=record['target']
        path=self.root/m.BINDING
        before=path.read_bytes()
        for key in ('framework_binding','resource_manifest','installed_hashes'):
            original=record.pop(key)
            with self.assertRaises((ValueError,KeyError)):
                self.entry._installation(target)
            record[key]=original
        for change in (dict(resourceManifestSha256='0'*64),dict(runtimeCapabilities=[]),
                       dict(frameworkVersion='ADAPT-FW-0012')):
            path.write_bytes(m.rt._encoded(dict(record['framework_binding'],**change)))
            record['installed_hashes'][m.BINDING]=m.pre.digest(path.read_bytes())
            with self.assertRaisesRegex(ValueError,'INSTANCE_BINDING_MISMATCH'):
                self.entry._installation(target)
        path.write_bytes(before)
        record['installed_hashes'][m.BINDING]=m.pre.digest(before)
        data=record['resource_manifest']
        record['resource_manifest']=data+' '
        with self.assertRaisesRegex(ValueError,'INCOMPATIBLE_FRAMEWORK_BINDING'):
            self.entry._installation(target)
        record['resource_manifest']=data
        hashes=record['installed_hashes']
        del hashes['TOOLS/adapt.py']
        with self.assertRaisesRegex(ValueError,'INSTALLATION_INVENTORY_REQUIRED'):
            self.entry._installation(target)

    def test_standalone_no_fallback(self):
        self.configure(False)
        target = self.host.record['target']
        with patch.dict(sys.modules, {'adapt_mcp': None, 'adapt_mcp.shared_instance': None}):
            self.entry._installation(target)
            gate = self.root / self.m.GATES
            data = gate.read_bytes()
            gate.unlink()
            with self.assertRaisesRegex(ValueError, 'LOCAL_GATES_REQUIRED'):
                self.entry._installation(target)
            gate.write_bytes(data + b'changed')
            with self.assertRaisesRegex(ValueError, 'GOVERNING_RESOURCE_MISMATCH'):
                self.entry._installation(target)
            gate.write_bytes(data)
            self.entry._installation(target)

    def test_standalone_approval_and_binding_drift(self):
        self.configure(False)
        request = self.structural_request()
        plan = self.entry.preview(request)
        original = self.m.snapshot(self.root)

        def refuse():
            before = self.m.snapshot(self.root)
            result = self.entry.execute(plan)
            self.assertEqual(result['status'], 'REFUSED', result)
            self.assertEqual(self.m.snapshot(self.root), before)
            self.assertEqual(self.m.snapshot(self.ledger), {})

        def expire(auth):
            auth['human_authorization']['expires_at'] = auth['human_authorization']['not_before']
            return auth

        def wrong(auth):
            auth['human_authorization']['approvals'].pop()
            return auth

        for self.host.alter in (expire, wrong):
            refuse()
        self.host.alter = lambda a: a
        binding = self.root / self.m.BINDING
        raw = binding.read_bytes()
        binding.write_bytes(raw+b' ')
        refuse()
        binding.write_bytes(raw)
        gate=self.root/self.m.GATES
        saved=gate.read_bytes()
        gate.write_bytes(saved+b'drift')
        refuse()
        gate.write_bytes(saved)
        self.host.record['target'] = dict(self.host.record['target'], identity='Sibling')
        refuse()
        self.assertEqual(original, self.m.snapshot(self.root))

    def test_standalone_interrupted_claim_cannot_resume(self):
        self.configure(False)
        plan = self.entry.preview(self.structural_request())

        def interrupt(event, sequence):
            if event == 'after_replace':
                raise ValueError('SYNTHETIC_INTERRUPTION')

        with patch.object(self.m, '_checkpoint', side_effect=interrupt):
            result = self.entry.execute(plan)
        self.assertEqual(result['status'], 'INTERRUPTED', result)
        self.assertTrue(Path(result['claim']).is_file())
        ledger = self.m.snapshot(self.ledger)
        current = self.m.snapshot(self.root)
        self.assertEqual(self.entry.execute(plan)['status'], 'REFUSED')
        self.assertEqual(self.entry.execute(self.entry.preview(self.context_request()))['status'], 'REFUSED')
        self.assertEqual(ledger, self.m.snapshot(self.ledger))
        self.assertEqual(current, self.m.snapshot(self.root))

