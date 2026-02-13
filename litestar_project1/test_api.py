import requests
import json

BASE_URL = "http://127.0.0.1:8000"

def test_index():
    print("\n=== Testing Index ===")
    response = requests.get(f"{BASE_URL}/")
    print(json.dumps(response.json(), indent=2))

def test_ip_lookup():
    print("\n=== Testing IP Lookup ===")
    ips = ["8.8.8.8", "1.1.1.1", "8.8.8.8"]
    
    for ip in ips:
        response = requests.get(f"{BASE_URL}/lookup/{ip}")
        print(f"\nIP: {ip}")
        print(json.dumps(response.json(), indent=2))

def test_reverse_geocode():
    print("\n=== Testing Reverse Geocoding ===")
    coords = [
        (37.7749, -122.4194),
        (51.5074, -0.1278)
    ]
    
    for lat, lon in coords:
        response = requests.get(f"{BASE_URL}/reverse?lat={lat}&lon={lon}")
        print(f"\nCoordinates: ({lat}, {lon})")
        print(json.dumps(response.json(), indent=2))

def test_distance():
    print("\n=== Testing Distance Calculation ===")
    response = requests.get(f"{BASE_URL}/distance?ip1=8.8.8.8&ip2=1.1.1.1")
    print(json.dumps(response.json(), indent=2))

def test_batch_lookup():
    print("\n=== Testing Batch Lookup ===")
    data = {
        "ips": ["8.8.8.8", "1.1.1.1", "208.67.222.222", "192.168.1.1"]
    }
    response = requests.post(f"{BASE_URL}/batch-lookup", json=data)
    print(json.dumps(response.json(), indent=2))

def test_stats():
    print("\n=== Testing Cache Stats ===")
    response = requests.get(f"{BASE_URL}/stats")
    print(json.dumps(response.json(), indent=2))

if __name__ == "__main__":
    print("Starting Geolocation API Tests...")
    
    test_index()
    test_ip_lookup()
    test_reverse_geocode()
    test_distance()
    test_batch_lookup()
    test_stats()
    
    print("\n✅ All tests completed!")