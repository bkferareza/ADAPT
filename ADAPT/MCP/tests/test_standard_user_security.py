"""Actual runtime observation; hooks delegate rather than deny network APIs."""
import json
import sys
import unittest
from unittest.mock import patch

import test_runtime as fixtures
from adapt_mcp import server


class StandardUserSecurityChecks(unittest.TestCase):
    def setUp(self):
        fixtures.RuntimeChecks.setUp(self)

    @unittest.skipUnless(sys.platform=='win32', 'Windows IOCP qualification')
    def test_actual_stdio_has_no_network_or_host_mutation_calls(self):
        observation=self.base/'runtime-audit.jsonl'
        wrapper=r'''
import sys,json,socket
log=open(sys.argv[3],'x',encoding='utf-8')
def record(event,args):
 log.write(json.dumps({'event':event,'args':[str(value) for value in args]})+'\n');log.flush()
def audit(event,args):
 if event.startswith('socket.') or event in ['subprocess.Popen','os.system','os.chmod','os.chown']:
  record(event,args)
 if event=='ctypes.dlsym' and str(args[-1]) in ['CreateAppContainerProfile','DeleteAppContainerProfile','SetFileSecurityW','SetNamedSecurityInfoW','NetworkIsolationSetAppContainerConfig','ShellExecuteExW','RegSetValueExW']:
  record(event,args)
sys.addaudithook(audit)
original=socket.socket.listen
def listen(sock,*args,**kwargs):
 record('socket.listen',[sock.getsockname()])
 return original(sock,*args,**kwargs)
socket.socket.listen=listen
sys.path.insert(0,sys.argv[1])
from adapt_mcp.server import main
try:raise SystemExit(main(['--config',sys.argv[2]]))
finally:log.close()
'''
        real_popen=fixtures.subprocess.Popen
        def observed(command,*args,**kwargs):
            self.assertIn('adapt_mcp',command)
            return real_popen([sys.executable,'-B','-c',wrapper,str(fixtures.SOURCE),str(self.config),str(observation)],*args,**kwargs)
        with patch.object(fixtures.subprocess,'Popen',side_effect=observed):
            fixtures.RuntimeChecks.test_actual_stdio_protocol_and_denials(self)
        events=[json.loads(line) for line in observation.read_text('utf-8').splitlines()]
        self.assertEqual(events,[],events)

    @unittest.skipUnless(sys.platform=='win32', 'Windows IOCP qualification')
    def test_worker_exception_returns_to_main_thread(self):
        with patch('anyio.run',side_effect=RuntimeError('synthetic backend failure')):
            with self.assertRaisesRegex(RuntimeError,'synthetic backend failure'):
                server.run_stdio(self.binding)

    @unittest.skipUnless(sys.platform=='win32', 'Windows IOCP qualification')
    def test_main_thread_interrupt_has_bounded_existing_exit_behavior(self):
        with patch.object(server,'load_root',return_value=self.binding), \
             patch('threading.Thread.start'),patch('threading.Thread.join',side_effect=KeyboardInterrupt):
            self.assertEqual(server.main(['--config',str(self.config)]),0)


if __name__=='__main__':unittest.main(verbosity=2)
