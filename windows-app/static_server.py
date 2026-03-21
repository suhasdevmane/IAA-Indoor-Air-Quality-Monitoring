"""
IAA Server Manager — Static File Server with API Proxy
========================================================
Serves static HTML/CSS/JS files and proxies /api/ requests
to the FastAPI backend on port 8000.

Replaces nginx reverse proxy from the Docker setup.

Usage:
    python static_server.py <port> <static_dir>

Example:
    python static_server.py 3000 owner-frontend/static
    python static_server.py 3001 mobile-app/static
"""

import http.client
import os
import sys
import urllib.parse
from http.server import HTTPServer, SimpleHTTPRequestHandler

BACKEND_HOST = "localhost"
BACKEND_PORT = 8000


class ProxyStaticHandler(SimpleHTTPRequestHandler):
    """Serves static files and proxies /api/ requests to the backend."""

    def do_GET(self):
        if self.path.startswith("/api/") or self.path.startswith("/api?"):
            self._proxy_request("GET")
        else:
            super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/") or self.path.startswith("/api?"):
            self._proxy_request("POST")
        else:
            self.send_error(405, "Method Not Allowed")

    def do_PUT(self):
        if self.path.startswith("/api/") or self.path.startswith("/api?"):
            self._proxy_request("PUT")
        else:
            self.send_error(405, "Method Not Allowed")

    def do_DELETE(self):
        if self.path.startswith("/api/") or self.path.startswith("/api?"):
            self._proxy_request("DELETE")
        else:
            self.send_error(405, "Method Not Allowed")

    def do_PATCH(self):
        if self.path.startswith("/api/") or self.path.startswith("/api?"):
            self._proxy_request("PATCH")
        else:
            self.send_error(405, "Method Not Allowed")

    def do_OPTIONS(self):
        """Handle CORS preflight requests."""
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, PATCH, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def _proxy_request(self, method: str):
        """Forward the request to the FastAPI backend."""
        try:
            # Read request body if present
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length) if content_length > 0 else None

            # Build headers to forward
            headers = {}
            for key in ["Content-Type", "Authorization", "Accept", "X-Real-IP"]:
                val = self.headers.get(key)
                if val:
                    headers[key] = val

            # Forward to backend
            conn = http.client.HTTPConnection(BACKEND_HOST, BACKEND_PORT, timeout=30)
            conn.request(method, self.path, body=body, headers=headers)
            resp = conn.getresponse()

            # Send response back to client
            self.send_response(resp.status)
            for key, val in resp.getheaders():
                if key.lower() not in ("transfer-encoding", "connection"):
                    self.send_header(key, val)
            # Add CORS headers
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

            # Stream response body
            data = resp.read()
            self.wfile.write(data)
            conn.close()

        except ConnectionRefusedError:
            self.send_error(502, "Backend not running (port 8000)")
        except Exception as e:
            self.send_error(502, f"Proxy error: {e}")

    def end_headers(self):
        """Add CORS headers to all responses."""
        if not any(h[0] == "Access-Control-Allow-Origin" for h in self._headers_buffer if isinstance(h, tuple)):
            pass  # CORS already handled in proxy or super
        super().end_headers()

    def log_message(self, format, *args):
        """Log to stdout for capture by service_manager."""
        sys.stdout.write(f"{self.log_date_time_string()} {format % args}\n")
        sys.stdout.flush()


def main():
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <port> <static_dir>")
        sys.exit(1)

    port = int(sys.argv[1])
    static_dir = sys.argv[2]

    if not os.path.isdir(static_dir):
        print(f"ERROR: Static directory not found: {static_dir}")
        sys.exit(1)

    os.chdir(static_dir)

    server = HTTPServer(("0.0.0.0", port), ProxyStaticHandler)
    print(f"Serving {static_dir} on port {port}")
    print(f"Proxying /api/* to http://{BACKEND_HOST}:{BACKEND_PORT}")
    sys.stdout.flush()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down...")
        server.shutdown()


if __name__ == "__main__":
    main()
