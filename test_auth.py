#!/usr/bin/env python3
"""
Test script to verify authentication functionality
"""
import requests
import json

BASE_URL = "http://localhost:8000"

def test_authentication():
    print("Testing SCORF PDF Compliance Checker Authentication")
    print("=" * 50)
    
    # Test 1: Access protected endpoint without authentication
    print("\n1. Testing access to protected endpoint without authentication...")
    try:
        response = requests.get(f"{BASE_URL}/api")
        print(f"Status Code: {response.status_code}")
        if response.status_code == 401:
            print("✅ Correctly blocked unauthenticated access")
        else:
            print("❌ Should have been blocked")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 2: Login with correct credentials
    print("\n2. Testing login with correct credentials...")
    try:
        login_data = {
            "username": "admin",
            "password": "admin123"
        }
        response = requests.post(f"{BASE_URL}/login", json=login_data)
        print(f"Status Code: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            session_token = data.get("session_token")
            print("✅ Login successful")
            print(f"Session Token: {session_token[:20]}...")
            
            # Test 3: Access protected endpoint with authentication
            print("\n3. Testing access to protected endpoint with authentication...")
            headers = {"Authorization": f"Bearer {session_token}"}
            response = requests.get(f"{BASE_URL}/api", headers=headers)
            print(f"Status Code: {response.status_code}")
            if response.status_code == 200:
                print("✅ Successfully accessed protected endpoint")
                data = response.json()
                print(f"User: {data.get('user')}")
            else:
                print("❌ Failed to access protected endpoint")
            
            # Test 4: Test logout
            print("\n4. Testing logout...")
            response = requests.post(f"{BASE_URL}/logout", headers=headers)
            print(f"Status Code: {response.status_code}")
            if response.status_code == 200:
                print("✅ Logout successful")
            else:
                print("❌ Logout failed")
                
        else:
            print("❌ Login failed")
            print(f"Response: {response.text}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 5: Login with incorrect credentials
    print("\n5. Testing login with incorrect credentials...")
    try:
        login_data = {
            "username": "admin",
            "password": "wrongpassword"
        }
        response = requests.post(f"{BASE_URL}/login", json=login_data)
        print(f"Status Code: {response.status_code}")
        if response.status_code == 401:
            print("✅ Correctly rejected incorrect credentials")
        else:
            print("❌ Should have rejected incorrect credentials")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    print("\n" + "=" * 50)
    print("Authentication test completed!")

if __name__ == "__main__":
    test_authentication()
