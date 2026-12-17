"""Synthetic source promotion/recovery tests, never real approval evidence."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from fixtures import FRAMEWORK, bind_standalone
sys.path.insert(0, str(FRAMEWORK / "TOOLS"))
from supporting_modules import guarded_operations as tx
from supporting_modules import operation_guard as guard
from supporting_modules import source_promotion as promotion


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class PromotionTests(unittest.TestCase):
    def setUp(self):
        directory = FRAMEWORK.parent / ".adapt-local/validation/guarded-operations"
        directory.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=directory)
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.serial = 0
        self.root, self.request = self.fixture()

    def fixture(self):
        self.serial += 1
        root = self.base / f"instance-{self.serial}"
        root.mkdir()
        bind_standalone(root)
        references = set(promotion.GOVERNING) | {info[0] for info in promotion.TABLES.values()} | {
            "02_DIRECTOR_LANE/WORKCELL_REGISTRY.md", "02_DIRECTOR_LANE/LANE_ASSIGNMENT_MATRIX.md"}
        for reference in references:
            target = root / reference; target.parent.mkdir(parents=True, exist_ok=True)
            source = FRAMEWORK / "CANONICAL_STARTERS" / reference
            text = source.read_text('utf-8').replace('{{DIRECTOR_IDENTITY}}', 'SYNTHETIC OWNER').replace('{{PROJECT_NAME}}', 'Synthetic promotion').replace('{{ADAPT_VERSION}}', 'ADAPT-FW-0010')
            target.write_text(text, encoding='utf-8')
        for folder in ['ACTIVE', 'CONSUMED', 'ARCHIVE']:(root / '06_HANDOFFS' / folder).mkdir(parents=True)
        (root / '10_CONTEXT_ECONOMY/CONTEXT_DELTAS').mkdir(parents=True)
        values = dict(zip(promotion.op.reader.FIELDS, [
            'Synthetic promotion', 'Framework Fixture', 'MODE_B_REQUIREMENTS_ONLY', 'PROTECTED_DEFAULT',
            'FULL_EXTERNAL_ADAPT_INSTANCE_SCAFFOLD', 'NONE', 'NONE', 'NONE', 'NONE', 'Director Lane',
            'NEEDS_CONTEXT', 'INITIALIZED', 'NONE', 'NO', 'NONE', 'NONE', 'Initialize synthetic fixture',
            'NONE', 'Promote approved source', 'UNCHANGED_LITERAL_2026-12-08', r'Literal \| preserved']))
        (root / tx.CP).write_text('# Synthetic\n\n## Control Plane State\n\n| Field | Value |\n|---|---|\n'+''.join(f'| {field} | {value} |\n' for field, value in values.items()), encoding='utf-8')
        (root / 'unrelated.txt').write_bytes(b'UNCHANGED')
        return root, self.request_for(root)

    def request_for(self, root, number=901, version='SOURCE_TRUTH_V0.1'):
        first = f'The operator can create synthetic item {number}.'
        second = f'Every synthetic item {number} retains its unique identifier.'
        source = '# Synthetic source\n\n## S-001 Create item\n'+first+'\n\n## S-002 Preserve identity\n'+second+'\n'
        source_ref = f'01_SOURCE_TRUTH/PENDING/source-{number}.md'
        target = root / source_ref; target.parent.mkdir(parents=True, exist_ok=True); target.write_text(source, encoding='utf-8')
        req1, req2 = f'REQ-{number}', f'REQ-{number+1}'
        bi, ac1, ac2 = f'BI-{number}', f'AC-{number}', f'AC-{number+1}'
        return {'schemaVersion':1, 'operationId':f'OP-PROMOTION-{number}', 'sourcePath':source_ref, 'sourceName':'source.md',
            'sourceVersion':version, 'sourceSha256':sha(target), 'documentType':'Requirements Document',
            'timestamp':'2026-12-08T10:00:00+08:00', 'approvalReference':'SIMULATED_GATE1_EXACT_BYTES', 'ids':{'decision':f'DEC-{number}','intake':f'INT-{number}','evidence':f'ER-{number}','delta':f'CD-{number}','handoff':f'HO-{number}'},
            'contextRef':None, 'supersedes':None,
            'extraction':{'requirements':[
                {'id':req1,'section':'S-001','description':first,'priority':'HIGH','kind':'FUNCTIONAL','quote':first,'disposition':'MATCH'},
                {'id':req2,'section':'S-002','description':second,'priority':'HIGH','kind':'FUNCTIONAL','quote':second,'disposition':'MATCH'}],
                'businessItems':[{'id':bi,'title':'Create an identified item','description':first,'requirementIds':[req1,req2],'domain':'Synthetic','priority':'HIGH','quote':first,'disposition':'MATCH'}],
                'acceptanceCriteria':[
                    {'id':ac1,'requirementId':req1,'businessItemIds':[bi],'criterion':first,'testType':'Functional','quote':first,'disposition':'MATCH'},
                    {'id':ac2,'requirementId':req2,'businessItemIds':[bi],'criterion':second,'testType':'Functional','quote':second,'disposition':'MATCH'}],
                'mappings':[{'requirementId':req1,'section':'S-001','line':4,'title':'Create item','summary':first},
                            {'requirementId':req2,'section':'S-002','line':7,'title':'Preserve identity','summary':second}],
                'coverage':[{'startLine':1,'endLine':1,'kind':'NON_REQUIREMENT','reason':'Title'},
                            {'startLine':3,'endLine':4,'kind':'REQUIREMENT','requirementIds':[req1]},
                            {'startLine':6,'endLine':7,'kind':'REQUIREMENT','requirementIds':[req2]}],
                'questions':[], 'reviewedExistingIds':[]}}

    def approval(self, plan):
        payload = plan['payload']
        return {'schemaVersion':1,'action':'EXECUTE','operationId':payload['operationId'],'root':payload['root'],
                'planSha256':plan['planSha256'],'allowedPaths':payload['requiredPaths'], 'role':'Director Lane',
                'approvedBy':'SYNTHETIC_FIXTURE_ONLY','approvalReference':'SIMULATED_GATE1_EXACT_BYTES','gate':'GATE_1'}

    def prepared(self, root=None, request=None):
        root, request = root or self.root, request or self.request
        plan = promotion.plan_promotion(root, request)
        approval = self.approval(plan)
        prepared = tx.prepare(root, plan, approval)
        return plan, approval, prepared

    def recovery(self, prepared, reference='SIMULATED_RECOVERY_1', root=None):
        root = root or self.root
        status = tx.inspect(root, prepared['operationId'], prepared['manifestSha256'])
        return {'schemaVersion':1,'action':'RECOVER','operationId':prepared['operationId'],'root':str(root),
                'manifestSha256':prepared['manifestSha256'],'observedSha256':status['observedSha256'],
                'role':'Director Lane','approvedBy':'SYNTHETIC_FIXTURE_ONLY','approvalReference':reference}

    def execute(self):
        plan, approval, prepared = self.prepared()
        return plan, prepared, tx.commit(self.root, prepared['operationId'], prepared['manifestSha256'], approval)

    def inventory(self, root=None):
        root = root or self.root
        return {file.relative_to(root).as_posix():sha(file) for file in root.rglob('*') if file.is_file() and guard.META_DIR not in file.parts}

    def test_complete_promotion_has_exact_source_extraction_evidence_handoff_and_state(self):
        before = promotion.op.reader.read_state(self.root)
        plan, prepared, result = self.execute()
        self.assertEqual(plan['payload']['writes'][0]['path'],'02_DIRECTOR_LANE/DECISION_LOG.md')
        self.assertEqual(plan['payload']['writes'][-1]['path'],tx.CP)
        self.assertEqual(result['status'], 'COMMITTED')
        self.assertEqual(tx.inspect(self.root, prepared['operationId'], prepared['manifestSha256'])['classification'], 'COMMITTED')
        for row in plan['payload']['writes']:self.assertEqual(tx.observed(self.root,row['path']),row['after'])
        state = promotion.op.reader.read_state(self.root)
        self.assertEqual(state['SourceTruthVersion'],'SOURCE_TRUTH_V0.1')
        self.assertEqual(state['LastConsolidatedAt'],before['LastConsolidatedAt'])
        for field in ['ActiveWorkcell','ActiveHandoff','ActiveMilestone','ActiveCycle']:self.assertEqual(state[field],'NONE')
        self.assertEqual(state['ExecutionReadiness'],'NEEDS_CONTEXT')
        self.assertEqual((self.root/'unrelated.txt').read_bytes(),b'UNCHANGED')
        for key in ['requirements','businessItems','acceptanceCriteria']:
            self.assertTrue(all(row['Status']=='DRAFT' for row in promotion.rows(self.root,key)))
        self.assertEqual((self.root/'01_SOURCE_TRUTH/SOURCE_TRUTH_V0.1/source.md').read_bytes(),(self.root/self.request['sourcePath']).read_bytes())

    def test_missing_and_dangling_extraction_fails_before_any_metadata_or_mutation(self):
        variants=[]
        for key in ['requirements','businessItems','acceptanceCriteria','mappings']:
            request=copy.deepcopy(self.request);request['extraction'][key]=[];variants.append(request)
        request=copy.deepcopy(self.request);request['extraction']['requirements'].pop();variants.append(request)
        request=copy.deepcopy(self.request);request['extraction']['businessItems'][0]['requirementIds']=['REQ-999'];variants.append(request)
        request=copy.deepcopy(self.request);request['extraction']['acceptanceCriteria'][0]['businessItemIds']=[];variants.append(request)
        request=copy.deepcopy(self.request);request['extraction']['acceptanceCriteria'].pop();variants.append(request)
        request=copy.deepcopy(self.request);request['extraction']['coverage'].pop();variants.append(request)
        request=copy.deepcopy(self.request);request['extraction']['coverage'].append(copy.deepcopy(request['extraction']['coverage'][0]));variants.append(request)
        request=copy.deepcopy(self.request);request['extraction']['requirements'][0]['quote']='NOT IN SOURCE';variants.append(request)
        request=copy.deepcopy(self.request);request['extraction']['mappings'][0]['line']=7;variants.append(request)
        before=self.inventory()
        for request in variants:
            with self.subTest(extraction=request['extraction']):
                with self.assertRaises(ValueError):promotion.plan_promotion(self.root,request)
                self.assertEqual(before,self.inventory())
                self.assertFalse((self.root/guard.META_DIR).exists())

    def test_draft_candidate_relationships_are_valid_but_do_not_authorize_work(self):
        plan=promotion.plan_promotion(self.root,self.request)
        self.assertEqual(plan['payload']['facts']['candidateBusinessItemIds'],['BI-901'])
        self.assertEqual(plan['payload']['facts']['semanticCompleteness'],'SUPPLIED_REVIEW_NOT_MACHINE_PROVEN')
        with self.assertRaises(ValueError):tx.prepare(self.root,plan,{})
        self.assertFalse((self.root/guard.META_DIR).exists())

    def test_contradictory_stop_values_invalid_enums_and_unresolved_state_refuse(self):
        original = (self.root / tx.CP).read_bytes()
        for changes in [{'ActiveBlockers':'BLK-999'}, {'ExecutionReadiness':'BLOCKED'}, {'CurrentPhase':'BLOCKED'},
                        {'Blocked':'YES'}, {'ExecutionReadiness':'READY'}, {'RoutingMode':'UNRECOGNIZED'},
                        {'ProjectName':'{{UNRESOLVED}}'}]:
            (self.root / tx.CP).write_bytes(promotion.update_control_plane(self.root, changes))
            before = self.inventory()
            with self.assertRaises(ValueError):promotion.plan_promotion(self.root, self.request)
            self.assertEqual(before, self.inventory())
            self.assertFalse((self.root / guard.META_DIR).exists())
            (self.root / tx.CP).write_bytes(original)
        (self.root / tx.CP).write_bytes(promotion.update_control_plane(self.root, {'ExecutionReadiness':'NOT_READY'}))
        self.assertTrue(promotion.plan_promotion(self.root, self.request)['payload']['facts']['initialBasis'])

    def test_source_hash_duplicate_ids_and_scope_are_rejected(self):
        variants=[]
        request=copy.deepcopy(self.request);request['sourceSha256']='0'*64;variants.append(request)
        request=copy.deepcopy(self.request);request['extraction']['requirements'].append(copy.deepcopy(request['extraction']['requirements'][0]));variants.append(request)
        request=copy.deepcopy(self.request);request['extraction']['businessItems'][0]['id']='NOT_APPLICABLE';variants.append(request)
        request=copy.deepcopy(self.request);request['sourcePath']='../outside.md';variants.append(request)
        request=copy.deepcopy(self.request);request['extra']='unknown';variants.append(request)
        for request in variants:
            with self.assertRaises(ValueError):promotion.plan_promotion(self.root,request)
        plan=promotion.plan_promotion(self.root,self.request)
        for key,value in [('root',str(self.base)),('role','Planning Orchestrator'),('planSha256','0'*64),('allowedPaths',[tx.CP]),('gate','NONE')]:
            approval=self.approval(plan);approval[key]=value
            with self.assertRaises(ValueError):tx.prepare(self.root,plan,approval)
        for key in ['approvedBy','approvalReference']:
            for value in [' ', 'NONE', '{{UNKNOWN}}', 'pending', 'unknown']:
                approval=self.approval(plan);approval[key]=value
                with self.assertRaises(ValueError):tx.prepare(self.root,plan,approval)

    def test_typed_mandatory_footprint_and_domain_rebuild_reject_shrunk_plan(self):
        with self.assertRaises(ValueError):tx.make_plan(self.root,'OP-EMPTY','SOURCE_PROMOTION',{tx.CP:(self.root/tx.CP).read_bytes()},[],{},[tx.CP])
        plan=promotion.plan_promotion(self.root,self.request)
        changed=copy.deepcopy(plan)
        path='01_SOURCE_TRUTH/BUSINESS_ITEMS.md'
        changed['afterimages'][path]=(self.root/path).read_bytes()
        for row in changed['payload']['writes']:
            if row['path']==path:row['after']=tx.digest(changed['afterimages'][path])
        changed['planSha256']=tx.fingerprint(changed['payload'])
        # Even a correctly re-bound synthetic declaration cannot bypass the
        # source domain by reducing an afterimage to an empty candidate table.
        with self.assertRaises(ValueError):tx.prepare(self.root,changed,self.approval(changed))

    def test_source_namespace_change_after_prepare_is_not_consumed(self):
        plan,approval,prepared=self.prepared()
        terminal=self.root/'06_HANDOFFS/CONSUMED/OLD-TERMINAL.md'
        terminal.write_text('HANDOFF_ID: HO-901\nSTATUS: CONSUMED\n',encoding='utf-8')
        before=self.inventory()
        with self.assertRaises(ValueError):tx.commit(self.root,prepared['operationId'],prepared['manifestSha256'],approval)
        self.assertEqual(before,self.inventory())

    def test_prepared_and_interrupted_state_block_readers_and_authority_replay(self):
        plan,approval,prepared=self.prepared()
        with self.assertRaises(ValueError):promotion.op.reader.read_state(self.root)
        with self.assertRaises(promotion.op.Problem):promotion.op.state(self.root)
        with self.assertRaises(ValueError):tx.prepare(self.root,plan,approval)
        with patch.object(tx,'_checkpoint',side_effect=lambda event,ref=None:(_ for _ in ()).throw(RuntimeError('INJECTED')) if event=='before_first_write' else None):
            with self.assertRaises(RuntimeError):tx.commit(self.root,prepared['operationId'],prepared['manifestSha256'],approval)
        self.assertEqual(tx.inspect(self.root,prepared['operationId'],prepared['manifestSha256'])['classification'],'UNCOMMITTED')
        with self.assertRaises(ValueError):tx.commit(self.root,prepared['operationId'],prepared['manifestSha256'],approval)
        tx.recover(self.root,prepared['operationId'],prepared['manifestSha256'],self.recovery(prepared))
        with self.assertRaises(ValueError):tx.commit(self.root,prepared['operationId'],prepared['manifestSha256'],approval)

    def test_interrupt_every_artifact_and_final_publication_boundary_then_exact_recovery(self):
        first_plan=promotion.plan_promotion(self.root,self.request)
        boundaries=[('before_first_write',None)]+[('after_write',row['path']) for row in first_plan['payload']['writes']]+[
            ('before_control_plane',None),('after_control_plane',None),('before_commit',None),('after_commit_record',None),
            ('after_head',None),('before_owner_release',None),('after_owner_release',None)]
        for event,target in boundaries:
            with self.subTest(boundary=(event,target)):
                root,request=self.fixture();plan,approval,prepared=self.prepared(root,request)
                def fail(actual,reference=None):
                    if actual==event and (target is None or reference==target):raise RuntimeError('INJECTED')
                with patch.object(tx,'_checkpoint',side_effect=fail):
                    with self.assertRaises(RuntimeError):tx.commit(root,prepared['operationId'],prepared['manifestSha256'],approval)
                status=tx.inspect(root,prepared['operationId'],prepared['manifestSha256'])
                completed={ref:(sha(root/ref),(root/ref).stat().st_mtime_ns) for ref in status['completedPaths']}
                if event!='after_owner_release':
                    with self.assertRaises(ValueError):promotion.op.reader.read_state(root)
                authority=self.recovery(prepared,root=root)
                with patch.object(tx,'_replace',wraps=tx._replace) as replace:
                    tx.recover(root,prepared['operationId'],prepared['manifestSha256'],authority)
                    touched=[call.args[2] for call in replace.call_args_list]
                    self.assertFalse(set(completed)&set(touched))
                for ref,(digest,mtime) in completed.items():
                    self.assertEqual((sha(root/ref),(root/ref).stat().st_mtime_ns),(digest,mtime))
                before=self.inventory(root)
                self.assertEqual(tx.recover(root,prepared['operationId'],prepared['manifestSha256'],authority)['status'],'ALREADY_COMMITTED')
                self.assertEqual(before,self.inventory(root))
                self.assertEqual(promotion.op.reader.read_state(root)['SourceTruthVersion'],'SOURCE_TRUTH_V0.1')

    def test_changed_before_state_source_approval_and_recovery_refuse_without_repair(self):
        for mutate in ['register','source','approval']:
            root,request=self.fixture();plan,approval,prepared=self.prepared(root,request)
            if mutate=='register':(root/'01_SOURCE_TRUTH/REQUIREMENTS_INDEX.md').write_bytes(b'CHANGED AFTER PREPARE')
            if mutate=='source':(root/request['sourcePath']).write_bytes(b'CHANGED APPROVED SOURCE')
            if mutate=='approval':approval['approvedBy']='CHANGED'
            before=self.inventory(root)
            with self.assertRaises(ValueError):tx.commit(root,prepared['operationId'],prepared['manifestSha256'],approval)
            self.assertEqual(before,self.inventory(root))
            if mutate!='approval':
                with self.assertRaises(ValueError):tx.recover(root,prepared['operationId'],prepared['manifestSha256'],self.recovery(prepared,root=root))
                self.assertEqual(before,self.inventory(root))

    def test_live_os_mutex_rejects_concurrent_prepare(self):
        plan=promotion.plan_promotion(self.root,self.request)
        code="from pathlib import Path;from supporting_modules import guarded_operations as tx;import sys;\nwith tx._mutex(Path(sys.argv[1])):\n print('LOCKED',flush=True);sys.stdin.readline()"
        environment=dict(os.environ,PYTHONPATH=str(FRAMEWORK/'TOOLS'),PYTHONDONTWRITEBYTECODE='1')
        child=subprocess.Popen([sys.executable,'-B','-c',code,str(self.root)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=environment)
        try:
            self.assertEqual(child.stdout.readline().strip(),'LOCKED')
            with self.assertRaises(ValueError):tx.prepare(self.root,plan,self.approval(plan))
        finally:
            child.stdin.close();child.wait(timeout=10);child.stdout.close();child.stderr.close()
        self.assertEqual(tx.prepare(self.root,plan,self.approval(plan))['status'],'PREPARED')

    def test_epoch_change_and_corrupt_metadata_fail_closed(self):
        token=guard.check(self.root)
        self.execute()
        with self.assertRaises(ValueError):guard.ensure_unchanged(self.root,token)
        head=self.root/guard.HEAD_PATH
        original=head.read_bytes()
        for data in [b'{',b'{"schemaVersion":1,"schemaVersion":1}',b'{}',b'x'*8193]:
            head.write_bytes(data)
            with self.assertRaises(ValueError):promotion.op.reader.read_state(self.root)
        head.write_bytes(original)
        self.assertEqual(promotion.op.reader.read_state(self.root)['SourceTruthVersion'],'SOURCE_TRUTH_V0.1')

    def test_all_owner_and_head_field_types_fail_with_guard_error(self):
        valid_owner={'schemaVersion':1,'operationId':'OP-901','manifestSha256':'a'*64,'kind':'SOURCE_PROMOTION'}
        valid_head={'schemaVersion':1,'operationId':'OP-901','manifestSha256':'a'*64,'commitSha256':'b'*64,'sequence':1}
        for valid,validator in [(valid_owner,guard.validate_owner),(valid_head,guard.validate_head)]:
            for key in valid:
                for bad in [None,[],{},False,1.5]:
                    altered=dict(valid);altered[key]=bad
                    with self.subTest(field=key,bad=bad):
                        with self.assertRaises(guard.GuardError):validator(altered)
        directory=self.root/guard.META_DIR;directory.mkdir()
        owner=self.root/guard.OWNER_PATH
        malformed=dict(valid_owner,kind=[]);owner.write_text(json.dumps(malformed),encoding='utf-8')
        with self.assertRaises(promotion.op.Problem) as raised:promotion.op.state(self.root)
        self.assertEqual(raised.exception.code,'OPERATION_INCOMPLETE')

    def test_parent_link_introduced_after_preparation_is_refused(self):
        plan,approval,prepared=self.prepared()
        foreign=self.base/'foreign';foreign.mkdir();sentinel=foreign/'sentinel.txt';sentinel.write_bytes(b'UNCHANGED')
        linked=self.root/'01_SOURCE_TRUTH/SOURCE_TRUTH_V0.1'
        try:os.symlink(foreign,linked,target_is_directory=True)
        except OSError as error:self.skipTest('Host cannot create disposable symbolic link: '+str(error))
        with self.assertRaises(ValueError):tx.commit(self.root,prepared['operationId'],prepared['manifestSha256'],approval)
        self.assertEqual({p.name:p.read_bytes() for p in foreign.iterdir()},{'sentinel.txt':b'UNCHANGED'})
        with self.assertRaises(ValueError):promotion.op.reader.read_state(self.root)

    def test_links_aliases_and_missing_prepared_afterimages_fail_closed(self):
        plan,approval,prepared=self.prepared()
        stage=self.root/guard.META_DIR/'operations'/prepared['operationId']/'after/0000.bin'
        stage.write_bytes(b'CHANGED STAGED BYTES')
        with self.assertRaises(ValueError):tx.commit(self.root,prepared['operationId'],prepared['manifestSha256'],approval)
        with self.assertRaises(ValueError):guard.safe_path(self.root,'../outside')
        with self.assertRaises(ValueError):guard.safe_path(self.root,'.git/config')
        root,request=self.fixture();pending=root/request['sourcePath'];os.link(pending,self.base/'hardlink.md')
        with self.assertRaises(ValueError):promotion.plan_promotion(root,request)

    def test_later_fresh_ordinary_promotion_preserves_existing_authoritative_rows(self):
        self.execute()
        # Accepted existing rows are supplied synthetic prior-Gate4 state.
        for key in ['requirements','businessItems','acceptanceCriteria']:
            path=self.root/promotion.TABLES[key][0]
            status=b'READY_FOR_TEST' if key=='acceptanceCriteria' else b'ACTIVE'
            path.write_bytes(path.read_bytes().replace(b'| DRAFT |',b'| '+status+b' |'))
        before_tables={key:promotion.rows(self.root,key) for key in ['requirements','businessItems','acceptanceCriteria']}
        # Authorized fixture setup: return routing to Director and prepare the next ordinary context.
        cp=promotion.update_control_plane(self.root,{'CurrentAuthority':'Director Lane'})
        (self.root/tx.CP).write_bytes(cp)
        request=self.request_for(self.root,911,'SOURCE_TRUTH_V0.2')
        request['contextRef']='10_CONTEXT_ECONOMY/CONTEXT_PACKS/CP-911.md';request['supersedes']='SOURCE_TRUTH_V0.1'
        request['extraction']['reviewedExistingIds']=['REQ-901','REQ-902','BI-901','AC-901','AC-902']
        path=self.root/request['contextRef'];path.parent.mkdir()
        refs=['01_SOURCE_TRUTH/SOURCE_TRUTH_VERSION_LOG.md','01_SOURCE_TRUTH/SOURCE_TRUTH_V0.1/source.md','10_CONTEXT_ECONOMY/CONTEXT_DELTAS/CD-901.md']
        path.write_text('# Ordinary context\nSOURCE_TRUTH_VERSION: SOURCE_TRUTH_V0.1\nREVIEWED_CONTEXT_DELTA: CD-901\n\n## File Integrity\n\n| Path | SHA256 |\n|---|---|\n'+''.join(f'| {ref} | {sha(self.root/ref)} |\n' for ref in refs),encoding='utf-8')
        plan,approval,prepared=self.prepared(self.root,request)
        self.assertFalse(plan['payload']['facts']['initialBasis'])
        tx.commit(self.root,prepared['operationId'],prepared['manifestSha256'],approval)
        for key,old in before_tables.items():self.assertEqual(promotion.rows(self.root,key)[:len(old)],old)
        self.assertEqual([row['Status'] for row in promotion.rows(self.root,'versions')],['SUPERSEDED','ACTIVE'])
        self.assertEqual(promotion.op.reader.read_state(self.root)['SourceTruthVersion'],'SOURCE_TRUTH_V0.2')
        # A new initial-basis claim cannot erase registered history.
        (self.root/tx.CP).write_bytes(promotion.update_control_plane(self.root,{'SourceTruthVersion':'NONE','CurrentPhase':'INITIALIZED','CurrentAuthority':'Director Lane'}))
        request=self.request_for(self.root,921,'SOURCE_TRUTH_V0.3')
        with self.assertRaises(ValueError):promotion.plan_promotion(self.root,request)

    def test_context_changed_after_preparation_cannot_authorize_commit(self):
        self.execute()
        (self.root/tx.CP).write_bytes(promotion.update_control_plane(self.root,{'CurrentAuthority':'Director Lane'}))
        request=self.request_for(self.root,911,'SOURCE_TRUTH_V0.2')
        request['contextRef']='10_CONTEXT_ECONOMY/CONTEXT_PACKS/CP-911.md';request['supersedes']='SOURCE_TRUTH_V0.1'
        request['extraction']['reviewedExistingIds']=['REQ-901','REQ-902','BI-901','AC-901','AC-902']
        path=self.root/request['contextRef'];path.parent.mkdir()
        refs=['01_SOURCE_TRUTH/SOURCE_TRUTH_VERSION_LOG.md','01_SOURCE_TRUTH/SOURCE_TRUTH_V0.1/source.md','10_CONTEXT_ECONOMY/CONTEXT_DELTAS/CD-901.md']
        path.write_text('SOURCE_TRUTH_VERSION: SOURCE_TRUTH_V0.1\nREVIEWED_CONTEXT_DELTA: CD-901\n## File Integrity\n| Path | SHA256 |\n|---|---|\n'+''.join(f'| {ref} | {sha(self.root/ref)} |\n' for ref in refs),encoding='utf-8')
        plan,approval,prepared=self.prepared(self.root,request)
        path.write_text('CHANGED AFTER PREPARATION',encoding='utf-8')
        before=self.inventory()
        with self.assertRaises(ValueError):tx.commit(self.root,prepared['operationId'],prepared['manifestSha256'],approval)
        self.assertEqual(before,self.inventory())


if __name__=='__main__':unittest.main()
