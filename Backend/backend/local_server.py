"""Run the Fog Mode API on your laptop (no AWS account needed).

Uses the same lambda_handler that will run on AWS Lambda later.
Start it with:  python local_server.py
"""
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from lambda_function import lambda_handler


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        result = lambda_handler({"rawPath": url.path, "queryStringParameters": query}, None)
        self.send_response(result["statusCode"])
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(result["body"].encode())


if __name__ == "__main__":
    print("Fog Mode API running at http://localhost:8000  (Ctrl+C to stop)")
    HTTPServer(("localhost", 8000), Handler).serve_forever()