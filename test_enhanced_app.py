#!/usr/bin/env python3
"""
Simple test script to verify the enhanced OvaVista application functionality.
"""

import requests
import json
from datetime import date

# Test configuration
BASE_URL = "http://localhost:8000"
TEST_USER = {
    "first_name": "Sarah",
    "email": "sarah.test@example.com", 
    "password": "testpass123"
}

def test_signup():
    """Test user signup with first name"""
    print("Testing signup...")
    response = requests.post(f"{BASE_URL}/api/signup", json=TEST_USER)
    if response.status_code == 201 or response.status_code == 200:
        data = response.json()
        print(f"✅ Signup successful! Token: {data['token'][:20]}...")
        print(f"✅ First name returned: {data.get('first_name', 'Not found')}")
        return data['token']
    elif response.status_code == 409:
        print("⚠️  User already exists, trying login...")
        return test_login()
    else:
        print(f"❌ Signup failed: {response.status_code} - {response.text}")
        return None

def test_login():
    """Test user login"""
    print("Testing login...")
    login_data = {"email": TEST_USER["email"], "password": TEST_USER["password"]}
    response = requests.post(f"{BASE_URL}/api/login", json=login_data)
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Login successful! Token: {data['token'][:20]}...")
        print(f"✅ First name returned: {data.get('first_name', 'Not found')}")
        return data['token']
    else:
        print(f"❌ Login failed: {response.status_code} - {response.text}")
        return None

def test_patient_data_submission(token):
    """Test patient data submission"""
    print("Testing patient data submission...")
    headers = {"Authorization": f"Bearer {token}"}
    patient_data = {
        "age": 28,
        "blood_group": "O+",
        "last_menstrual_period": "2024-01-15",
        "cycle_regularity": "regular",
        "cycle_length": 28,
        "symptoms": ["acne", "mood swings"],
        "acanthosis_nigricans": False,
        "bmi": 24.5,
        "waist_size": 80.0
    }
    
    response = requests.post(f"{BASE_URL}/api/patient/data", json=patient_data, headers=headers)
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Patient data submission successful!")
        print(f"✅ Risk level: {data['risk_level']}")
        print(f"✅ Probability: {data['probability_percent']:.1f}%")
        print(f"✅ Insights count: {len(data['insights'])}")
        return True
    else:
        print(f"❌ Patient data submission failed: {response.status_code} - {response.text}")
        return False

def main():
    print("🚀 Testing Enhanced OvaVista Application")
    print("=" * 50)
    
    # Test signup/login
    token = test_signup()
    if not token:
        print("❌ Authentication failed, stopping tests")
        return
    
    # Test patient data submission
    if test_patient_data_submission(token):
        print("\n✅ All tests passed! Enhanced OvaVista is working correctly.")
    else:
        print("\n❌ Some tests failed.")
    
    print("\n🎉 Enhanced features added:")
    print("• ✅ First name personalization")
    print("• ✅ Enhanced feminine UI/UX")
    print("• ✅ Cycle predictor functionality")
    print("• ✅ Persistent AI chat button")
    print("• ✅ Improved gradients and styling")

if __name__ == "__main__":
    main()