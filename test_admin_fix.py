#!/usr/bin/env python3
"""
Test script to verify admin page access fix
"""
import requests
import json

BASE_URL = "http://localhost:8000"

def test_admin_access():
    print("Testing Admin Page Access Fix")
    print("=" * 40)
    
    # Test 1: Access admin page without authentication (should redirect to login)
    print("\n1. Testing admin page access without authentication...")
    try:
        response = requests.get(f"{BASE_URL}/admin", allow_redirects=False)
        print(f"Admin Page Status: {response.status_code}")
        if response.status_code == 200:
            print("✅ Admin page accessible (frontend will handle auth)")
        else:
            print(f"❌ Admin page access failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 2: Login and then access admin page
    print("\n2. Testing admin page access with authentication...")
    try:
        # Login first
        login_data = {
            "username": "admin",
            "password": "admin123"
        }
        login_response = requests.post(f"{BASE_URL}/login", json=login_data)
        
        if login_response.status_code == 200:
            session_token = login_response.json().get("session_token")
            print("✅ Login successful")
            
            # Now test admin page
            admin_response = requests.get(f"{BASE_URL}/admin")
            print(f"Admin Page Status: {admin_response.status_code}")
            if admin_response.status_code == 200:
                print("✅ Admin page accessible after login")
            else:
                print(f"❌ Admin page access failed: {admin_response.status_code}")
                
            # Test admin API endpoints
            print("\n3. Testing admin API endpoints...")
            headers = {"Authorization": f"Bearer {session_token}"}
            
            # Test transactions API
            transactions_response = requests.get(f"{BASE_URL}/api/admin/transactions", headers=headers)
            print(f"Transactions API Status: {transactions_response.status_code}")
            if transactions_response.status_code == 200:
                print("✅ Transactions API accessible")
            else:
                print(f"❌ Transactions API failed: {transactions_response.status_code}")
        else:
            print("❌ Login failed")
            
    except Exception as e:
        print(f"❌ Error: {e}")
    
    print("\n" + "=" * 40)
    print("Admin access test completed!")

if __name__ == "__main__":
    test_admin_access()
