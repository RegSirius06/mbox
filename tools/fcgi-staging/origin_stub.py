#!/usr/bin/env python3
"""Local HTTPS-only fake Origin for Apache/mod_fcgid integration staging.

This is NOT an MBox origin: it tests the Apache<->FastCGI<->HTTPS boundary,
not Noise/PSK/session behavior. Never bind to a non-loopback interface.
"""
import argparse
import http.server
import ssl
import time
import threading
from pathlib import Path


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, format, *args):
        pass  # do not log fake credentials or full request URLs

    def do_GET(self):
        if self.path == '/health':
            content = b'ok\n'
            self.send_response(200)
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        elif self.path == '/delay':
            if self.server.slow_marker:
                Path(self.server.slow_marker + '.healthy').touch()
            time.sleep(3)
            content = b'healthy\n'
            self.send_response(200)
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        elif self.path == '/slow':
            if self.server.slow_marker:
                Path(self.server.slow_marker).touch()
                # Unique marker per active Origin handler thread: proves
                # concurrent in-flight requests before SIGKILL injection.
                Path(f'{self.server.slow_marker}.{threading.get_ident()}').touch()
            time.sleep(24)
            self.send_response(204)
            self.send_header('Content-Length', '0')
            self.end_headers()
        else:
            self.send_response(404)
            self.send_header('Content-Length', '0')
            self.end_headers()

    def do_POST(self):
        n = int(self.headers.get('Content-Length', '0'))
        if n < 0 or n > 1024:
            self.send_response(413)
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        self.rfile.read(n)
        self.send_response(204)
        self.send_header('Content-Length', '0')
        self.end_headers()


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--port', type=int, required=True)
    p.add_argument('--cert', required=True)
    p.add_argument('--key', required=True)
    p.add_argument('--slow-marker', default='')
    args = p.parse_args()
    server = http.server.ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    server.slow_marker = args.slow_marker
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(args.cert, args.key)
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    server.serve_forever(poll_interval=0.1)
