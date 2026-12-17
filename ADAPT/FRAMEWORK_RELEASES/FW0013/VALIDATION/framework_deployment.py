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
    for identity, inventory in ((src,old),(dst,new)):
        need(identity['image'] == digest(encode(inventory)) and identity['release']
             and identity['patch'] and identity['binding']['frameworkVersion']==identity['version'],
             'independent installation identity')
    route = src['version'],dst['version']
    need(route == ('ADAPT-FW-0012','ADAPT-FW-0013') or
         (host.evidence_class=='TECHNICAL_TEST' and route==('ADAPT-FW-0012','ADAPT-FW-0012')),
         'unsupported route')
    shared = False
    need(src['binding']['resolutionMode']==dst['binding']['resolutionMode']=='STANDALONE',
         'standalone only')
    for path,identity in ((source,src),(destination,dst)):
        need(runtime.pre.load_json((path/BIND).read_bytes())==identity['binding'] and
             runtime.op.headers((path/'00_FRAMEWORK/GOVERNANCE_RULES.md').read_text('utf-8-sig'),
                                ['VERSION'])['VERSION']==identity['version'], 'reference identity')
    manifest = runtime.pre.load_json((destination/'TOOLS/MANIFEST.json').read_bytes())
    allowed = CONTRACTS | {'TOOLS/'+k for k in manifest['files']} | set(manifest['instance_files'])
    before = report['before']
    after = before.copy()
    for k in sorted(allowed):
        need(before.get(k)==old.get(k), 'local conflict: '+k)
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
        self.root = runtime.checked(self.p['target']['root'])
        self.ledger = runtime.checked(self.p['ledger'])
        for other in (self.root,self.ledger,runtime.checked(self.p['reference'])):
            need(not self.folder.is_relative_to(other) and not other.is_relative_to(self.folder),
                 'case boundary')
        need(self.folder.is_dir() and self.root.stat().st_dev==self.folder.stat().st_dev,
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

    def observe(self):
        state = self.m.snapshot(self.root)
        owner = state.pop(OWNER,None)
        need(owner in (None,digest(self.token)), 'foreign owner')
        need(self.m.snapshot(self.ledger)==self.p['history'], 'maintenance history drift')
        proof = self.inventory()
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
                data = (bytes.fromhex(self.p['decision']) if c['path']==DEC else
                        self.m.file(Path(self.p['reference']),c['path']).read_bytes())
                need(digest(data)==c['after'], 'staging mismatch')
                self.publish(name,data)
            need(digest(self.data(name))==c['after'], 'stage drift')
        self.observe()
        need(self.host.current(response) is True, 'withdrawn')
        if not obs['owner']:
            self.owner.parent.mkdir(exist_ok=True)
            self.m.checked(self.owner.parent)
            self.boundary('before-owner')
            seal(self.owner,self.token)
            self.boundary('after-owner')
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

