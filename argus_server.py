#!/usr/bin/env python3
"""
Argus Web Fuzzer - Backend Server
Created by Caleb Drawhorn

A multi-threaded web fuzzer with a glossy purple web GUI.
"""

import http.server
import socketserver
import urllib.request
import urllib.error
import json
import threading
import time
import os
import socket
from urllib.parse import urlparse, unquote

PORT = 8080
TIMEOUT = 5

# Known wordlist paths - with fallback options
DEFAULT_WORDLISTS = {
    'common': [
        '/home/caleb/SecLists/Discovery/Web-Content/common.txt',
        '/usr/share/wordlists/dirb/common.txt',
        './wordlists/common.txt',
        './common.txt',
    ],
    'extensions': [
        '/home/caleb/SecLists/Discovery/Web-Content/raft-large-extensions.txt',
        '/usr/share/wordlists/dirb/extensions.txt',
        './wordlists/extensions.txt',
        './extensions.txt',
    ],
}

# Built-in small wordlist for fallback
BUILTIN_WORDLIST = [
    'index', 'admin', 'login', 'test', 'wp-admin', 'wp-content', 'uploads',
    'phpinfo', 'backup', 'db', 'config', 'settings', 'api', 'v1', 'v2',
    'dashboard', 'files', 'images', 'css', 'js', 'lib', 'vendor',
    'server-status', 'server-info', 'phpmyadmin', 'mysql', 'postgres',
    '.git', '.env', '.htaccess', 'robots.txt', 'sitemap.xml'
]

class ArgusHandler(http.server.SimpleHTTPRequestHandler):
    def do_OPTIONS(self):
        # Handle CORS preflight requests
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
    
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parsed.query
        
        if path == '/fuzz':
            # Handle fuzzing request
            params = dict(p.split('=') for p in query.split('&') if '=' in p)
            url = unquote(params.get('url', ''))
            
            if not url:
                self.send_error(400, "Missing url parameter")
                return
            
            print(f"[FUZZ] Testing: {url}")
            
            try:
                req = urllib.request.Request(url)
                req.add_header('User-Agent', 'Mozilla/5.0 (compatible; Argus/1.0)')
                req.add_header('Accept', '*/*')
                
                try:
                    response = urllib.request.urlopen(req, timeout=TIMEOUT)
                    status = response.getcode()
                    print(f"[FUZZ] {url} -> {status}")
                except urllib.error.HTTPError as e:
                    status = e.code
                    print(f"[FUZZ] {url} -> HTTP {status}")
                except urllib.error.URLError as e:
                    status = 0
                    print(f"[FUZZ] {url} -> ERROR: {e.reason}")
                except Exception as e:
                    status = 0
                    print(f"[FUZZ] {url} -> ERROR: {str(e)}")
                
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(json.dumps({'status': status}).encode())
                
            except Exception as e:
                self.send_response(500)
                self.send_header('Content-type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(json.dumps({'status': 0, 'error': str(e)}).encode())
        
        elif path == '/read-wordlist':
            # Read wordlist file
            params = dict(p.split('=') for p in query.split('&') if '=' in p)
            raw_path = params.get('path', '')
            wordlist_key = unquote(raw_path)
            
            print(f"[WORDLIST] Requested: {wordlist_key}")
            
            words = []
            
            # Check if it's a known wordlist key
            if wordlist_key in DEFAULT_WORDLISTS:
                paths_to_try = DEFAULT_WORDLISTS[wordlist_key]
                for actual_path in paths_to_try:
                    if os.path.exists(actual_path):
                        print(f"[WORDLIST] Found at: {actual_path}")
                        try:
                            with open(actual_path, 'r', encoding='utf-8', errors='ignore') as f:
                                for line in f:
                                    line = line.strip()
                                    if line and not line.startswith('#'):
                                        words.append(line)
                            print(f"[WORDLIST] Loaded {len(words)} words from {actual_path}")
                            break
                        except Exception as e:
                            print(f"[ERROR] Error reading {actual_path}: {e}")
            else:
                # Try as direct path
                actual_path = wordlist_key
                if os.path.exists(actual_path):
                    print(f"[WORDLIST] Loading from direct path: {actual_path}")
                    try:
                        with open(actual_path, 'r', encoding='utf-8', errors='ignore') as f:
                            for line in f:
                                line = line.strip()
                                if line and not line.startswith('#'):
                                    words.append(line)
                        print(f"[WORDLIST] Loaded {len(words)} words")
                    except Exception as e:
                        print(f"[ERROR] Error reading {actual_path}: {e}")
                else:
                    print(f"[WORDLIST] Path not found: {actual_path}")
            
            # If no words loaded, use built-in fallback
            if len(words) == 0:
                print("[WORDLIST] Using built-in fallback wordlist")
                words = BUILTIN_WORDLIST.copy()
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(words).encode())
        
        elif path == '/check-paths':
            # Debug endpoint to check which paths exist
            results = {}
            for name, paths in DEFAULT_WORDLISTS.items():
                found_path = None
                for path_check in paths:
                    if os.path.exists(path_check):
                        found_path = path_check
                        break
                results[name] = {
                    'paths_tried': paths,
                    'found': found_path
                }
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(results).encode())
        
        elif path == '/status':
            # Health check endpoint
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({'status': 'ok', 'port': PORT}).encode())
        
        else:
            # Serve static files
            serve_path = self.path
            if serve_path == '/':
                serve_path = '/Argus.html'
            
            # Handle directory requests
            full_path = os.path.join(os.getcwd(), serve_path.lstrip('/'))
            if os.path.isdir(full_path):
                serve_path = '/Argus.html'
            
            if self.path == '/':
                self.path = '/Argus.html'
            return super().do_GET()
    
    def log_message(self, format, *args):
        print(f"[{self.log_date_time_string()}] {format % args}")

class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    """Threaded HTTP server for handling concurrent requests"""
    allow_reuse_address = True
    daemon_threads = True

def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)
    print(f"[INFO] Working directory: {os.getcwd()}")
    print(f"[INFO] Script directory: {script_dir}")
    
    # Check default paths
    print("\n[INFO] Checking default wordlist paths:")
    for name, paths in DEFAULT_WORDLISTS.items():
        found = None
        for path in paths:
            if os.path.exists(path):
                found = path
                break
        if found:
            print(f"  ✓ {name}: {found}")
        else:
            print(f"  ✗ {name}: Not found (will use built-in fallback)")
    print()
    
    # Test if port is available
    try:
        test_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        test_sock.bind(('0.0.0.0', PORT))
        test_sock.close()
        print(f"[INFO] Port {PORT} is available")
    except OSError:
        print(f"[WARNING] Port {PORT} may be in use")
    
    print(f"""
 ╔════════════════════════════════════════════════════╗
 ║                    ARGUS                            ║
 ║              Web Fuzzer v1.0                       ║
 ║                                                    ║
 ║  Created by Caleb Drawhorn                         ║
 ║                                                    ║
 ║  Server running at: http://localhost:{PORT}              ║
 ║  GUI available at: http://localhost:{PORT}/Argus.html   ║
 ║                                                    ║
 ║  Health check: http://localhost:{PORT}/status            ║
 ║  Debug paths:  http://localhost:{PORT}/check-paths       ║
 ║                                                    ║
 ║  Press Ctrl+C to stop the server                  ║
 ╚════════════════════════════════════════════════════╝
""")
    try:
        with ThreadedHTTPServer(('0.0.0.0', PORT), ArgusHandler) as httpd:
            httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        httpd.shutdown()

if __name__ == '__main__':
    main()
