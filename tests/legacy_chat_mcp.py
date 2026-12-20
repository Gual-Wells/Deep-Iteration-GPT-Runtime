"""Expose the L1.4 host gate as a task-scoped MCP service."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sys


VERSIONS = ('2025-11-25', '2025-06-18', '2025-03-26')
TOOLS = {
    'digr_status': ('Read the current L1.4 decision and unfinished responsibilities', 'status'),
    'digr_work': ('Read task-scoped work, decisions and outstanding obligations', 'work'),
    'digr_next': ('Reserve or recover the next public message for this exact conversation', 'next'),
    'digr_sync': ('Read the bound transcript and confirm the actual commentary', 'sync'),
    'digr_finalize': ('Commit the ready return and emit its exact formal body', 'finalize'),
}


def reply(message, gate):
    if not isinstance(message, dict):
        return {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'Invalid request'}}
    if message.get('jsonrpc') == '2.0' and 'id' not in message and isinstance(message.get('method'), str):
        return None
    base = {'jsonrpc': '2.0', 'id': message.get('id')}
    method = message.get('method')
    params = message.get('params', {})
    if message.get('jsonrpc') != '2.0' or not isinstance(method, str) or not isinstance(params, dict):
        return {**base, 'error': {'code': -32600, 'message': 'Invalid request'}}
    if method == 'initialize':
        requested = params.get('protocolVersion')
        value = {'protocolVersion': requested if requested in VERSIONS else VERSIONS[0],
                 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'DIGR Chat gate', 'version': '5.0.0'}}
    elif method == 'ping':
        value = {}
    elif method == 'tools/list':
        value = {'tools': [{'name': name, 'description': description,
                            'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False},
                            'annotations': {'readOnlyHint': action in {'status', 'work'}, 'destructiveHint': False,
                                            'idempotentHint': action not in {'next', 'sync'}, 'openWorldHint': False}}
                           for name, (description, action) in TOOLS.items()]}
    elif method == 'tools/call':
        name = params.get('name')
        if not isinstance(name, str) or name not in TOOLS or params.get('arguments', {}) != {}:
            return {**base, 'error': {'code': -32602, 'message': 'Use a listed tool with no arguments'}}
        try:
            result = gate(TOOLS[name][1])
            value = {'structuredContent': result, 'content': [{'type': 'text', 'text': json.dumps(result, ensure_ascii=False)}]}
        except (OSError, ValueError, TypeError, KeyError) as error:
            value = {'isError': True, 'content': [{'type': 'text', 'text': str(error)}]}
    else:
        return {**base, 'error': {'code': -32601, 'message': 'Method not found'}}
    return {**base, 'result': value}


def _decode(data, gate):
    try:
        return reply(json.loads(data), gate)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Invalid JSON'}}


def serve(root: Path, session_id: str, *, port: int | None = None, token_file: Path | None = None):
    from legacy_chat_runtime import control

    def gate(action):
        return control(root, session_id=session_id, action=action)

    gate('status')  # Establish the live binding before listening.
    if port is None:
        if token_file is not None:
            raise ValueError('--token-file is for loopback HTTP')
        for line in sys.stdin.buffer:
            value = _decode(line, gate)
            if value is not None:
                print(json.dumps(value, ensure_ascii=False), flush=True)
        return
    if token_file is None:
        raise ValueError('Loopback HTTP requires a bearer token file')
    if token_file.is_symlink() or getattr(token_file, 'is_junction', lambda: False)():
        raise ValueError('Use a literal token file for the local gate')
    bearer = 'Bearer ' + token_file.read_text(encoding='utf-8').strip()
    if len(bearer) < 39 or not bearer.isascii() or any(c.isspace() for c in bearer[7:]):
        raise ValueError('Use an opaque ASCII token of at least 32 characters')

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def setup(self):
            self.request.settimeout(10)
            super().setup()

        def send_payload(self, code, value=None):
            body = json.dumps(value, ensure_ascii=False).encode() if value is not None else b''
            self.send_response(code)
            if body:
                self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            if body:
                self.wfile.write(body)

        def authorized(self):
            expected = f'127.0.0.1:{self.server.server_port}'
            origin = self.headers.get('Origin')
            host = self.headers.get('Host')
            observed = self.headers.get('Authorization', '')
            if host != expected or (origin is not None and origin != 'http://' + expected):
                self.send_payload(403)
            elif self.path != '/mcp':
                self.send_payload(404)
            elif not secrets.compare_digest(observed.encode(), bearer.encode()):
                self.send_payload(401)
            else:
                return True
            return False

        def do_GET(self):
            if self.authorized():
                self.send_payload(405)

        def do_POST(self):
            if not self.authorized():
                return
            version = self.headers.get('MCP-Protocol-Version')
            length = self.headers.get('Content-Length', '')
            if (not length.isdigit() or len(length) > 6 or not 0 < int(length) <= 131072
                    or (version is not None and version not in VERSIONS)):
                self.send_payload(400)
                return
            value = _decode(self.rfile.read(int(length)), gate)
            self.send_payload(202 if value is None else 200, value)

    with ThreadingHTTPServer(('127.0.0.1', port), Handler) as server:
        print(f'DIGR Chat gate http://127.0.0.1:{server.server_port}/mcp', file=sys.stderr, flush=True)
        server.serve_forever()
