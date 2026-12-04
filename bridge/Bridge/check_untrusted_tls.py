"""Opt-in negative integration test. OpenSSL generates a disposable server identity."""
import bridge  # initialize the production TLS provider before importing the HTTP client
import http.server
from pathlib import Path
import ssl
import subprocess
import tempfile
import threading
import urllib.request
from unittest.mock import patch

import github_source as gh


def main():
    with tempfile.TemporaryDirectory() as folder:
        cert, key = (Path(folder) / name for name in ('cert.pem', 'key.pem'))
        config = Path(folder) / 'openssl.cnf'
        config.write_text('[req]\ndistinguished_name = dn\n[dn]\n', encoding='ascii')
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                        '-config', str(config),
                        '-subj', '/CN=localhost', '-addext', 'subjectAltName=IP:127.0.0.1',
                        '-keyout', str(key), '-out', str(cert)], capture_output=True, check=True)
        server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server_tls.load_cert_chain(cert, key)
        with http.server.HTTPServer(('127.0.0.1', 0), http.server.BaseHTTPRequestHandler) as server:
            server.socket = server_tls.wrap_socket(server.socket, server_side=True)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                # Keep this ephemeral loopback request local even if a proxy is mandatory externally.
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), gh.NoRedirect())
                with patch.object(gh, 'API', f'https://127.0.0.1:{server.server_port}'):
                    try:
                        gh.GitHub(opener.open).collect('fixture', (), '')
                    except gh.SourceError as err:
                        assert (err.state, err.detail) == ('unavailable', 'GitHub TLS certificate verification failed')
                    else:
                        raise AssertionError('Untrusted certificate was accepted')
            finally:
                server.shutdown()
                thread.join()
    print('PASS untrusted loopback TLS certificate rejected; certificate error classified.')


if __name__ == '__main__':
    main()
