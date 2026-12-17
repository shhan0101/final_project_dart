"""Serve only the frozen 30-company review page on this computer."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = Path(__file__).parent/'results/evaluation_only/random30-d05e4380b805/index.html'
PORT = 18736


class Review(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get('Host') != f'127.0.0.1:{PORT}' or self.path not in ('/', '/index.html'):
            return self.send_error(404)
        data = PAGE.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Frame-Options', 'DENY')
        self.end_headers()
        self.wfile.write(data)


if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',PORT), Review) as server:
        server.serve_forever()
