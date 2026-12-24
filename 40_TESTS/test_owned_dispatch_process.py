"""Real PowerShell/native stdin bridge and Job ownership, using only disposable Python fixtures."""
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine_support import temp_home
from jarvis_engine import launcher,project_process


@unittest.skipUnless(os.name=='nt','Windows Job Objects required')
class Ownership(unittest.TestCase):
    def test_stop_owns_handles_and_does_not_touch_same_named_independent_instance(self):
        with temp_home() as (base,home,vols):
            script=Path(base,'wait.py');script.write_text('import time\nprint("fixture",flush=True)\ntime.sleep(30)\n',encoding='utf-8')
            argv=[sys.executable,'-I','-B',str(script)]
            independent=subprocess.Popen(argv,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                         creationflags=launcher.CREATE_NO_WINDOW)
            owned=None
            try:
                owned=project_process.spawn_owned(argv,base)
                self.assertIsNone(owned.poll());self.assertIsNone(independent.poll())
                owned.stop();owned.close()
                self.assertIsNotNone(owned.poll())
                self.assertIsNone(independent.poll(),'an independently launched python.exe must remain untouched')
            finally:
                if owned and owned.job is not None:owned.stop();owned.close()
                independent.terminate();independent.wait(timeout=5)

    def test_real_bridge_preserves_literal_multiline_prompt_without_shell_evaluation(self):
        with temp_home() as (base,home,vols):
            script=Path(base,'echo.py');script.write_text('import json,sys\nprint(json.dumps(sys.stdin.read()))\n',encoding='utf-8')
            sentinel=Path(base,'must-not-exist.txt')
            prompt='Literal $(Set-Content -LiteralPath "'+str(sentinel)+'" -Value BAD); `whoami`\nUnicode: café.'
            request=Path(base,'request.json')
            request.write_text(json.dumps(dict(executable=sys.executable,arguments=subprocess.list2cmdline(['-I','-B','-X','utf8',str(script)]),
                                              project=base,prompt=prompt,max_seconds=30)),encoding='utf-8')
            run=project_process.spawn_owned([launcher.powershell_exe(),'-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
                                            '-File',project_process.BRIDGE,'-RequestPath',str(request)],base)
            try:
                # a hang still fails, only later: on GitHub's computer 15 s was not always enough
                begun=time.monotonic();deadline=begun+90
                while run.poll() is None and time.monotonic()<deadline:time.sleep(.02)
                took=time.monotonic()-begun
                print('BRIDGE took %.1f s'%took,file=sys.stderr,flush=True)
                self.assertEqual(run.poll(),0,'after %.1f s: %s'%(took,run.result()))
                received=json.loads(run.result())
                self.assertEqual(received,prompt+'\n', 'received='+ascii(received)+' expected='+ascii(prompt+'\n'))
                self.assertFalse(sentinel.exists())
            finally:run.close()


if __name__=='__main__':unittest.main()
