from litestar import Litestar, get, post, Request
from litestar.exceptions import HTTPException
from litestar.status_codes import HTTP_400_BAD_REQUEST, HTTP_429_TOO_MANY_REQUESTS
from dataclasses import dataclass
from typing import List, Optional
import redis
import json
import math

redis_client = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)

@dataclass
class Location:
    ip: str
    city: str
    region: str
    country: str
    latitude: float
    longitude: float
    timezone: str

@dataclass
class ReverseGeocode:
    latitude: float
    longitude: float
    address: str
    city: str
    country: str

@dataclass
class DistanceResult:
    from_location: str
    to_location: str
    distance_km: float
    distance_miles: float

@dataclass
class BatchLookupRequest:
    ips: List[str]

MOCK_IP_DATABASE = {
    "8.8.8.8": Location(
        ip="8.8.8.8",
        city="Mountain View",
        region="California",
        country="United States",
        latitude=37.4056,
        longitude=-122.0775,
        timezone="America/Los_Angeles"
    ),
    "1.1.1.1": Location(
        ip="1.1.1.1",
        city="Sydney",
        region="New South Wales",
        country="Australia",
        latitude=-33.8688,
        longitude=151.2093,
        timezone="Australia/Sydney"
    ),
    "208.67.222.222": Location(
        ip="208.67.222.222",
        city="San Francisco",
        region="California",
        country="United States",
        latitude=37.7749,
        longitude=-122.4194,
        timezone="America/Los_Angeles"
    ),
    "192.168.1.1": Location(
        ip="192.168.1.1",
        city="London",
        region="England",
        country="United Kingdom",
        latitude=51.5074,
        longitude=-0.1278,
        timezone="Europe/London"
    )
}

MOCK_REVERSE_DATABASE = {
    (37.7749, -122.4194): ReverseGeocode(
        latitude=37.7749,
        longitude=-122.4194,
        address="Market St",
        city="San Francisco",
        country="United States"
    ),
    (51.5074, -0.1278): ReverseGeocode(
        latitude=51.5074,
        longitude=-0.1278,
        address="Westminster",
        city="London",
        country="United Kingdom"
    ),
    (-33.8688, 151.2093): ReverseGeocode(
        latitude=-33.8688,
        longitude=151.2093,
        address="George St",
        city="Sydney",
        country="Australia"
    )
}

def check_rate_limit(ip: str) -> bool:
    key = f"rate_limit:{ip}"
    current = redis_client.get(key)
    
    if current is None:
        redis_client.setex(key, 60, 1)
        return True
    
    if int(current) >= 10:
        return False
    
    redis_client.incr(key)
    return True

def get_cached_location(ip: str) -> Optional[Location]:
    cached = redis_client.get(f"location:{ip}")
    if cached:
        data = json.loads(cached)
        return Location(**data)
    return None

def cache_location(ip: str, location: Location) -> None:
    redis_client.setex(
        f"location:{ip}",
        3600,
        json.dumps({
            "ip": location.ip,
            "city": location.city,
            "region": location.region,
            "country": location.country,
            "latitude": location.latitude,
            "longitude": location.longitude,
            "timezone": location.timezone
        })
    )

def calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371
    
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2) ** 2)
    
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    distance = R * c
    
    return round(distance, 2)

@get("/lookup/{ip:str}")
async def lookup_ip(ip: str, request: Request) -> Location:
    client_ip = request.client.host
    
    if not check_rate_limit(client_ip):
        raise HTTPException(
            status_code=HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Maximum 10 requests per minute."
        )
    
    cached = get_cached_location(ip)
    if cached:
        print(f"Cache HIT for IP: {ip}")
        return cached
    
    print(f"Cache MISS for IP: {ip}")
    
    location = MOCK_IP_DATABASE.get(ip)
    if not location:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=f"Location data not found for IP: {ip}"
        )
    
    cache_location(ip, location)
    
    return location

