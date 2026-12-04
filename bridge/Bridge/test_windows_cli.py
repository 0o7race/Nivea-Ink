"""Exercise Windows batch invocation using a synthetic JSON-RPC subprocess."""

import ctypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import bridge


@unittest.skipUnless(os.name == 'nt', 'Windows process tests')
class WindowsCliTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='nivea & (cli) %NIVEA_TEST% ! ')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.command = self.root / 'codex.cmd'
        self.pid_path = self.root / 'worker.pid'
        python = Path(sys.executable)
        self.command.write_text(
            f'@echo off\n"{python}" "%~dp0fixture.py" %*\nexit /b %errorlevel%\n',
            encoding='utf-8')
        (self.root / 'fixture.py').write_text(
            """import json, os, pathlib, sys, time
assert 'NIVEA_BRIDGE_PAIRING_KEY' not in os.environ
assert 'NIVEA_GITHUB_TOKEN' not in os.environ
assert sys.argv[1:] == ['app-server', '--listen', 'stdio://']
mode = os.environ['NIVEA_CLI_FIXTURE_MODE']
if mode == 'exit':
    sys.exit(23)
if mode == 'hang':
    pathlib.Path(__file__).with_name('worker.pid').write_text(str(os.getpid()))
    time.sleep(120)
for line in sys.stdin:
    req = json.loads(line)
    if 'id' in req:
        print(json.dumps({'id': req['id'], 'result': {'method': req['method']}}), flush=True)
""", encoding='utf-8')

    def invoke(self, mode='ok', timeout=5):
        with patch.dict(os.environ, {'NIVEA_CLI_FIXTURE_MODE': mode,
                                     'NIVEA_BRIDGE_PAIRING_KEY': 'synthetic-fixture',
                                     'NIVEA_GITHUB_TOKEN': 'synthetic-github-fixture'}):
            return bridge.rpc_call(str(self.command), 'fixture/read', timeout)

    def test_batch_paths_and_stdio(self):
        self.assertEqual(self.invoke(), {'method': 'fixture/read'})

    def test_batch_early_exit(self):
        with self.assertRaisesRegex(RuntimeError, '^app-server closed$'):
            self.invoke('exit')

    def test_batch_timeout_cleans_up_child(self):
        start = time.monotonic()
        with self.assertRaisesRegex(TimeoutError, '^app-server timeout$'):
            self.invoke('hang', 2)
        self.assertLess(time.monotonic() - start, 10)
        pid = int(self.pid_path.read_text())
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = (ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong)
        kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes = (ctypes.c_void_p, ctypes.c_ulong)
        kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
        process = kernel.OpenProcess(0x100000, False, pid)  # SYNCHRONIZE
        if process:
            try:
                self.assertEqual(kernel.WaitForSingleObject(process, 1000), 0)
            finally:
                kernel.CloseHandle(process)
        else:
            self.assertEqual(ctypes.get_last_error(), 87)  # no such process

    def test_missing_and_invalid_executable(self):
        with self.assertRaisesRegex(RuntimeError, '^Codex CLI not found$'):
            bridge.rpc_call(str(self.root / 'missing.exe'), 'fixture/read')
        invalid = self.root / 'invalid.exe'
        invalid.write_text('not an executable')
        with self.assertRaisesRegex(RuntimeError, '^Codex CLI start failed$'):
            bridge.rpc_call(str(invalid), 'fixture/read')

    def test_native_command_is_direct(self):
        env = {}
        self.assertEqual(bridge.app_server_command(sys.executable, env),
                         (sys.executable, [sys.executable, 'app-server', '--listen', 'stdio://']))
        result = subprocess.run([sys.executable, '-V'], capture_output=True)
        self.assertEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main()
