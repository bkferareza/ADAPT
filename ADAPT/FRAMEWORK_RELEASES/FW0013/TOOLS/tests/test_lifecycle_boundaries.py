"""Synthetic entry characterization. Run with installed adapt-mcp 0.3.0.
No fixture represents real approval. Never point these cases at a live instance.
"""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import contextmanager

from fixtures import FRAMEWORK, distribution, framework_version
import test_recovery_continuity as continuity
from adapt_mcp.scaffold import Scaffold, ScaffoldError
from adapt_mcp.shared_instance import selection, instance_selection
from adapt_mcp.access import AccessError

sys.path.insert(0, str(FRAMEWORK / 'TOOLS'))
from supporting_modules import operation_guard as guard

USE = 'EXPLICIT_OPERATOR_SELECTION'
GATE = '15_COMMANDS_AND_DRIVERS/HUMAN_APPROVAL_GATES.md'
INIT = 'TOOLS/supporting_modules/__init__.py'
RECORD = '.adapt-framework.json'
COMMAND = 'CANONICAL_STARTERS/15_COMMANDS_AND_DRIVERS/COMMAND_REGISTRY.md'


def inventory(root):
    return {p.relative_to(root).as_posix(): (
        hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else 'directory',
        p.stat().st_mtime_ns) for p in root.rglob('*')}


@contextmanager
def unchanged(case, root):
    before = inventory(root)
    try:
        yield
    finally:
        case.assertEqual(before, inventory(root))


def engine(mode='STANDALONE'):
    return Scaffold(framework_version='ADAPT-FW-0012',
                    resource_resolution=mode, framework_use=USE)