@get("/reverse")
async def reverse_geocode(lat: float, lon: float, request: Request) -> ReverseGeocode:
    client_ip = request.client.host
    
    if not check_rate_limit(client_ip):
        raise HTTPException(
            status_code=HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Maximum 10 requests per minute."
        )
    
    cache_key = f"reverse:{lat}:{lon}"
    cached = redis_client.get(cache_key)
    
    if cached:
        print(f"Cache HIT for coordinates: ({lat}, {lon})")
        data = json.loads(cached)
        return ReverseGeocode(**data)
    
    print(f"Cache MISS for coordinates: ({lat}, {lon})")
    
    closest_match = None
    min_distance = float('inf')
    
    for coords, location in MOCK_REVERSE_DATABASE.items():
        dist = calculate_distance(lat, lon, coords[0], coords[1])
        if dist < min_distance:
            min_distance = dist
            closest_match = location
    
    if not closest_match or min_distance > 50:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="No location found near these coordinates"
        )
    
    redis_client.setex(
        cache_key,
        3600,
        json.dumps({
            "latitude": lat,
            "longitude": lon,
            "address": closest_match.address,
            "city": closest_match.city,
            "country": closest_match.country
        })
    )
    
    return ReverseGeocode(
        latitude=lat,
        longitude=lon,
        address=closest_match.address,
        city=closest_match.city,
        country=closest_match.country
    )

@get("/distance")
async def calculate_distance_between(ip1: str, ip2: str, request: Request) -> DistanceResult:
    client_ip = request.client.host
    
    if not check_rate_limit(client_ip):
        raise HTTPException(
            status_code=HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Maximum 10 requests per minute."
        )
    
    loc1 = get_cached_location(ip1) or MOCK_IP_DATABASE.get(ip1)
    loc2 = get_cached_location(ip2) or MOCK_IP_DATABASE.get(ip2)
    
    if not loc1 or not loc2:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="One or both IPs not found in database"
        )
    
    distance_km = calculate_distance(
        loc1.latitude, loc1.longitude,
        loc2.latitude, loc2.longitude
    )
    
    distance_miles = round(distance_km * 0.621371, 2)
    
    return DistanceResult(
        from_location=f"{loc1.city}, {loc1.country}",
        to_location=f"{loc2.city}, {loc2.country}",
        distance_km=distance_km,
        distance_miles=distance_miles
    )

@post("/batch-lookup")
async def batch_lookup(data: BatchLookupRequest, request: Request) -> List[Location]:
    client_ip = request.client.host
    
    if not check_rate_limit(client_ip):
        raise HTTPException(
            status_code=HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Maximum 10 requests per minute."
        )
    
    if len(data.ips) > 50:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Maximum 50 IPs per batch request"
        )
    
    results = []
    cache_hits = 0
    cache_misses = 0
    
    for ip in data.ips:
        cached = get_cached_location(ip)
        if cached:
            results.append(cached)
            cache_hits += 1
        else:
            location = MOCK_IP_DATABASE.get(ip)
            if location:
                cache_location(ip, location)
                results.append(location)
                cache_misses += 1
    
    print(f"Batch lookup: {cache_hits} hits, {cache_misses} misses")
    
    return results

@get("/stats")
async def cache_stats() -> dict:
    total_keys = len(redis_client.keys("location:*"))
    rate_limit_keys = len(redis_client.keys("rate_limit:*"))
    
    return {
        "cached_locations": total_keys,
        "active_rate_limits": rate_limit_keys,
        "cache_ttl_seconds": 3600,
        "rate_limit_window_seconds": 60,
        "max_requests_per_window": 10
    }

@get("/")
async def index() -> dict:
    return {
        "service": "Geolocation API",
        "version": "1.0.0",
        "endpoints": {
            "lookup": "/lookup/{ip}",
            "reverse_geocode": "/reverse?lat={lat}&lon={lon}",
            "distance": "/distance?ip1={ip1}&ip2={ip2}",
            "batch_lookup": "POST /batch-lookup",
            "stats": "/stats"
        },
        "features": [
            "IP to location lookup",
            "Reverse geocoding",
            "Distance calculation",
            "Redis caching (1 hour TTL)",
            "Rate limiting (10 req/min per IP)",
            "Batch lookup support (max 50 IPs)"
        ]
    }

app = Litestar(
    route_handlers=[
        index,
        lookup_ip,
        reverse_geocode,
        calculate_distance_between,
        batch_lookup,
        cache_stats
    ],
    debug=True
)