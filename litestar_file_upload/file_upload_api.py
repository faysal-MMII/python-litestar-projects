from litestar import Litestar, post, get
from litestar.datastructures import UploadFile
from litestar.exceptions import HTTPException
from litestar.status_codes import HTTP_400_BAD_REQUEST, HTTP_413_REQUEST_ENTITY_TOO_LARGE
from litestar.response import File as FileResponse
from litestar.params import Body
from dataclasses import dataclass
from typing import List, Optional, Annotated
from pathlib import Path
from PIL import Image
import magic
import hashlib
import json
from datetime import datetime

UPLOAD_DIR = Path("uploads")
THUMBNAIL_DIR = Path("thumbnails")
UPLOAD_DIR.mkdir(exist_ok=True)
THUMBNAIL_DIR.mkdir(exist_ok=True)

MAX_FILE_SIZE = 10 * 1024 * 1024
ALLOWED_IMAGE_TYPES = ["image/jpeg", "image/png", "image/gif", "image/webp"]
ALLOWED_DOCUMENT_TYPES = ["application/pdf", "text/plain", "application/msword"]
ALLOWED_TYPES = ALLOWED_IMAGE_TYPES + ALLOWED_DOCUMENT_TYPES

@dataclass
class FileMetadata:
    file_id: str
    original_name: str
    stored_name: str
    mime_type: str
    size_bytes: int
    upload_time: str
    has_thumbnail: bool
    thumbnail_path: Optional[str] = None

def get_file_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()[:16]

def validate_file_type(content: bytes, filename: str) -> str:
    mime = magic.Magic(mime=True)
    detected_type = mime.from_buffer(content)
    
    if detected_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=f"File type '{detected_type}' not allowed. Allowed: {', '.join(ALLOWED_TYPES)}"
        )
    
    return detected_type

def create_thumbnail(image_path: Path, thumbnail_path: Path, size=(200, 200)) -> None:
    try:
        with Image.open(image_path) as img:
            img.thumbnail(size, Image.Resampling.LANCZOS)
            img.save(thumbnail_path, optimize=True, quality=85)
    except Exception as e:
        print(f"Thumbnail creation failed: {e}")

def save_metadata(metadata: FileMetadata) -> None:
    metadata_file = UPLOAD_DIR / f"{metadata.file_id}_metadata.json"
    with open(metadata_file, "w") as f:
        json.dump({
            "file_id": metadata.file_id,
            "original_name": metadata.original_name,
            "stored_name": metadata.stored_name,
            "mime_type": metadata.mime_type,
            "size_bytes": metadata.size_bytes,
            "upload_time": metadata.upload_time,
            "has_thumbnail": metadata.has_thumbnail,
            "thumbnail_path": metadata.thumbnail_path
        }, f, indent=2)

@post("/upload")
async def upload_file(data: Annotated[UploadFile, Body(media_type="multipart/form-data")]) -> FileMetadata:
    content = await data.read()
    file_size = len(content)
    
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size {file_size} bytes exceeds maximum {MAX_FILE_SIZE} bytes (10 MB)"
        )
    
    if file_size == 0:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Empty file not allowed"
        )
    
    mime_type = validate_file_type(content, data.filename)
    
    file_hash = get_file_hash(content)
    file_extension = Path(data.filename).suffix
    stored_name = f"{file_hash}{file_extension}"
    file_path = UPLOAD_DIR / stored_name
    
    with open(file_path, "wb") as f:
        f.write(content)
    
    has_thumbnail = False
    thumbnail_path = None
    
    if mime_type in ALLOWED_IMAGE_TYPES:
        thumbnail_name = f"{file_hash}_thumb{file_extension}"
        thumbnail_full_path = THUMBNAIL_DIR / thumbnail_name
        create_thumbnail(file_path, thumbnail_full_path)
        has_thumbnail = True
        thumbnail_path = str(thumbnail_full_path)
    
    metadata = FileMetadata(
        file_id=file_hash,
        original_name=data.filename,
        stored_name=stored_name,
        mime_type=mime_type,
        size_bytes=file_size,
        upload_time=datetime.now().isoformat(),
        has_thumbnail=has_thumbnail,
        thumbnail_path=thumbnail_path
    )
    
    save_metadata(metadata)
    
    print(f"✅ Uploaded: {data.filename} ({file_size} bytes, {mime_type})")
    if has_thumbnail:
        print(f"   Thumbnail created")
    
    return metadata

