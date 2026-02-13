import requests
from pathlib import Path
import json

BASE_URL = "http://127.0.0.1:8000"

def create_test_files():
    test_dir = Path("test_files")
    test_dir.mkdir(exist_ok=True)
    
    with open(test_dir / "sample.txt", "w") as f:
        f.write("This is a test file for upload validation.\n" * 100)
    
    print("✅ Test files created in 'test_files/' directory")
    print("   - sample.txt")
    print("\nYou can also use your own images/PDFs for testing!")

def test_upload():
    print("\n=== Testing Single File Upload ===")
    
    test_file = Path("test_files/sample.txt")
    if not test_file.exists():
        print("❌ Test file not found. Run create_test_files() first.")
        return
    
    with open(test_file, "rb") as f:
        files = {"data": (test_file.name, f, "text/plain")}
        response = requests.post(f"{BASE_URL}/upload", files=files)
    
    if response.status_code in [200, 201]:
        result = response.json()
        print(f"✅ Upload successful!")
        print(f"   File ID: {result['file_id']}")
        print(f"   Original Name: {result['original_name']}")
        print(f"   Size: {result['size_bytes']} bytes")
        print(f"   Type: {result['mime_type']}")
        return result['file_id']
    else:
        print(f"❌ Upload failed: {response.status_code}")
        print(f"   {response.text}")
        return None

def test_stats():
    print("\n=== Testing Stats ===")
    response = requests.get(f"{BASE_URL}/stats")
    stats = response.json()
    print(f"   Total files: {stats['total_files']}")
    print(f"   Total size: {stats['total_size_mb']} MB")
    print(f"   Thumbnails: {stats['total_thumbnails']}")

def test_list_files():
    print("\n=== Testing File List ===")
    response = requests.get(f"{BASE_URL}/files")
    files = response.json()
    print(f"   Found {len(files)} file(s):")
    for file in files[:5]:
        print(f"   - {file['original_name']} ({file['size_bytes']} bytes, {file['mime_type']})")

if __name__ == "__main__":
    create_test_files()
    file_id = test_upload()
    test_stats()
    test_list_files()
    
    if file_id:
        print(f"\n📥 Download your uploaded file:")
        print(f"   http://127.0.0.1:8000/download/{file_id}")
        print(f"\n   Or use curl:")
        print(f"   curl http://127.0.0.1:8000/download/{file_id} -o downloaded_file.txt")
    
    print("\n📝 Upload your own files:")
    print("   curl -X POST http://127.0.0.1:8000/upload -F 'data=@/path/to/your/file.jpg'")