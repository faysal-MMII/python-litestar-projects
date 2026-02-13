import requests
import json

BASE_URL = "http://127.0.0.1:8000"

def test_register_user():
    print("\n=== Registering User ===")
    data = {
        "username": "alice",
        "email": "alice@example.com",
        "password": "secure_password_123"
    }
    response = requests.post(f"{BASE_URL}/register", json=data)
    print(json.dumps(response.json(), indent=2))
    return response.json()

def test_register_client():
    print("\n=== Registering Client Application ===")
    data = {
        "name": "My Web App",
        "redirect_uris": ["http://localhost:3000/callback"],
        "scopes": ["read", "write"]
    }
    response = requests.post(f"{BASE_URL}/register-client", json=data)
    result = response.json()
    print(f"Client ID: {result['client_id']}")
    print(f"Client Secret: {result['client_secret']}")
    print(f"Scopes: {result['scopes']}")
    return result

def test_authorize(client_id):
    print("\n=== Authorization Code Flow ===")
    data = {
        "client_id": client_id,
        "redirect_uri": "http://localhost:3000/callback",
        "username": "alice",
        "password": "secure_password_123",
        "scope": "read write"
    }
    response = requests.post(f"{BASE_URL}/authorize", json=data)
    result = response.json()
    print(f"Authorization Code: {result['code']}")
    return result['code']

def test_exchange_token(code, client_id, client_secret):
    print("\n=== Exchanging Code for Access Token ===")
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": "http://localhost:3000/callback"
    }
    response = requests.post(f"{BASE_URL}/token", json=data)
    result = response.json()
    print(f"Access Token: {result['access_token'][:50]}...")
    print(f"Refresh Token: {result['refresh_token'][:30]}...")
    print(f"Expires In: {result['expires_in']} seconds")
    print(f"Scope: {result['scope']}")
    return result

def test_verify_token(access_token):
    print("\n=== Verifying Access Token ===")
    headers = {"Authorization": f"Bearer {access_token}"}
    response = requests.get(f"{BASE_URL}/verify", headers=headers)
    print(json.dumps(response.json(), indent=2))

def test_refresh_token(refresh_token):
    print("\n=== Refreshing Access Token ===")
    data = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token
    }
    response = requests.post(f"{BASE_URL}/token", json=data)
    result = response.json()
    print(f"New Access Token: {result['access_token'][:50]}...")
    print(f"Expires In: {result['expires_in']} seconds")
    return result

if __name__ == "__main__":
    print("Starting OAuth2 Authentication Flow Tests...")
    
    test_register_user()
    
    client = test_register_client()
    client_id = client['client_id']
    client_secret = client['client_secret']
    
    code = test_authorize(client_id)
    
    tokens = test_exchange_token(code, client_id, client_secret)
    access_token = tokens['access_token']
    refresh_token = tokens['refresh_token']
    
    test_verify_token(access_token)
    
    new_tokens = test_refresh_token(refresh_token)
    
    print("\n✅ All OAuth2 flows completed successfully!")