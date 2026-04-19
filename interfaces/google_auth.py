"""
interfaces/google_auth.py
--------------------------
Handles Google OAuth flow for Gmail + Calendar access.
Run once to get credentials, then store in .env / data/.

Usage:
    python -m interfaces.google_auth
"""

import json
import os
from pathlib import Path

try:
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    GOOGLE_AVAILABLE = True
except ImportError:
    GOOGLE_AVAILABLE = False

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
]

CREDENTIALS_FILE = "./data/google_credentials.json"
TOKEN_FILE = "./data/google_token.json"


def authenticate() -> dict | None:
    """Run the OAuth flow and return credentials dict."""
    if not GOOGLE_AVAILABLE:
        print("Google auth libraries not installed. Run: pip install google-auth-oauthlib google-api-python-client")
        return None

    creds = None
    
    # Load existing token
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    
    # Refresh or re-authenticate
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                print(f"\nError: {CREDENTIALS_FILE} not found.")
                print("Download credentials.json from Google Cloud Console:")
                print("  1. Go to console.cloud.google.com")
                print("  2. Create/select a project")
                print("  3. Enable Gmail API + Google Calendar API")
                print("  4. Create OAuth 2.0 credentials (Desktop app)")
                print(f"  5. Download and save as {CREDENTIALS_FILE}")
                return None
            
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        
        # Save token
        os.makedirs("./data", exist_ok=True)
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
        print(f"Token saved to {TOKEN_FILE}")
    
    return {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
    }


if __name__ == "__main__":
    print("Starting Google OAuth flow...")
    creds = authenticate()
    if creds:
        print("\nAuthentication successful!")
        print("Your agent now has access to Gmail and Google Calendar.")
        print(f"Credentials saved to: {TOKEN_FILE}")
    else:
        print("\nAuthentication failed. Check the instructions above.")