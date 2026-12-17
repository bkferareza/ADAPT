"""Local supervised deployment. Authority comes only from the bound human interaction.

Run outside the target in an independently supervised session. The deployment
owner establishes the session, designation, register and approved release pins.
This is not authentication against a malicious local account or transcript editor.
"""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import os
from framework_deployment import ROLES, encode, digest, need, seal


def user_events(stream):
    """A host-supplied, read-only original transcript. Never read packet answers."""
    for line in stream:
        if b'"response_item"' not in line[:512] or b'"user"' not in line[:512]:
            continue
        event=json.loads(line)
        p=event.get('payload',{})
        if (event.get('type')!='response_item' or p.get('type')!='message' or
                p.get('role')!='user' or not p.get('id')):
            continue
        content=p.get('content',[])
        text=''
        if len(content)==1 and content[0].get('type')=='input_text':
            text=content[0]['text'].strip()
            if text.startswith('<send_user_message_question_reply>') and text.endswith('</send_user_message_question_reply>'):
                answers=json.loads(text.split('>',1)[1].rsplit('<',1)[0])
                text=answers[0]['answer'].strip() if len(answers)==1 else ''
        yield dict(id=p['id'],at=event['timestamp'],sha256=digest(line),text=text)


class LocalAuthority:
    """One independently registered case. A single designated human holds both roles."""
    def __init__(self,runtime,register,registration_sha256,original,review_history):
        self.m=runtime
        self.home=runtime.checked(register)
        self.pin=registration_sha256
        self.original_path=runtime.checked(original)
        session=os.environ.get('CODEX_THREAD_ID')
        need(session and self.original_path.is_relative_to(Path.home()/'.codex/sessions')
             and self.original_path.name.endswith('-'+session+'.jsonl'),'independent original session required')
        with self.original_path.open('rb') as stream:
            meta=json.loads(next(stream))
        need(meta['type']=='session_meta' and meta['payload']['id']==session,'session identity mismatch')
        self.audit=review_history
        self.case=self.registration()
        c=self.case
        need(c['session']==str(self.original_path) and c['class']=='HUMAN_SUPERVISED'
             and c['admission']['class']==c['class'] and c['installed']['evidence_class']==c['class']
             and set(c['admission']['roles'])==ROLES and set(c['designation'])==ROLES
             and len(set(c['admission']['roles'].values()))==1,'designation required')
        paths=[self.home,self.original_path,runtime.checked(c['folder']),
               runtime.checked(c['plan']['target']['root']),runtime.checked(c['plan']['ledger'])]
        need(all(not a.is_relative_to(b) for i,a in enumerate(paths) for j,b in enumerate(paths)
                 if i!=j),'separate authority boundary')
        self.basis()
        need(self.case['plan']['target']==self.case['admission']['target']
             and self.case['plan']['ledger']==self.case['admission']['ledger']
             and self.case['plan']['roles']==self.case['admission']['roles']
             and self.case['plan']['class']=='HUMAN_SUPERVISED','external case mismatch')

    def registration(self):
        data=self.m.checked(self.home/'registration.json').read_bytes()
        need(digest(data)==self.pin,'case registration changed')
        return self.m.pre.load_json(data)

    def events(self):
        with self.m.checked(self.original_path).open('rb') as stream:
            return list(user_events(stream))

    def basis(self):
        records={e['id']:e for e in self.events()}
        for role,ref in self.case['designation'].items():
            need(records[ref['id']]['sha256']==ref['sha256'] and ref['capacity']==role
                 and ref['human']==self.case['admission']['roles'][role],'original designation changed')

    def assessment(self,admission,report,old,new):
        need(report['before']==admission['before'] and report['history']==admission['history'],
             'registered before-state required')
        return (admission==self.case['admission'] and digest(encode(old))==admission['source']['image']
                and digest(encode(new))==admission['destination']['image']
                and self.audit(report,admission) is True)

    def reviewed_case(self,key,folder,admission,installed):
        c=self.registration()
        need(self.m.snapshot(Path(c['plan']['ledger']))==c['plan']['history'],'ledger changed')
        return (key==digest(encode(c['plan'])) and c['folder']==folder and
                admission==c['admission'] and installed==c['installed'] and
                self.audit(c['plan'],admission) is True)

    def challenge(self,request):
        need(request['review']==digest(encode(self.case['plan'])) and
             request['roles']==self.case['admission']['roles'] and
             request['executor']==self.case['admission']['executor'] and
             request['class']=='HUMAN_SUPERVISED' and request['decision'] in
             ('DEPLOY','RECONCILE','HAND_BACK'),'wrong review')
        return digest(encode([self.pin,request]))

    def phrase(self,request):
        return ('APPROVE '+request['decision']+' '+self.challenge(request)+
                ' AS HUMAN FRAMEWORK MAINTAINER AND HUMAN DIRECTOR')

    def present(self,request):
        key=self.challenge(request)
        proof=self.home/('review-'+key)
        if not proof.exists():
            seal(proof,encode(dict(request=request,after=self.events()[-1]['id'],
                                   at=datetime.now(timezone.utc).isoformat())))
        return self.phrase(request)

    def validate(self,response,active):
        self.registration()
        self.basis()
        request={k:response[k] for k in ('class','decision','review','roles','executor','observation')}
        key=self.challenge(request)
        review=self.m.pre.load_json(self.m.checked(self.home/('review-'+key)).read_bytes())
        events=self.events()
        ids=[e['id'] for e in events]
        i=ids.index(response['reference'])
        event=events[i]
        instant=datetime.fromisoformat(event['at'].replace('Z','+00:00'))
        now=datetime.now(timezone.utc)
        need(review['request']==request and ids.index(review['after'])<i and ids.count(event['id'])==1
             and event['text']==self.phrase(request) and response['source']==event['sha256']
             and response['synthetic'] is False and response['approvals']==dict.fromkeys(ROLES,event['id'])
             and datetime.fromisoformat(review['at'])<=instant<=now,'original decision mismatch')
        need(response['expires']==(instant+timedelta(hours=1)).isoformat(),'expiry drift')
        if active:
            need(i==len(events)-1 and now<instant+timedelta(hours=1)
                 and not (self.home/'WITHDRAWN').exists(),'expired, superseded or withdrawn')
        return True

    def decide(self,plan,request):
        need(plan==self.case['plan'],'different action')
        e=self.events()[-1]
        instant=datetime.fromisoformat(e['at'].replace('Z','+00:00'))
        response=dict(request,reference=e['id'],source=e['sha256'],synthetic=False,
                      approvals=dict.fromkeys(ROLES,e['id']),expires=(instant+timedelta(hours=1)).isoformat())
        self.validate(response,True)
        seal(self.home/('used-'+digest(e['id'].encode())),encode(response))
        return response

    def original(self,response):
        return (self.m.checked(self.home/('used-'+digest(response['reference'].encode()))).read_bytes()
                ==encode(response) and self.validate(response,False))

    def current(self,response):
        return (self.m.checked(self.home/('used-'+digest(response['reference'].encode()))).read_bytes()
                ==encode(response) and self.validate(response,True))

    def verify_history_and_result(self,plan,installed):
        need(self.m.snapshot(Path(plan['ledger']))==plan['history'],'historical records changed')
        return (plan==self.case['plan'] and installed==self.case['installed']
                and self.audit(plan,self.case['admission']) is True)

    def accepted(self,ref,installation):
        path=self.m.checked(ref['path'])
        need(path==Path(self.case['folder'])/'receipt' and digest(path.read_bytes())==ref['sha256'],
             'unregistered receipt')
        receipt=self.m.pre.load_json(path.read_bytes())
        need(receipt['plan']==self.case['plan'] and receipt['class']=='HUMAN_SUPERVISED','receipt mismatch')
        for k in receipt['proof']:
            if k=='approval.json' or k.startswith('resume-'):
                need(Path(k).name==k and ':' not in k and
                     self.original(self.m.pre.load_json(self.m.checked(path.parent/k).read_bytes())),
                     'decision provenance')
        self.m.recovery_continuity(receipt['plan']['before'],receipt['plan']['after'],installation,
                                   receipt['target'],Path(receipt['ledger']))
        return installation['framework_transitions']==[ref]