@post("/upload-multiple")
async def upload_multiple_files(data: Annotated[List[UploadFile], Body(media_type="multipart/form-data")]) -> List[FileMetadata]:
    if len(data) > 10:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Maximum 10 files per upload"
        )
    
    results = []
    total_size = 0
    
    for file in data:
        content = await file.read()
        file_size = len(content)
        total_size += file_size
        
        if total_size > 50 * 1024 * 1024:
            raise HTTPException(
                status_code=HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Total upload size exceeds 50 MB"
            )
        
        if file_size > MAX_FILE_SIZE:
            continue
        
        if file_size == 0:
            continue
        
        mime_type = validate_file_type(content, file.filename)
        
        file_hash = get_file_hash(content)
        file_extension = Path(file.filename).suffix
        stored_name = f"{file_hash}{file_extension}"
        file_path = UPLOAD_DIR / stored_name
        
        with open(file_path, "wb") as f:
            f.write(content)
        
        has_thumbnail = False
        thumbnail_path = None
        
        if mime_type in ALLOWED_IMAGE_TYPES:
            thumbnail_name = f"{file_hash}_thumb{file_extension}"
            thumbnail_full_path = THUMBNAIL_DIR / thumbnail_name
            create_thumbnail(file_path, thumbnail_full_path)
            has_thumbnail = True
            thumbnail_path = str(thumbnail_full_path)
        
        metadata = FileMetadata(
            file_id=file_hash,
            original_name=file.filename,
            stored_name=stored_name,
            mime_type=mime_type,
            size_bytes=file_size,
            upload_time=datetime.now().isoformat(),
            has_thumbnail=has_thumbnail,
            thumbnail_path=thumbnail_path
        )
        
        save_metadata(metadata)
        results.append(metadata)
    
    print(f"✅ Batch upload: {len(results)} files ({total_size} bytes total)")
    
    return results

@get("/download/{file_id:str}")
async def download_file(file_id: str) -> FileResponse:
    metadata_file = UPLOAD_DIR / f"{file_id}_metadata.json"
    
    if not metadata_file.exists():
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=f"File ID '{file_id}' not found"
        )
    
    with open(metadata_file) as f:
        metadata = json.load(f)
    
    file_path = UPLOAD_DIR / metadata["stored_name"]
    
    if not file_path.exists():
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="File not found on disk"
        )
    
    return FileResponse(
        path=file_path,
        filename=metadata["original_name"],
        media_type=metadata["mime_type"]
    )

@get("/thumbnail/{file_id:str}")
async def get_thumbnail(file_id: str) -> FileResponse:
    metadata_file = UPLOAD_DIR / f"{file_id}_metadata.json"
    
    if not metadata_file.exists():
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=f"File ID '{file_id}' not found"
        )
    
    with open(metadata_file) as f:
        metadata = json.load(f)
    
    if not metadata.get("has_thumbnail"):
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="No thumbnail available for this file"
        )
    
    thumbnail_path = Path(metadata["thumbnail_path"])
    
    if not thumbnail_path.exists():
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Thumbnail not found on disk"
        )
    
    return FileResponse(
        path=thumbnail_path,
        media_type=metadata["mime_type"]
    )

@get("/files")
async def list_files() -> List[FileMetadata]:
    files = []
    
    for metadata_file in UPLOAD_DIR.glob("*_metadata.json"):
        with open(metadata_file) as f:
            data = json.load(f)
            files.append(FileMetadata(**data))
    
    files.sort(key=lambda x: x.upload_time, reverse=True)
    
    return files

@get("/stats")
async def get_stats() -> dict:
    total_files = len(list(UPLOAD_DIR.glob("*_metadata.json")))
    total_size = sum(f.stat().st_size for f in UPLOAD_DIR.glob("*") if not f.name.endswith("_metadata.json"))
    total_thumbnails = len(list(THUMBNAIL_DIR.glob("*")))
    
    return {
        "total_files": total_files,
        "total_size_bytes": total_size,
        "total_size_mb": round(total_size / (1024 * 1024), 2),
        "total_thumbnails": total_thumbnails,
        "max_file_size_mb": MAX_FILE_SIZE / (1024 * 1024),
        "allowed_types": ALLOWED_TYPES
    }

@get("/")
async def index() -> dict:
    return {
        "service": "File Upload Service",
        "version": "1.0.0",
        "endpoints": {
            "upload": "POST /upload (form-data: file)",
            "upload_multiple": "POST /upload-multiple (form-data: files[])",
            "download": "GET /download/{file_id}",
            "thumbnail": "GET /thumbnail/{file_id}",
            "list_files": "GET /files",
            "stats": "GET /stats"
        },
        "limits": {
            "max_file_size_mb": 10,
            "max_batch_files": 10,
            "max_batch_size_mb": 50
        },
        "allowed_types": ALLOWED_TYPES
    }

app = Litestar(
    route_handlers=[
        index,
        upload_file,
        upload_multiple_files,
        download_file,
        get_thumbnail,
        list_files,
        get_stats
    ],
    debug=True
)