class Entry(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix='entry-'))
        self.ws = self.base / 'workspace'
        self.ws.mkdir()
        project = self.base / 'project'
        project.mkdir()
        doc = project / 'request.txt'
        doc.write_text('Fictional lighthouse observation project.')
        (self.base / 'sentinel').write_bytes(b'outside')
        self.target = self.ws / 'Beacon'
        self.args = dict(workspace=str(self.ws), target=str(self.target),
                         projectDirectory=str(project), document=str(doc),
                         projectName='Beacon', projectType='API Service',
                         deploymentMode='MODE_B_REQUIREMENTS_ONLY',
                         routingMode='PROTECTED_DEFAULT', date='2026-12-16',
                         typeJustification='NONE')
        self.engine = engine()

    def conflict(self, tool, args):
        with unchanged(self, self.base):
            plan = tool.preview(args)
            self.assertFalse(plan['canProceed'])
            self.assertTrue(plan['conflicts'])
            with self.assertRaisesRegex(ScaffoldError, 'Preview cannot proceed'):
                tool.create(plan, args)

    def test_T01_gate_and_routing(self):
        for mode in ('MODE_B_REQUIREMENTS_ONLY', 'MODE_A_EXISTING_SOLUTION'):
            if mode.startswith('MODE_A'):
                (Path(self.args['projectDirectory']) / 'app.py').write_bytes(b'# example')
            args = dict(self.args, deploymentMode=mode, target=str(self.ws / mode))
            for empty in (False, True):
                if empty:
                    Path(args['target']).mkdir()
                with unchanged(self, self.base):
                    self.assertTrue(self.engine.preview(args)['canProceed'])
                    with self.assertRaises(ScaffoldError):
                        self.engine.preview({k:v for k,v in args.items() if k != 'routingMode'})
        # Gate 2 is a human instruction prerequisite, not a property of preview.
        gates = (FRAMEWORK / 'CANONICAL_STARTERS' / GATE).read_text('utf8')
        self.assertIn('may not self-initiate', gates)
        for phrase in ('Initialize ADAPT from requirements', 'Read and Execute START_HERE.md'):
            self.assertIn(phrase, gates)

    def test_T02_existing_issued_installations(self):
        for name, tool in [('FW11', Scaffold()), ('FW12', self.engine)]:
            args = dict(self.args, target=str(self.ws / name))
            self.assertEqual(tool.create(tool.preview(args), args)['mechanicalValidation'], 'PASS')
            self.conflict(tool, args)

    def test_T03_unknown_partial_and_customized(self):
        self.target.mkdir()
        (self.target / 'foreign').write_bytes(b'x')
        self.conflict(self.engine, self.args)
        for name in ('partial', 'custom'):
            root = self.ws / name
            args = dict(self.args, target=str(root))
            self.engine.create(self.engine.preview(args), args)
            path = root / '00_FRAMEWORK/GOVERNANCE_RULES.md'
            if name == 'partial':
                path.unlink()
            else:
                path.write_bytes(path.read_bytes() + b'\nLocal extension')
            self.conflict(self.engine, args)

    def test_T04_shared_omission_limits(self):
        tool = engine('SHARED_RUNTIME')
        tool.create(tool.preview(self.args), self.args)
        with unchanged(self, self.base):
            self.assertEqual(tool.validate(self.args)['mechanicalValidation'], 'PASS')
            for ref in (GATE, INIT):
                self.assertFalse((self.target / ref).exists())
            # The installed scaffold uses issued resources, never the patch overlay.
            issued = FRAMEWORK.parents[1] / '12' / 'ADAPT'
            manifest = issued / 'TOOLS/MANIFEST.json'
            self.assertEqual(hashlib.sha256(manifest.read_bytes()).hexdigest(),
                             '7eb7d16ceaf5dabe173f931fb21d89203fce3acb84f09f153812de0c894716ea')
            import importlib.util
            spec=importlib.util.spec_from_file_location('issued_distribution',issued/'VALIDATION/distribute_tools.py')
            prior=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(prior)
            self.assertTrue(prior.distribute(issued,self.target,verify=True)['verified'])
            with self.assertRaisesRegex(ValueError,'mismatched recovery governance contract: 10_CONTEXT_ECONOMY/CONTEXT_RULES.md'):
                prior.distribute(FRAMEWORK,self.target,verify=True)
            with self.assertRaisesRegex(ValueError,'exact standalone'):
                distribution.distribute(FRAMEWORK,self.target,verify=True)
        from fixtures import fresh_instance
        prospective=self.ws/'Patched'
        fresh_instance(prospective)
        with unchanged(self,self.base):
            self.assertTrue(distribution.distribute(FRAMEWORK,prospective,verify=True)['verified'])
            with self.assertRaises(ValueError):
                distribution.distribute(issued,prospective,verify=True)
        # Keep the contract and binary inputs matched; vary only the manifest.
        for target,source,other,verifier in ((self.target,issued,FRAMEWORK,prior),
                                             (prospective,FRAMEWORK,issued,distribution)):
            local=target/'TOOLS/MANIFEST.json'
            original_bytes=local.read_bytes()
            local.write_bytes((other/'TOOLS/MANIFEST.json').read_bytes())
            with unchanged(self,self.base), self.assertRaisesRegex(ValueError,'Distributed manifest differs'):
                verifier.distribute(source,target,verify=True)
            local.write_bytes(original_bytes)
            self.assertTrue(verifier.distribute(source,target,verify=True)['verified'])
        record = self.target / RECORD
        original = record.read_bytes()
        for change in ({'runtimeCapabilities': []}, {'resourceManifestSha256': '0'*64}):
            record.write_text(json.dumps(dict(json.loads(original), **change)))
            with unchanged(self, self.base), self.assertRaises((ValueError, AccessError)):
                instance_selection(self.target)
        record.write_bytes(original)
        gate = self.target / GATE
        gate.write_bytes(b'divergent')
        with unchanged(self, self.base), self.assertRaises(ScaffoldError):
            tool.validate(self.args)
        gate.unlink()
        (self.target / '00_FRAMEWORK/GOVERNANCE_RULES.md').unlink()
        with unchanged(self, self.base), self.assertRaises(ScaffoldError):
            tool.validate(self.args)
        self.conflict(tool, self.args)

    def test_T07_guard(self):
        self.target.mkdir()
        token = guard.check(self.target)
        self.assertEqual(token, 'UNMANAGED')  # no legacy integrity claim
        owner = self.target / guard.OWNER_PATH
        owner.parent.mkdir()
        data = dict(operationId='Sim', manifestSha256='1'*64, schemaVersion=1)
        for raw in (json.dumps(dict(data, kind='SOURCE_PROMOTION')), '{'):
            owner.write_text(raw)
            with unchanged(self, self.base), self.assertRaises(guard.GuardError):
                guard.check(self.target)
        owner.unlink()
        (self.target / guard.HEAD_PATH).write_text(json.dumps(dict(data, sequence=1, commitSha256='2'*64)))
        with unchanged(self, self.base), self.assertRaisesRegex(guard.GuardError, 'changed'):
            guard.ensure_unchanged(self.target, token)
        self.conflict(self.engine, self.args)

    def test_T08_drift_alias_and_isolation(self):
        sibling = dict(self.args, target=str(self.ws / 'Harbor'), projectName='Harbor')
        self.engine.create(self.engine.preview(sibling), sibling)
        plan = self.engine.preview(self.args)
        self.target.mkdir()
        (self.target / 'late').write_bytes(b'changed')
        with unchanged(self, self.base):
            with self.assertRaisesRegex(ScaffoldError, 'Stale'):
                self.engine.create(plan, self.args)
            with self.assertRaises(ScaffoldError):
                self.engine.validate(dict(sibling, projectName='Wrong'))
            for path in (self.ws / '..' / 'project', self.base / 'project'):
                with self.assertRaises((ScaffoldError, AccessError)):
                    self.engine.preview(dict(self.args, target=str(path)))
            self.assertEqual(self.engine.validate(sibling)['mechanicalValidation'], 'PASS')

    def test_T10_contract_alignment(self):
        docs = ['START_HERE.md', 'SCAFFOLD_WORKFLOW_AGENT.md', 'DEPLOYMENT_MODES.md',
                'SCAFFOLD_OUTPUT_CONTRACT.md', COMMAND]
        for name in docs:
            with self.subTest(entry=name):
                body = ' '.join((FRAMEWORK / name).read_text('utf8').split())
                if name in docs[:2]:
                    self.assertIn('Without that initiation, STOP', body)
                    for phrase in ('Initialize ADAPT from requirements', 'Read and Execute START_HERE.md'):
                        self.assertIn(phrase, body)
                self.assertIn('Existing target: STOP initialization', body)
                self.assertIn('Target decision table', body)
                self.assertIn('read-only assessment', body)
                for text in ('create or recover', 'only missing files are created', 'recover existing state'):
                    self.assertNotIn(text, body.lower())
        table = (FRAMEWORK / docs[3]).read_text('utf8')
        for term in ('both Gate 2 initiation phrases', 'changed before-state',
                     'incomplete ledger', 'separate human-authorized maintenance',
                     'FLC-016', 'FLC-017'):
            self.assertIn(term, table)


