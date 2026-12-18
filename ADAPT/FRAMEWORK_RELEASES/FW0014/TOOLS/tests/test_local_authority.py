"""Refusals only. No test event is evidence of a human decision."""
from pathlib import Path
import io
import json
import sys
import unittest
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'VALIDATION'))
from local_authority import user_events, LocalAuthority
from framework_deployment import ROLES, digest, encode
import test_recovery_operational as ops
import fixtures


class Trust(unittest.TestCase):
    def test_only_original_user_channel(self):
        def event(role,kind):
            return encode(dict(type=kind,timestamp='ignored',payload=dict(role=role,id='x',
                type='message',content=[dict(type='input_text',text='No decision')])))+b'\n'
        data=event('assistant','response_item')+event('user','custom_tool_call_output')+event('user','response_item')
        self.assertEqual([r['text'] for r in user_events(io.BytesIO(data))],['No decision'])

    def test_local_packet_cannot_enroll(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            packet=p/'decisions.jsonl'
            packet.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,'independent original session'):
                LocalAuthority(ops.load(fixtures.FRAMEWORK),p,digest(b'{}'),packet,None)

    def test_phase_and_capacity_binding(self):
        a=object.__new__(LocalAuthority)
        a.pin='technical'
        a.case=dict(plan={},admission=dict(roles=dict.fromkeys(ROLES,'Fixture'),executor='operator'))
        req=dict(review=digest(encode({})),roles=a.case['admission']['roles'],executor='operator',
                 decision='DEPLOY',observation='A',**{'class':'HUMAN_SUPERVISED'})
        keys={a.challenge(dict(req,decision=k)) for k in ('DEPLOY','RECONCILE','HAND_BACK')}
        self.assertEqual(len(keys),3)
        self.assertNotIn(a.challenge(dict(req,observation='B')),keys)
        for bad in [dict(roles={}),dict(review='other'),dict(executor='other'),{'class':'TECHNICAL_TEST'}]:
            with self.assertRaises(ValueError):
                a.challenge(dict(req,**bad))

