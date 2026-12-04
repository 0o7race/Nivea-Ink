import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import urllib.error

import bridge
import github_source as gh
from test_github import Reply, repo


class GitHubTLSTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'win32', 'Windows trust provider')
    def test_clean_windows_startup_uses_native_trust_before_collectors(self):
        script = """
import builtins, os, ssl
original = builtins.__import__
def checked(name, *args, **kwargs):
    if name in ('github_source', 'sources'):
        import truststore
        assert ssl.SSLContext is truststore.SSLContext
    return original(name, *args, **kwargs)
builtins.__import__ = checked
import bridge, truststore, urllib.request
ctx = ssl.create_default_context()
assert isinstance(ctx, truststore.SSLContext)
assert ctx.check_hostname and ctx.verify_mode == ssl.CERT_REQUIRED
handlers = bridge.github_source.GitHub().open.__self__.handlers
proxy = next(h for h in handlers if isinstance(h, urllib.request.ProxyHandler))
assert proxy.proxies['https'] == os.environ['https_proxy']
"""
        env = dict(os.environ, https_proxy='http://proxy.invalid:3128')
        subprocess.run([sys.executable, '-B', '-c', script], cwd=bridge.ROOT, env=env, check=True)

    def test_direct_and_wrapped_transport_errors(self):
        for error, reason in (
                (ssl.SSLCertVerificationError('private detail'), 'GitHub TLS certificate verification failed'),
                (ssl.SSLError('private detail'), 'GitHub TLS connection failed'),
                (TimeoutError('private detail'), 'GitHub request timed out'),
                (ConnectionResetError('private detail'), 'GitHub transport error')):
            for exc in (error, urllib.error.URLError(error)):
                with self.subTest(error=type(exc).__name__, expected=reason):
                    client = gh.GitHub(Mock(side_effect=exc))
                    with self.assertRaises(gh.SourceError) as caught:
                        client.collect('example', (), '')
                    self.assertEqual((caught.exception.state, caught.exception.detail), ('unavailable', reason))
                    self.assertIsNone(client.last_ready)

    def test_worker_retains_previous_rows_on_certificate_failure(self):
        cert_error = ssl.SSLCertVerificationError('private detail')
        client = gh.GitHub(Mock(side_effect=[
            Reply([repo('fixture')]), Reply([]), Reply({'tag_name':'v1'}), urllib.error.URLError(cert_error)
        ]))
        store = bridge.Store()
        stop = Mock()
        stop.is_set.side_effect = [False, False, True]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'github.json'
            path.write_text(json.dumps({'username':'example'}))
            with patch.dict(os.environ, NIVEA_GITHUB_TOKEN=''), patch.object(
                    gh.time, 'monotonic', side_effect=[0, 0, 901, 901]), patch.object(
                    gh, 'utc_stamp', side_effect=['2024-01-01T00:00:00Z', '2024-01-01T00:15:01Z']):
                gh.run(store, stop, path, client)
        snapshot = store.snapshot()
        module = snapshot['modules']['github.repositories']
        self.assertEqual(module['status'], 'stale')
        data = module['snapshot']['data']
        self.assertEqual((data['state'], data['owned'], data['repositories'][0]['id']),
                         ('ready', 1, 'fixture'))
        self.assertEqual(module['snapshot']['updatedAt'], '2024-01-01T00:00:00Z')
        self.assertEqual(snapshot['errors']['github.repositories'], 'GitHub TLS certificate verification failed')