class Admission(unittest.TestCase):
    mode = 'MODE_B_REQUIREMENTS_ONLY'
    setUp = continuity.ContinuityCases.setUp
    context_request = continuity.ContinuityCases.context_request
    version = continuity.ContinuityCases.version
    ref = continuity.ContinuityCases.ref
    adoption = continuity.ContinuityCases.adoption
    variant = None

    def test_T05_shared_admission(self):
        target = self.host.scope['target']
        with unchanged(self, self.root.parent):
            self.assertEqual(self.entry._installation(target)[0], self.root)
        (self.root / RECORD).write_text(json.dumps(selection('SHARED_RUNTIME', USE)))
        for ref in (INIT, GATE):
            (self.root / ref).unlink()
        with unchanged(self, self.root.parent):
            with self.assertRaisesRegex(ValueError,'exact standalone'):
                distribution.distribute(FRAMEWORK,self.root,verify=True)
            with self.assertRaises(ValueError):
                self.entry._installation(target)
            self.host.record['framework_binding']=selection('SHARED_RUNTIME',USE)
            with self.assertRaisesRegex(ValueError,'UNSUPPORTED_RESOURCE_ARRANGEMENT'):
                self.entry._installation(target)

    def write(self, path, value):
        # Alter synthetic inputs before the fixture seals its review and intent.
        # Never patch the verifier or its result.
        emit = continuity.ContinuityCases.write
        if self.variant == 'source' and path.as_posix().endswith('issued-source/ADAPT/TOOLS/MANIFEST.json'):
            value = dict(value, release_framework_version='ADAPT-FW-0011')
        if path.name == 'adoption-plan.json' and self.variant in ('create', 'remove', 'replace'):
            changes = value['changes']
            ref = {'create': RECORD, 'remove': INIT,
                   'replace': '10_CONTEXT_ECONOMY/CONTEXT_RULES.md'}[self.variant]
            old = None if self.variant == 'create' else (self.root / ref).read_bytes()
            new = self.binding if old is None else old + b'\n'
            if self.variant == 'remove':
                new = None
            change = dict(path=ref, operation=self.variant,
                          before_sha256=self.m.pre.digest(old) if old else None,
                          after_sha256=self.m.pre.digest(new) if new else None,
                          after_image='after-images/' + ref)
            changes.append(change)
            if new is None:
                (self.root / ref).unlink()
                self.host.record['installed_hashes'].pop(ref)
            else:
                emit(self, self.root / ref, new)
            if self.variant == 'replace':
                op = path.parent / 'operation'
                emit(self, op / 'actual-before-images' / ref, old)
                emit(self, op / 'actual-after-images' / ref, new)
                emit(self, path.parent / change['after_image'], new)
                emit(self, op / 'intent-04.json', change)
                emit(self, op / 'completion-04.json', dict(change, status='PASS',
                     actual_before_sha256=change['before_sha256'], actual_after_sha256=change['after_sha256']))
        return emit(self, path, value)

    def test_T06_transition_limits(self):
        for variant, reason in [(None, None), ('source', 'TRANSITION_SOURCE_VERSION'),
                                ('replace', 'TRANSITION_NON_FRAMEWORK_WRITE'),
                                ('create', 'TRANSITION_BEFORE_IMAGE'), ('remove', 'TRANSITION_BEFORE_IMAGE')]:
            with self.subTest(variant=variant):
                self.variant = variant
                self.version('ADAPT-FW-0011')
                if variant == 'create':
                    self.binding = (self.root / RECORD).read_bytes()
                    (self.root / RECORD).unlink()
                _, ref = self.adoption(framework_version())
                with unchanged(self, self.root.parent):
                    args = (ref, self.host.scope['target'], self.ledger)
                    if reason:
                        with self.assertRaisesRegex(ValueError, reason):
                            self.m.framework_transition(*args)
                    else:
                        self.assertEqual(self.m.framework_transition(*args)['to_version'], framework_version())

    def test_T09_ordered_chain(self):
        self.version('ADAPT-FW-0010')
        before = self.m.snapshot(self.root)
        _, first = self.adoption('ADAPT-FW-0011')
        _, second = self.adoption(framework_version())
        after = self.m.snapshot(self.root)

        def verify(refs):
            record = dict(self.host.record, framework_transitions=refs)
            return self.m.recovery_continuity(before, after, record, self.host.scope['target'], self.ledger)

        with unchanged(self, self.root.parent):
            self.assertEqual(verify([first, second]), dict(status='CONTINUITY_VALID',
                             transitions=2, operational_authority=False))
            for chain, reason in [([second], 'FRAMEWORK_TRANSITION_CHAIN'),
                                  ([second, first], 'FRAMEWORK_TRANSITION_CHAIN'),
                                  ([first, first], 'DUPLICATE_FRAMEWORK_TRANSITION'),
                                  ([dict(first, sha256='0'*64)], 'TRANSITION_EVIDENCE_CHANGED')]:
                with self.assertRaisesRegex(ValueError, reason):
                    verify(chain)
