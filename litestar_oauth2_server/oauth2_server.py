from litestar import Litestar, post, get, Request
from litestar.exceptions import HTTPException
from litestar.status_codes import HTTP_401_UNAUTHORIZED, HTTP_400_BAD_REQUEST
from litestar.datastructures import FormMultiDict
from dataclasses import dataclass, field
from typing import Optional, List, Dict
import jwt
import secrets
import hashlib
from datetime import datetime, timedelta
from passlib.context import CryptContext
import json
from pathlib import Path

SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

DB_FILE = Path("oauth_db.json")

@dataclass
class User:
    username: str
    email: str
    hashed_password: str
    scopes: List[str] = field(default_factory=list)

@dataclass
class Client:
    client_id: str
    client_secret_hash: str
    redirect_uris: List[str]
    scopes: List[str]
    name: str

@dataclass
class AuthorizationCode:
    code: str
    client_id: str
    user_id: str
    redirect_uri: str
    scopes: List[str]
    expires_at: str

@dataclass
class TokenResponse:
    access_token: str
    token_type: str
    expires_in: int
    refresh_token: Optional[str] = None
    scope: Optional[str] = None

class Database:
    def __init__(self):
        self.users: Dict[str, User] = {}
        self.clients: Dict[str, Client] = {}
        self.auth_codes: Dict[str, AuthorizationCode] = {}
        self.refresh_tokens: Dict[str, dict] = {}
        self.load()
    
    def load(self):
        if DB_FILE.exists():
            with open(DB_FILE) as f:
                data = json.load(f)
                self.users = {k: User(**v) for k, v in data.get("users", {}).items()}
                self.clients = {k: Client(**v) for k, v in data.get("clients", {}).items()}
    
    def save(self):
        with open(DB_FILE, "w") as f:
            json.dump({
                "users": {k: vars(v) for k, v in self.users.items()},
                "clients": {k: vars(v) for k, v in self.clients.items()}
            }, f, indent=2)

db = Database()

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict, expires_delta: timedelta) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + expires_delta
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def create_refresh_token(user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    db.refresh_tokens[token] = {
        "user_id": user_id,
        "created_at": datetime.utcnow().isoformat()
    }
    return token

def verify_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Token has expired"
        )
    except jwt.JWTError:
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )

@post("/register")
async def register_user(data: dict) -> dict:
    username = data.get("username")
    email = data.get("email")
    password = data.get("password")
    
    if not username or not email or not password:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="username, email, and password required"
        )
    
    if username in db.users:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Username already exists"
        )
    
    hashed_password = hash_password(password)
    user = User(
        username=username,
        email=email,
        hashed_password=hashed_password,
        scopes=["read", "write"]
    )
    
    db.users[username] = user
    db.save()
    
    print(f"✅ User registered: {username}")
    
    return {
        "username": username,
        "email": email,
        "scopes": user.scopes
    }

@post("/register-client")
async def register_client(data: dict) -> dict:
    name = data.get("name")
    redirect_uris = data.get("redirect_uris", [])
    scopes = data.get("scopes", ["read"])
    
    if not name or not redirect_uris:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="name and redirect_uris required"
        )
    
    client_id = secrets.token_urlsafe(16)
    client_secret = secrets.token_urlsafe(32)
    client_secret_hash = hashlib.sha256(client_secret.encode()).hexdigest()
    
    client = Client(
        client_id=client_id,
        client_secret_hash=client_secret_hash,
        redirect_uris=redirect_uris,
        scopes=scopes,
        name=name
    )
    
    db.clients[client_id] = client
    db.save()
    
    print(f"✅ Client registered: {name}")
    
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "name": name,
        "redirect_uris": redirect_uris,
        "scopes": scopes
    }

@post("/authorize")
async def authorize(data: dict) -> dict:
    client_id = data.get("client_id")
    redirect_uri = data.get("redirect_uri")
    username = data.get("username")
    password = data.get("password")
    scope = data.get("scope", "read")
    
    if not all([client_id, redirect_uri, username, password]):
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Missing required parameters"
        )
    
    client = db.clients.get(client_id)
    if not client:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Invalid client_id"
        )
    
    if redirect_uri not in client.redirect_uris:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Invalid redirect_uri"
        )
    
    user = db.users.get(username)
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )
    
    requested_scopes = scope.split()
    if not all(s in user.scopes for s in requested_scopes):
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Requested scope not available"
        )
    
    code = secrets.token_urlsafe(32)
    auth_code = AuthorizationCode(
        code=code,
        client_id=client_id,
        user_id=username,
        redirect_uri=redirect_uri,
        scopes=requested_scopes,
        expires_at=(datetime.utcnow() + timedelta(minutes=10)).isoformat()
    )
    
    db.auth_codes[code] = auth_code
    
    print(f"✅ Authorization code generated for {username}")
    
    return {
        "code": code,
        "redirect_uri": redirect_uri
    }

