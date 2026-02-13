# OAuth2 Authentication Server - Litestar

A complete OAuth2 authorization server with JWT tokens and refresh token support.

## Features
- **User Registration**: Create user accounts with hashed passwords
- **Client Registration**: Register OAuth2 client applications
- **Authorization Code Flow**: Standard OAuth2 authorization
- **JWT Access Tokens**: Secure, stateless authentication (30 min expiry)
- **Refresh Tokens**: Long-lived tokens for renewing access (7 days)
- **Scope-based Permissions**: Fine-grained access control
- **Token Verification**: Validate access tokens

## Installation
```bash
pip install litestar pyjwt cryptography passlib python-multipart uvicorn
```

## Usage

Start server:
```bash
python3 run.py
```

Run complete OAuth2 flow test:
```bash
python3 test_oauth.py
```

## OAuth2 Flow

1. **Register User**: Create account with username/password
2. **Register Client**: Get client_id and client_secret
3. **Authorization**: User grants permission, receive auth code
4. **Token Exchange**: Exchange code for access + refresh tokens
5. **API Access**: Use Bearer token in Authorization header
6. **Token Refresh**: Get new access token using refresh token

## Author
**Umar Muhammad Faisal**
- GitHub: [@faysal-MMII](https://github.com/faysal-MMII)
- Medium: [@Faysal-MMII](https://medium.com/@Faysal-MMII)
- Email: eccodg02@proton.me