"""External deployment API. Load from the reviewed operator image, never the target.

The trusted host owns admission, current approvals and independent verification.
No file in the target can select a host, approve an operation or grant handback.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import uuid

OWNER = '.adapt-operations/OWNER.json'
GATE = '15_COMMANDS_AND_DRIVERS/HUMAN_APPROVAL_GATES.md'
INIT = 'TOOLS/supporting_modules/__init__.py'
BIND = '.adapt-framework.json'
DEC = '02_DIRECTOR_LANE/DECISION_LOG.md'
CONTRACTS = {'00_FRAMEWORK/ADAPT_FRAMEWORK.md', '00_FRAMEWORK/GOVERNANCE_RULES.md',
             '10_CONTEXT_ECONOMY/CONTEXT_RULES.md', '15_COMMANDS_AND_DRIVERS/ACTION_PROMPT_MASTER.md',
             '15_COMMANDS_AND_DRIVERS/COMMAND_REGISTRY.md', BIND, GATE, INIT, 'TOOLS/MANIFEST.json'}
ROLES = {'Human Framework Maintainer', 'Human Director'}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def seal(path, data):
    # Same-volume, write-once publication. A partial private temporary file
    # cannot be mistaken for an intent or a completion after a process exit.
    temp = path.parent / ('.staging-' + uuid.uuid4().hex)
    with temp.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        if os.name == 'nt':
            os.rename(temp, path)
        else:
            os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def assess(runtime, root, ledger):
    root, ledger = runtime.checked(root), runtime.checked(ledger)
    need(root.is_dir() and ledger.is_dir() and not root.is_relative_to(ledger)
         and not ledger.is_relative_to(root), 'deployment boundary')
    return dict(target=dict(root=str(root), identity=runtime.op.state(root)['ProjectName']),
                before=runtime.snapshot(root), ledger=str(ledger),
                history=runtime.snapshot(ledger), executionAuthorized=False)


def directory_id(runtime, path):
    path = runtime.checked(path)
    need(path.is_dir(), 'directory required')
    return [path.stat().st_dev, path.stat().st_ino]


def initialize_plan(runtime, host, root, ledger, reference, project, inputs, expected, initiation):
    """External operator. Independent reviewed final renders only, no in-place template edits."""
    root, ledger, reference, project = map(runtime.checked, (root,ledger,reference,project))
    need(os.name=='nt' and root.parent.is_dir() and all(x.is_dir() for x in (ledger,reference,project)),
         'local Windows case and existing parents required')
    paths = [root,ledger,reference,project]
    need(all(not x.is_relative_to(y) for x in paths for y in paths if x!=y)
         and len(set(paths))==4, 'separate roots')
    need(not root.exists() or (root.is_dir() and not any(root.iterdir())), 'absent or empty only')
    need(initiation['gate2'] and initiation['identity'] and initiation['routing']
         and initiation['mode'] in ('MODE_A_EXISTING_SOLUTION','MODE_B_REQUIREMENTS_ONLY')
         and initiation['project']==str(project) and initiation['root']==str(root), 'explicit initiation')
    observed = runtime.snapshot(reference)
    need(observed==expected and OWNER not in expected and not any(k.startswith('.adapt-operations/') for k in expected),
         'independent final inventory')
    values = runtime.op.state(reference)
    need(values['ProjectName']==initiation['identity'] and values['DeploymentMode']==initiation['mode']
         and values['RoutingMode']==initiation['routing'] and values['SourceTruthVersion']=='NONE'
         and values['CurrentPhase']=='INITIALIZED' and values['ActiveHandoff']==values['ActiveWorkcell']=='NONE'
         and values['ExecutionReadiness']!='READY','initial bindings')
    binding = runtime.pre.load_json(runtime.file(reference,BIND).read_bytes())
    need(binding['frameworkVersion']=='ADAPT-FW-0014' and binding['resolutionMode']=='STANDALONE',
         'standalone candidate only')
    need(inputs and all(digest(runtime.file(project,k).read_bytes())==v for k,v in inputs.items()), 'project inputs')
    dirs = sorted(x.relative_to(reference).as_posix() for x in reference.rglob('*') if x.is_dir())
    need(all(not d.startswith('.adapt-operations') for d in dirs), 'reserved directory')
    basis = dict(target=dict(root=str(root),identity=values['ProjectName']), ledger=str(ledger),
                 before={},history=runtime.snapshot(ledger),executionAuthorized=False,initiation=initiation,
                 parent=directory_id(runtime,root.parent),original=directory_id(runtime,root) if root.exists() else None,
                 projectIdentity=directory_id(runtime,project),inputs=inputs, directories=dirs)
    trust = host.admit(basis,{},observed)
    need(all(trust.get(k)==v for k,v in basis.items()) and trust['class']==host.evidence_class
         and set(trust['roles'])==ROLES and all(trust['roles'].values()) and trust['exclusive'] is True
         and trust['executor'] and trust['scope'] and initiation['gate2'] in trust['gates']
         and trust['source']==dict(version='UNINITIALIZED',image=digest(encode({})))
         and trust['destination']['binding']==binding and trust['destination']['version']==binding['frameworkVersion']
         and trust['destination']['image']==digest(encode(expected))
         and host.validate_destination(reference,trust['destination'],expected) is True, 'independent admission')
    def order(k):
        return (3 if k.endswith('/PROJECT_CONTROL_PLANE.md') else 2 if k.startswith(('01_SOURCE_TRUTH/','02_DIRECTOR_LANE/')) else 1 if k.startswith(('TOOLS/','VALIDATION/')) else 0,k)
    changes = [dict(path=k,before=None,after=expected[k]) for k in sorted(expected,key=order)]
    return dict(basis, **{k:trust[k] for k in ('roles','executor','scope','gates','class','source','destination')},
                after=expected, changes=changes, reference=str(reference), kind='INITIALIZE')



def plan(runtime, host, root, ledger, source, destination, decision_row):
    """source/destination are independently rendered reference directories."""
    report = assess(runtime, root, ledger)
    root = Path(report['target']['root'])
    need(OWNER not in report['before'], 'active operation')
    source, destination = runtime.checked(source), runtime.checked(destination)
    for path in (source,destination):
        need(path.is_dir() and not path.is_relative_to(root) and not root.is_relative_to(path),
             'reference boundary')
    old, new = runtime.snapshot(source), runtime.snapshot(destination)
    trust = host.admit(report, old, new)
    need(trust['class'] == host.evidence_class and host.evidence_class in
         ('TECHNICAL_TEST','HUMAN_SUPERVISED') and trust['before'] == report['before']
         and trust['history'] == report['history'] and trust['target'] == report['target']
         and trust['ledger'] == report['ledger'], 'independent assessment')
    need(set(trust['roles']) == ROLES and all(trust['roles'].values()) and trust['executor']
         and trust['scope'] and trust['gates'] and trust['exclusive'] is True, 'review scope')
    src, dst = trust['source'], trust['destination']
    legacy = src['version']=='ADAPT-FW-0011'
    if legacy:
        need(src.get('binding') is None and BIND not in old and BIND not in report['before']
             and src['release']=='e60a08d90b08c6cf232339391c4069a23c91513e'
             and src['arrangement']=='STANDALONE' and src['image']==digest(encode(old))
             and old['TOOLS/MANIFEST.json']=='630d6540d47c9cf8471308bc44a84b6434b8867a41e8202218f4e6dce08a953a'
             and runtime.op.headers((source/'00_FRAMEWORK/GOVERNANCE_RULES.md').read_text('utf-8-sig'),
                                    ['VERSION'])['VERSION']==src['version'], 'unverified legacy identity')
    for identity, inventory in ([(dst,new)] if legacy else [(src,old),(dst,new)]):
        need(identity['image'] == digest(encode(inventory)) and identity['release']
             and identity['patch'] and identity['binding']['frameworkVersion']==identity['version'],
             'independent installation identity')
    route = src['version'],dst['version']
    need((route[0] in ('ADAPT-FW-0011','ADAPT-FW-0012','ADAPT-FW-0013') and route[1]=='ADAPT-FW-0014') or
         (host.evidence_class=='TECHNICAL_TEST' and route==('ADAPT-FW-0012','ADAPT-FW-0012')),
         'unsupported route')
    shared = False
    need((legacy or src['binding']['resolutionMode']=='STANDALONE') and dst['binding']['resolutionMode']=='STANDALONE',
         'standalone only')
    for path,identity in ([(destination,dst)] if legacy else [(source,src),(destination,dst)]):
        need(runtime.pre.load_json((path/BIND).read_bytes())==identity['binding'] and
             runtime.op.headers((path/'00_FRAMEWORK/GOVERNANCE_RULES.md').read_text('utf-8-sig'),
                                ['VERSION'])['VERSION']==identity['version'], 'reference identity')
    manifest = runtime.pre.load_json((destination/'TOOLS/MANIFEST.json').read_bytes())
    allowed = CONTRACTS | {'TOOLS/'+k for k in manifest['files']} | set(manifest['instance_files'])
    if route[1]=='ADAPT-FW-0014':
        allowed |= {'00_FRAMEWORK/SOURCE_AUTHORITY_POLICY.md'}
        need(new['TOOLS/MANIFEST.json']==digest((Path(__file__).parents[1]/'TOOLS/MANIFEST.json').read_bytes()),
             'operator and destination payload differ')
    before = report['before']
    after = before.copy()
    for k in sorted(allowed):
        if before.get(k)!=old.get(k):
            need(legacy and k in CONTRACTS and k not in (BIND,INIT,'TOOLS/MANIFEST.json')
                 and before.get(k) is not None and before.get(k)==new.get(k),'local conflict: '+k)
        if k not in new:
            if k==BIND and route[1]=='ADAPT-FW-0011':
                continue
            need(shared and k in (INIT,GATE) and k in old, 'unexpected removal')
            del after[k]
        else:
            need(k in old or k==BIND, 'unexpected addition')
            after[k]=new[k]
    need(after!=before and all((k not in after)==shared for k in (INIT,GATE)), 'empty or mixed')
    need(re.fullmatch(r'\| DEC-\d+ \|[^\r\n]+\|', decision_row)
         and decision_row.count('|')==10, 'decision row')
    prior = (root/DEC).read_bytes()
    marker = b'\n## Status Values'
    need(prior.count(marker)==1 and decision_row.split('|')[1].strip().encode() not in prior,
         'decision conflict')
    decision = prior.replace(marker, decision_row.encode()+b'\n'+marker)
    after[DEC]=digest(decision)
    changes = [dict(path=k,before=before.get(k),after=after.get(k))
               for k in sorted(before.keys()|after.keys()) if before.get(k)!=after.get(k)]
    need(host.validate_destination(destination, dst, after) is True, 'destination verification')
    return dict(report, **{k:trust[k] for k in ('roles','executor','scope','gates','class','source','destination')},
                after=after, changes=changes, decision=decision.hex(), reference=str(destination),
                kind='PATCH' if route[0]==route[1] else 'UPGRADE')


class SupervisedHost:
    """Trusted operator adapter, outside target control.

    authority is the deployment owner's authenticated decision service. It must
    resolve decisions independently, check freshness and withdrawal, and scope
    the exact review to a single external folder. A packet cannot supply it.
    """
    evidence_class = 'HUMAN_SUPERVISED'

    def __init__(self, runtime, authority, admission, installed):
        self.runtime = runtime
        self.authority = authority
        self.admission = json.loads(encode(admission))
        self.installed = json.loads(encode(installed))
        need(self.admission['class']==self.evidence_class and
             self.installed['evidence_class']==self.evidence_class, 'human records only')

    def admit(self, report, old, new):
        need(self.authority.assessment(self.admission,report,old,new) is True,
             'unverified assessment or incomplete maintenance')
        return self.admission

    def trusted(self,key,folder):
        return self.authority.reviewed_case(key,str(folder),self.admission,self.installed)

    def review(self,plan,request):
        result = self.authority.decide(json.loads(encode(plan)),json.loads(encode(request)))
        need(result['synthetic'] is False and set(result['approvals'])==ROLES and
             all(result['approvals'][role] for role in ROLES), 'two explicit capacities required')
        return result

    def prior(self,data,key):
        prior = self.runtime.pre.load_json(data)
        return (prior['class']==self.evidence_class and prior['synthetic'] is False and
                prior['decision']=='DEPLOY' and prior['review']==key and
                self.authority.original(prior) is True)

    def current(self,response):
        return self.authority.current(response)

    def validate_destination(self,path,dst,after):
        self.runtime.verify_installation_files(path,self.installed)
        return (dst==self.installed['deployment_identity'] and
                dst['binding']==self.installed['framework_binding'] and
                self.installed['target']==self.admission['target'] and
                all(after.get(k)==v for k,v in self.installed['installed_hashes'].items()))

    def verify(self,plan,root):
        self.runtime.verify_installation_files(root,self.installed)
        return self.authority.verify_history_and_result(plan,self.installed)

    def accepted(self,ref,installation):
        return (installation['evidence_class']==self.evidence_class and
                installation['deployment_identity']==self.installed['deployment_identity'] and
                installation['installed_hashes']==self.installed['installed_hashes'] and
                self.authority.accepted(ref,installation) is True)



class Deployment:
    """One external immutable case directory per exact action. No automatic retry."""
    def __init__(self, runtime, host, folder, reviewed):
        self.m, self.host = runtime, host
        self.folder = runtime.checked(folder)
        need((type(host) is SupervisedHost and host.evidence_class=='HUMAN_SUPERVISED')
             or host.evidence_class=='TECHNICAL_TEST', 'untrusted adapter class')
        self.p = json.loads(encode(reviewed))
        self.initial = self.p['kind']=='INITIALIZE'
        self.root = runtime.checked(self.p['target']['root'])
        if self.initial:
            project = runtime.checked(self.p['initiation']['project'])
            need(not self.folder.is_relative_to(project) and not project.is_relative_to(self.folder),'project boundary')
        self.ledger = runtime.checked(self.p['ledger'])
        for other in (self.root,self.ledger,runtime.checked(self.p['reference'])):
            need(not self.folder.is_relative_to(other) and not other.is_relative_to(self.folder),
                 'case boundary')
        need(self.folder.is_dir() and (self.root.parent if self.initial else self.root).stat().st_dev==self.folder.stat().st_dev,
             'local case directory')
        self.key = digest(encode(self.p))
        need(self.p['class']==host.evidence_class and host.trusted(self.key,self.folder) is True,
             'unreviewed case')
        self.owner = self.root/OWNER
        self.token = encode(dict(deployment=self.key,case=str(self.folder)))
        self.steps = self.p['changes']
        for c in self.steps:
            runtime.file(self.root,c['path'])

    def data(self, name):
        return self.m.checked(self.folder/name).read_bytes()

    def inventory(self):
        return {k:v for k,v in self.m.snapshot(self.folder).items() if not k.startswith('.staging-')}

    def check_initial(self, proof):
        m, p = self.m, self.p
        project = m.checked(p['initiation']['project'])
        need(not self.folder.is_relative_to(project) and not project.is_relative_to(self.folder)
             and directory_id(m,project)==p['projectIdentity']
             and directory_id(m,self.root.parent)==p['parent'], 'identity drift')
        need(all(digest(m.file(project,k).read_bytes())==v for k,v in p['inputs'].items()),'project drift')
        expected = p['original']
        if 'target-intent' in proof:
            obj = m.pre.load_json(self.data('target-intent'))
            need(obj['review']==self.key and (expected is None or expected==obj['identity'])
                 and {'approval.json','plan.json','backup.json'}<=proof.keys(), 'target intent')
            expected = obj['identity']
        if self.root.exists():
            need(expected is not None and directory_id(m,self.root)==expected,'target substitution')
            dirs = {x.relative_to(self.root).as_posix() for x in self.root.rglob('*') if x.is_dir()}
            need(dirs<=set(p['directories'])|{'.adapt-operations'},'unknown directory')
            if 'target-intent' not in proof:
                need(not any(self.root.iterdir()),'empty target changed')
            if 'directories-ready' in proof:
                need(dirs==set(p['directories'])|{'.adapt-operations'} and
                     self.data('directories-ready')==encode(p['directories']),'directory drift')
        else:
            need(p['original'] is None and 'target-ready' not in proof and 'intent' not in proof,'target lost')
            if expected is not None:
                need(directory_id(m,self.folder/'slot')==expected,'lost target identity')

    def materialize_target(self,response):
        # Rename a known empty directory to bind its filesystem identity even across process death.
        p = self.p
        slot = self.folder/'slot'
        proof = self.inventory()
        self.check_initial(proof)
        identity = p['original']
        if 'target-intent' not in proof:
            if identity is None:
                self.m.checked(slot)
                slot.mkdir(exist_ok=True)
                need(not any(slot.iterdir()),'slot not empty')
                identity = directory_id(self.m,slot)
            self.publish('target-intent',encode(dict(review=self.key,identity=identity)))
        self.check_initial(self.inventory())
        if not self.root.exists():
            need(self.host.current(response) is True and not any(slot.iterdir()),'withdrawn or slot drift')
            self.boundary('before-target')
            os.rename(slot,self.root)
            self.boundary('after-target')
        self.check_initial(self.inventory())
        self.publish('target-ready',self.data('target-intent'))

    def directories(self,response):
        for ref in self.p['directories']:
            path = self.m.file(self.root,ref)
            if not path.exists():
                need(self.host.current(response) is True and self.owner.read_bytes()==self.token,'owner drift')
                self.boundary('before-directory-'+ref)
                path.mkdir()
                self.boundary('after-directory-'+ref)
        self.publish('directories-ready',encode(self.p['directories']))


    def observe(self):
        state = self.m.snapshot(self.root)
        owner = state.pop(OWNER,None)
        need(owner in (None,digest(self.token)), 'foreign owner')
        need(self.m.snapshot(self.ledger)==self.p['history'], 'maintenance history drift')
        proof = self.inventory()
        if self.initial:
            self.check_initial(proof)
        if 'plan.json' in proof:
            need(proof['plan.json']==self.key, 'review drift')
        if any(k.startswith(('intent-','done-')) for k in proof):
            need('intent' in proof and 'backup.json' in proof and 'plan.json' in proof,
                 'incomplete evidence')
        if 'intent' in proof:
            need(self.data('intent')==encode(dict(review=self.key)), 'intent drift')
        expected = self.p['before'].copy()
        pending = False
        for i,c in enumerate(self.steps):
            intent, done = f'intent-{i}', f'done-{i}'
            if intent not in proof:
                need(done not in proof, 'completion without intent')
                pending = True
                continue
            need(not pending and self.data(intent)==encode(c), 'intent order')
            k = c['path']
            if done in proof:
                need(self.data(done)==encode(c), 'completion drift')
            else:
                pending = True
                if state.get(k)==c['before']:
                    continue
            if c['after'] is None:
                del expected[k]
            else:
                expected[k]=c['after']
        need(state==expected, 'unattributed change')
        need(owner or ('intent' not in proof and state==self.p['before']) or
             ('handback' in proof and state==self.p['after']), 'missing ownership')
        return dict(review=self.key, state=state, owner=owner, proof=proof)

    def authorize(self, kind, observation):
        request = dict(review=self.key, decision=kind, observation=digest(encode(observation)),
                       roles=self.p['roles'], executor=self.p['executor'])
        request['class']=self.host.evidence_class
        response = self.host.review(self.p,request.copy())
        need(all(response.get(k)==v for k,v in request.items()) and response['reference']
             and self.host.current(response) is True, 'explicit current approval required')
        return response

    def boundary(self, label):
        if self.host.evidence_class=='TECHNICAL_TEST':
            self.host.checkpoint(label)

    def publish(self,name,data):
        path = self.folder/name
        if path.exists():
            need(self.data(name)==data, 'sealed record changed')
            return
        self.boundary('before-'+name)
        seal(path,data)
        self.boundary('after-'+name)

    def run(self, *, reconcile=False):
        obs = self.observe()
        proof = obs['proof']
        need('receipt' not in proof and bool(proof)==reconcile, 'fresh action or reconciliation required')
        response = self.authorize('RECONCILE' if reconcile else 'DEPLOY',obs)
        need(obs==self.observe(), 'review drift')
        if reconcile:
            need('approval.json' in proof and self.host.prior(self.data('approval.json'), self.key) is True,
                 'original authority missing')
            seal(self.folder/('resume-'+response['observation']),encode(response))
        else:
            self.publish('approval.json',encode(response))
        self.publish('plan.json',encode(self.p))
        if 'backup.json' not in proof:
            need(obs['state']==self.p['before'], 'cannot reconstruct backup')
            self.publish('backup.json',encode({k:self.m.file(self.root,k).read_bytes().hex()
                                               for k in self.p['before']}))
        backup = self.m.pre.load_json(self.data('backup.json'))
        need({k:digest(bytes.fromhex(v)) for k,v in backup.items()}==self.p['before'], 'backup drift')
        for i,c in enumerate(self.steps):
            if c['after'] is None:
                continue
            name = f'stage-{i}'
            if not (self.folder/name).exists():
                data = (bytes.fromhex(self.p['decision']) if not self.initial and c['path']==DEC else
                        self.m.file(Path(self.p['reference']),c['path']).read_bytes())
                need(digest(data)==c['after'], 'staging mismatch')
                self.publish(name,data)
            need(digest(self.data(name))==c['after'], 'stage drift')
        self.observe()
        need(self.host.current(response) is True, 'withdrawn')
        if self.initial:
            self.materialize_target(response)
        if not obs['owner']:
            self.owner.parent.mkdir(exist_ok=True)
            self.m.checked(self.owner.parent)
            self.boundary('before-owner')
            seal(self.owner,self.token)
            self.boundary('after-owner')
        if self.initial:
            self.directories(response)
        self.publish('intent',encode(dict(review=self.key)))
        self.observe()
        for i,c in enumerate(self.steps):
            if (self.folder/f'done-{i}').exists():
                continue
            need(self.host.current(response) is True and self.owner.read_bytes()==self.token,'authority or owner')
            self.publish(f'intent-{i}',encode(c))
            path = self.m.file(self.root,c['path'])
            def actual():
                return digest(path.read_bytes()) if path.exists() else None
            if actual()!=c['after']:
                need(actual()==c['before'], 'before-image drift')
                self.boundary(f'before-write-{i}')
                if c['after'] is None:
                    path.unlink()
                else:
                    temp = self.folder/('.staging-'+uuid.uuid4().hex)
                    seal(temp,self.data(f'stage-{i}'))
                    need(digest(temp.read_bytes())==c['after'], 'after-image drift')
                    if c['before'] is None:
                        need(os.name=='nt','exclusive Windows addition required')
                        os.rename(temp,path)
                    else:
                        os.replace(temp,path)
                self.boundary(f'after-write-{i}')
            need(actual()==c['after'], 'write verification')
            self.publish(f'done-{i}',encode(c))
        final = self.observe()
        need(final['state']==self.p['after'] and self.host.verify(self.p,self.root) is True,
             'independent verification required')
        self.publish('validated',encode(final['state']))
        need(self.observe()['state']==self.p['after'], 'validation drift')
        proof = self.observe()['proof']
        receipt = dict(format='governed-deployment-v1',target=self.p['target'],ledger=self.p['ledger'],
                       plan=self.p, review=self.key, proof=proof)
        receipt['class']=self.p['class']
        need(self.host.current(response) is True,'withdrawn')
        self.publish('receipt',encode(receipt))
        return self.reference()

    def reference(self):
        return dict(path=str(self.folder/'receipt'),sha256=digest(self.data('receipt')))

    def handback(self, installation):
        obs = self.observe()
        need(obs['owner'] and obs['state']==self.p['after'], 'not held for handback')
        ref = self.reference()
        need(self.host.verify(self.p,self.root) is True and
             self.host.accepted(ref,installation) is True, 'independent acceptance')
        self.m.framework_transition(ref,self.p['target'],self.ledger,installation=installation)
        response = self.authorize('HAND_BACK',obs)
        need(self.observe()==obs and self.host.current(response) is True,'handback drift')
        seal(self.folder/('return-'+response['observation']),encode(response))
        self.publish('handback',encode(ref))
        self.boundary('before-release')
        need(self.owner.read_bytes()==self.token,'owner changed')
        self.owner.unlink()
        self.boundary('after-release')
        return dict(receipt=ref,executionAuthorized=False)

