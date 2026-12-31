"""Exercise file swaps with a temporary application tree and a fake launchd service."""
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import service as svc


class ServiceUpgrade(unittest.TestCase):
    def setUp(self):
        temp=self.enterContext(tempfile.TemporaryDirectory())
        base=Path(temp)
        self.folder=base/'UnknownUnknowns'
        self.target=self.folder/'app'
        self.target.mkdir(parents=True)
        (self.target/svc.MARK).touch()
        (self.target/'app.py').write_text('previous')
        self.config=base/'existing.plist'
        self.original=plistlib.dumps(dict(Label=svc.NAME,ProgramArguments=[sys.executable,'-u',str(self.target/'app.py'),'serve'],
            EnvironmentVariables=dict(UU_DATA=str(self.folder/'data'),PRIVATE='unchanged')),fmt=plistlib.FMT_BINARY)
        self.config.write_bytes(self.original)
        self.enterContext(patch.multiple(svc,FOLDER=self.folder,PLIST=self.config))
        self.running=True
        self.actions=[]
        def command(action,*args,**kwargs):
            self.actions.append(action)
            if action=='print':
                return SimpleNamespace(returncode=0 if self.running else 1)
            if action=='bootout':
                self.assertTrue(self.running)
                self.running=False
            elif action=='bootstrap':
                self.assertFalse(self.running)
                self.assertTrue((self.target/'app.py').exists())
                self.running=True
            else:
                self.fail('Existing LaunchAgent must not be enabled again')
        self.enterContext(patch.object(svc,'command',side_effect=command))
        self.enterContext(patch.object(svc.time,'sleep',return_value=None))
        self.status=self.enterContext(patch.object(svc,'_local_status',return_value=dict(running=False,busy=False)))
        self.enterContext(patch("builtins.print"))
        self.ready=self.enterContext(patch.object(svc,"_ready"))

    def test_managed_upgrade_keeps_plist_data_location_and_original_code(self):
        svc.install()
        self.assertEqual(self.original,self.config.read_bytes())
        self.assertTrue(self.running)
        self.assertEqual(self.actions.count('bootstrap'),1)
        self.assertEqual(self.actions.count('bootout'),1)
        self.assertEqual(next((self.folder/'versions').glob('*/app.py')).read_text(),'previous')
        self.assertTrue((self.target/'context_discovery.py').exists())
        self.assertTrue((self.target/'static/context.js').exists())
        self.assertFalse((self.folder/'data').exists())
        self.ready.assert_called_once_with(8765)

    def test_failed_probe_restores_and_restarts_original_program(self):
        self.ready.side_effect=RuntimeError("Simulated startup failure")
        with self.assertRaises(RuntimeError):
            svc.install()
        self.assertEqual((self.target/'app.py').read_text(),'previous')
        self.assertEqual(self.original,self.config.read_bytes())
        self.assertTrue(self.running)
        self.assertEqual(self.actions.count('bootstrap'),2)
        self.assertFalse((self.folder/'app-next').exists())

    def test_preflight_busy_and_unmanaged_fail_before_shutdown(self):
        self.status.return_value=dict(running=True)
        with self.assertRaises(SystemExit):
            svc.install()
        (self.target/'context_import.py').touch()
        self.status.return_value=dict(running=False,busy=True)
        with self.assertRaises(SystemExit):
            svc.install()
        (self.target/svc.MARK).unlink()
        with self.assertRaises(SystemExit):
            svc.install()
        self.assertTrue(self.running)
        self.assertNotIn('bootout',self.actions)
        self.assertFalse((self.folder/'app-next').exists())
        self.assertEqual((self.target/'app.py').read_text(),'previous')


if __name__=="__main__":
    unittest.main()
