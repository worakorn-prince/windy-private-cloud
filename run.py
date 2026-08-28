#!/usr/bin/env python
import os
import sys
import time
import ssl
import threading
import urllib.request
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from werkzeug.serving import make_server

from app import app, USE_HTTPS, get_ssl_context, get_lan_ip

MAIN_PORT = 5000


def build_production_server(flask_app, port, ssl_context):
    """Cheroot = production WSGI server with SSL support on Windows.
    Falls back to Werkzeug dev server if cheroot is not installed."""
    try:
        from cheroot import wsgi
        from cheroot.ssl.builtin import BuiltinSSLAdapter
        server = wsgi.Server(('0.0.0.0', port), flask_app, numthreads=16)
        if ssl_context:
            cert, key = ssl_context
            server.ssl_adapter = BuiltinSSLAdapter(certificate=cert, private_key=key)
        return server, 'cheroot'
    except ImportError:
        srv = make_server('0.0.0.0', port, flask_app, threaded=True, ssl_context=ssl_context)
        return srv, 'werkzeug'


def start_http_redirect_server(target_port):
    """Listen on port 80 (plain HTTP) and 301-redirect everything to HTTPS target."""
    try:
        from flask import Flask, redirect, request
        rapp = Flask(__name__)

        @rapp.route('/', defaults={'path': ''})
        @rapp.route('/<path:path>')
        def _redirect(path):
            host = request.host.split(':')[0]
            return redirect(f'https://{host}:{target_port}/{path}', code=301)

        srv = make_server('0.0.0.0', 80, rapp, threaded=True)
        threading.Thread(target=srv.serve_forever, daemon=True, name='http-redirect').start()
        print("[OK] HTTP redirect  : http://localhost  ->  https://localhost:%d" % target_port)
    except OSError:
        print("[..] Port 80 busy - skipping HTTP->HTTPS redirect (use https:// directly)")
    except Exception as e:
        print(f"[..] Redirect server skipped: {e}")


def wait_until_ready(url, timeout=120):
    """Poll until the server answers an HTTP request (ignores cert validity)."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(url, timeout=2, context=ctx)
            return True
        except Exception:
            time.sleep(1)
    return False


if __name__ == '__main__':
    ssl_context = get_ssl_context() if USE_HTTPS else None
    scheme = 'https' if ssl_context else 'http'

    try:
        if ssl_context:
            start_http_redirect_server(MAIN_PORT)

        print("[..] Starting production server...")
        server, engine = build_production_server(app, MAIN_PORT, ssl_context)
        print(f"[OK] Engine      : {engine}")
        print(f"[OK] Main site   : {scheme}://localhost:{MAIN_PORT}")

        def open_browser_when_ready():
            if wait_until_ready(f'{scheme}://127.0.0.1:{MAIN_PORT}/login'):
                print('[READY] Server is up - opening browser...')
                webbrowser.open(f'{scheme}://localhost:{MAIN_PORT}')
            else:
                print('[WARN] Server not ready in time. Open the URL manually.')

        threading.Thread(target=open_browser_when_ready, daemon=True).start()

        print(f"[RUN] Windy Private Cloud is live. Press Ctrl+C to stop.")
        server.start()
    except OSError as e:
        print(f"\n[Error] Could not start server: {e}")
        print("        Another program may be using the port.")
        print("        Close it and try again (see activity in Task Manager).")
        sys.exit(1)