@post("/token")
async def token(data: dict) -> TokenResponse:
    grant_type = data.get("grant_type")
    
    if grant_type == "authorization_code":
        code = data.get("code")
        client_id = data.get("client_id")
        client_secret = data.get("client_secret")
        redirect_uri = data.get("redirect_uri")
        
        if not all([code, client_id, client_secret, redirect_uri]):
            raise HTTPException(
                status_code=HTTP_400_BAD_REQUEST,
                detail="Missing required parameters"
            )
        
        client = db.clients.get(client_id)
        if not client:
            raise HTTPException(
                status_code=HTTP_400_BAD_REQUEST,
                detail="Invalid client"
            )
        
        client_secret_hash = hashlib.sha256(client_secret.encode()).hexdigest()
        if client_secret_hash != client.client_secret_hash:
            raise HTTPException(
                status_code=HTTP_401_UNAUTHORIZED,
                detail="Invalid client credentials"
            )
        
        auth_code = db.auth_codes.get(code)
        if not auth_code:
            raise HTTPException(
                status_code=HTTP_400_BAD_REQUEST,
                detail="Invalid authorization code"
            )
        
        if auth_code.client_id != client_id:
            raise HTTPException(
                status_code=HTTP_400_BAD_REQUEST,
                detail="Client mismatch"
            )
        
        if auth_code.redirect_uri != redirect_uri:
            raise HTTPException(
                status_code=HTTP_400_BAD_REQUEST,
                detail="Redirect URI mismatch"
            )
        
        if datetime.fromisoformat(auth_code.expires_at) < datetime.utcnow():
            raise HTTPException(
                status_code=HTTP_400_BAD_REQUEST,
                detail="Authorization code expired"
            )
        
        del db.auth_codes[code]
        
        access_token = create_access_token(
            data={
                "sub": auth_code.user_id,
                "scopes": auth_code.scopes
            },
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        )
        
        refresh_token = create_refresh_token(auth_code.user_id)
        
        print(f"✅ Access token issued for {auth_code.user_id}")
        
        return TokenResponse(
            access_token=access_token,
            token_type="Bearer",
            expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            refresh_token=refresh_token,
            scope=" ".join(auth_code.scopes)
        )
    
    elif grant_type == "refresh_token":
        refresh_token_value = data.get("refresh_token")
        
        if not refresh_token_value:
            raise HTTPException(
                status_code=HTTP_400_BAD_REQUEST,
                detail="refresh_token required"
            )
        
        token_data = db.refresh_tokens.get(refresh_token_value)
        if not token_data:
            raise HTTPException(
                status_code=HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
        
        user = db.users.get(token_data["user_id"])
        if not user:
            raise HTTPException(
                status_code=HTTP_401_UNAUTHORIZED,
                detail="User not found"
            )
        
        access_token = create_access_token(
            data={
                "sub": user.username,
                "scopes": user.scopes
            },
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        )
        
        print(f"✅ Token refreshed for {user.username}")
        
        return TokenResponse(
            access_token=access_token,
            token_type="Bearer",
            expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            scope=" ".join(user.scopes)
        )
    
    else:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Unsupported grant_type"
        )

@get("/verify")
async def verify_access_token(request: Request) -> dict:
    auth_header = request.headers.get("Authorization")
    
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header"
        )
    
    token = auth_header.split(" ")[1]
    payload = verify_token(token)
    
    return {
        "valid": True,
        "user": payload.get("sub"),
        "scopes": payload.get("scopes", []),
        "expires": payload.get("exp")
    }

@get("/")
async def index() -> dict:
    return {
        "service": "OAuth2 Authentication Server",
        "version": "1.0.0",
        "endpoints": {
            "register_user": "POST /register",
            "register_client": "POST /register-client",
            "authorize": "POST /authorize",
            "token": "POST /token",
            "verify": "GET /verify (requires Bearer token)"
        },
        "grant_types": [
            "authorization_code",
            "refresh_token"
        ],
        "token_expiry": {
            "access_token_minutes": ACCESS_TOKEN_EXPIRE_MINUTES,
            "refresh_token_days": REFRESH_TOKEN_EXPIRE_DAYS
        }
    }

app = Litestar(
    route_handlers=[
        index,
        register_user,
        register_client,
        authorize,
        token,
        verify_access_token
    ],
    debug=True
)