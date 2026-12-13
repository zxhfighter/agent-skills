#!/usr/bin/env python3
"""
Upload files to Google Drive using OAuth 2.0.
Starts a local HTTP server to capture the OAuth callback,
opens the browser for authorization, then uploads files.
"""
import argparse
import json
import os
import sys
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading

# Paths
CLIENT_SECRET_PATH = os.path.expanduser(
    "~/Desktop/client_secret_116552614889-f0e8h906rbmb5olrcaqs02qcac6qjekt.apps.googleusercontent.com.json"
)
TOKEN_PATH = os.path.expanduser("~/.gog/drive_token.json")

SCOPES = ["https://www.googleapis.com/auth/drive.file"]

# Global to hold the auth code
auth_code = None
auth_error = None
server_ready = threading.Event()
server_done = threading.Event()


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global auth_code, auth_error
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        
        if "code" in params:
            auth_code = params["code"][0]
            self.send_response(200)
            self.send_header("Content-type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(
                b"<html><body><h2>Authorization successful!</h2>"
                b"<p>You can close this window now.</p></body></html>"
            )
        elif "error" in params:
            auth_error = params.get("error", ["unknown"])[0]
            self.send_response(400)
            self.send_header("Content-type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(
                f"<html><body><h2>Authorization failed: {auth_error}</h2></body></html>".encode()
            )
        else:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        
        server_done.set()

    def log_message(self, format, *args):
        pass  # Suppress logs


def get_credentials():
    """Get or refresh OAuth credentials."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.oauth2.credentials import Credentials
    
    creds = None
    
    # Try loading saved token
    if os.path.exists(TOKEN_PATH):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
        except Exception:
            pass
    
    if creds and creds.valid:
        return creds
    
    if creds and creds.expired and creds.refresh_token:
        try:
            import google.auth.transport.requests
            creds.refresh(google.auth.transport.requests.Request())
            if creds.valid:
                save_token(creds)
                return creds
        except Exception as e:
            print(f"[!] Token refresh failed: {e}", file=sys.stderr)
    
    # Start a local server for OAuth callback
    port = 50880
    server = HTTPServer(("127.0.0.1", port), OAuthCallbackHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    
    redirect_uri = f"http://127.0.0.1:{port}/"
    
    # Load client secrets
    with open(CLIENT_SECRET_PATH) as f:
        client_config = json.load(f)
    
    flow = InstalledAppFlow.from_client_config(
        client_config,
        SCOPES,
        redirect_uri=redirect_uri,
    )
    
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    
    print(f"[+] Opening browser for authorization...")
    print(f"[+] If browser doesn't open, visit: {auth_url}")
    webbrowser.open(auth_url)
    
    # Wait for callback (timeout 120s)
    if not server_done.wait(timeout=120):
        print("[!] Authorization timed out (120s)", file=sys.stderr)
        server.shutdown()
        return None
    
    server.shutdown()
    
    if auth_error:
        print(f"[!] Authorization error: {auth_error}", file=sys.stderr)
        return None
    
    if not auth_code:
        print("[!] No authorization code received", file=sys.stderr)
        return None
    
    # Exchange code for token
    try:
        flow.fetch_token(code=auth_code)
        creds = flow.credentials
        save_token(creds)
        return creds
    except Exception as e:
        print(f"[!] Token exchange failed: {e}", file=sys.stderr)
        return None


def save_token(creds):
    """Save credentials to token file."""
    os.makedirs(os.path.dirname(TOKEN_PATH), exist_ok=True)
    token_data = {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": creds.scopes,
        "expiry": creds.expiry.isoformat() if creds.expiry else None,
    }
    with open(TOKEN_PATH, "w") as f:
        json.dump(token_data, f)


def upload_file(creds, file_path, parent_id):
    """Upload a file to Google Drive."""
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    
    service = build("drive", "v3", credentials=creds)
    
    file_name = os.path.basename(file_path)
    mime_type = "text/markdown"
    
    file_metadata = {
        "name": file_name,
        "parents": [parent_id],
    }
    
    media = MediaFileUpload(file_path, mimetype=mime_type, resumable=True)
    
    file = service.files().create(
        body=file_metadata,
        media_body=media,
        fields="id,name,webViewLink",
        supportsAllDrives=True,
    ).execute()
    
    return file


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", help="Files to upload")
    parser.add_argument("--parent", required=True, help="Google Drive parent folder ID")
    args = parser.parse_args()
    
    print("[+] Getting OAuth credentials...")
    creds = get_credentials()
    
    if not creds:
        print("[!] Failed to obtain credentials. Upload aborted.", file=sys.stderr)
        sys.exit(1)
    
    client_id = creds.client_id or "unknown"
    print(f"[+] Authenticated as: {client_id[:20]}...")
    
    results = []
    for file_path in args.files:
        if not os.path.exists(file_path):
            print(f"[!] File not found: {file_path}", file=sys.stderr)
            results.append({"file": file_path, "status": "not_found"})
            continue
        
        print(f"[+] Uploading: {file_path}...")
        try:
            result = upload_file(creds, file_path, args.parent)
            results.append({
                "file": file_path,
                "status": "success",
                "id": result.get("id"),
                "name": result.get("name"),
                "webViewLink": result.get("webViewLink"),
            })
            print(f"[+] OK: {result.get('webViewLink')}")
        except Exception as e:
            print(f"[!] Upload failed: {e}", file=sys.stderr)
            results.append({"file": file_path, "status": "error", "error": str(e)})
    
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
