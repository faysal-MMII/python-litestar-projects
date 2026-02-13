# File Upload Service - Litestar

A secure file upload API with validation, thumbnail generation, and metadata tracking.

## Features
- **Multi-file Upload**: Single or batch upload (max 10 files)
- **MIME Type Validation**: Checks actual file content, not just extension
- **Size Limits**: 10 MB per file, 50 MB per batch
- **Thumbnail Generation**: Automatic for images (200x200px)
- **Metadata Tracking**: JSON metadata for each file
- **Download Endpoints**: Retrieve original files and thumbnails

## Installation
```bash
pip install litestar pillow python-magic-bin uvicorn
```

## Usage

Start server:
```bash
python3 run.py
```

Test with Python script:
```bash
python3 test_upload.py
```

Test with HTML form:
Open `upload_form.html` in Firefox

Test with curl:
```bash
curl -X POST http://127.0.0.1:8000/upload -F 'data=@image.jpg'
```

## Allowed File Types
- Images: JPEG, PNG, GIF, WebP
- Documents: PDF, TXT, DOC

## Author
**Umar Muhammad Faisal**
- GitHub: [@faysal-MMII](https://github.com/faysal-MMII)
- Medium: [@Faysal-MMII](https://medium.com/@Faysal-MMII)
- Email: eccodg02@proton.me