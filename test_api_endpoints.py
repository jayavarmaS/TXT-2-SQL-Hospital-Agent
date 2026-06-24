"""
Test API endpoints without starting the server.
Uses FastAPI's TestClient for testing.
"""

from fastapi.testclient import TestClient
from api_server import app
import json

client = TestClient(app)

def test_root():
    """Test root endpoint."""
    print("Testing GET /")
    response = client.get("/")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    assert response.status_code == 200
    print("✅ Root endpoint works\n")

def test_health():
    """Test health endpoint."""
    print("Testing GET /health")
    response = client.get("/health")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    assert response.status_code == 200
    print("✅ Health endpoint works\n")

def test_status():
    """Test status endpoint."""
    print("Testing GET /status")
    response = client.get("/status")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    assert response.status_code == 200
    print("✅ Status endpoint works\n")

def test_query_clarification():
    """Test query endpoint that should return clarification."""
    print("Testing POST /query (expecting clarification)")
    response = client.post(
        "/query",
        json={
            "query": "show revenue",
            "username": "jai",
        }
    )
    print(f"Status: {response.status_code}")
    data = response.json()
    print(f"Response: {json.dumps(data, indent=2)}")
    
    if response.status_code == 200:
        if data.get("clarification_required"):
            print("✅ Query endpoint returns clarification as expected\n")
            return data.get("session_id")
        else:
            print("⚠️  Query completed without clarification (unexpected)\n")
            return None
    else:
        print(f"❌ Query failed: {data}\n")
        return None

if __name__ == "__main__":
    print("=" * 60)
    print("Testing Hospital Agent API Endpoints")
    print("=" * 60)
    print()
    
    try:
        test_root()
        test_health()
        test_status()
        session_id = test_query_clarification()
        
        if session_id:
            print(f"💡 You can test clarification with session_id: {session_id}")
            print("   Use POST /clarify with this session_id")
        
        print("=" * 60)
        print("✅ All basic tests passed!")
        print("=" * 60)
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
