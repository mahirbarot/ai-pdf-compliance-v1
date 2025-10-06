#!/usr/bin/env python3
"""
Test script to verify admin functionality
"""
import requests
import json
import time

BASE_URL = "http://localhost:8000"

def test_admin_functionality():
    print("Testing SCORF Admin Dashboard Functionality")
    print("=" * 50)
    
    # Test 1: Login to get session token
    print("\n1. Logging in to get session token...")
    try:
        login_data = {
            "username": "admin",
            "password": "admin123"
        }
        response = requests.post(f"{BASE_URL}/login", json=login_data)
        print(f"Login Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            session_token = data.get("session_token")
            print("✅ Login successful")
            print(f"Session Token: {session_token[:20]}...")
            
            headers = {"Authorization": f"Bearer {session_token}"}
            
            # Test 2: Access admin page
            print("\n2. Testing admin page access...")
            response = requests.get(f"{BASE_URL}/admin", headers=headers)
            print(f"Admin Page Status: {response.status_code}")
            if response.status_code == 200:
                print("✅ Admin page accessible")
            else:
                print("❌ Admin page access failed")
            
            # Test 3: Get transactions list
            print("\n3. Testing transactions API...")
            response = requests.get(f"{BASE_URL}/api/admin/transactions", headers=headers)
            print(f"Transactions API Status: {response.status_code}")
            if response.status_code == 200:
                data = response.json()
                transactions = data.get("transactions", [])
                print(f"✅ Found {len(transactions)} transactions")
                
                if transactions:
                    # Test 4: Get transaction details
                    print("\n4. Testing transaction details...")
                    transaction_id = transactions[0]["id"]
                    response = requests.get(f"{BASE_URL}/api/admin/transactions/{transaction_id}", headers=headers)
                    print(f"Transaction Details Status: {response.status_code}")
                    if response.status_code == 200:
                        print("✅ Transaction details accessible")
                        
                        # Test 5: Get PDF
                        print("\n5. Testing PDF access...")
                        response = requests.get(f"{BASE_URL}/api/admin/pdf/{transaction_id}", headers=headers)
                        print(f"PDF Access Status: {response.status_code}")
                        if response.status_code == 200:
                            print("✅ PDF accessible")
                        else:
                            print("❌ PDF access failed")
                    else:
                        print("❌ Transaction details failed")
                else:
                    print("ℹ️  No transactions found to test details")
            else:
                print("❌ Transactions API failed")
                print(f"Response: {response.text}")
            
            # Test 6: Test unauthorized access
            print("\n6. Testing unauthorized access...")
            response = requests.get(f"{BASE_URL}/api/admin/transactions")
            print(f"Unauthorized Access Status: {response.status_code}")
            if response.status_code == 401:
                print("✅ Unauthorized access properly blocked")
            else:
                print("❌ Unauthorized access not blocked")
                
        else:
            print("❌ Login failed")
            print(f"Response: {response.text}")
            
    except Exception as e:
        print(f"❌ Error: {e}")
    
    print("\n" + "=" * 50)
    print("Admin functionality test completed!")

if __name__ == "__main__":
    test_admin_functionality()
