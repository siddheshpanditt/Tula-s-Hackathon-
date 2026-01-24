#!/usr/bin/env python3
"""
Test script for advanced lab analysis functionality
"""
import requests
import json

# Test data
BASE_URL = "http://localhost:8000"

def test_advanced_analysis():
    print("Testing Advanced Lab Analysis Endpoint...")
    
    # First, create a test user and get auth token
    signup_data = {
        "email": "test@example.com",
        "password": "testpass123"
    }
    
    try:
        # Signup
        response = requests.post(f"{BASE_URL}/api/signup", json=signup_data)
        if response.status_code == 409:  # User already exists
            # Try login instead
            response = requests.post(f"{BASE_URL}/api/login", json=signup_data)
        
        if response.status_code not in [200, 201]:
            print(f"Auth failed: {response.status_code} - {response.text}")
            return
            
        auth_data = response.json()
        token = auth_data["token"]
        print(f"✓ Authentication successful, token: {token[:20]}...")
        
        # Submit basic patient data first
        patient_data = {
            "age": 28,
            "last_menstrual_period": "2024-01-15",
            "cycle_regularity": "irregular",
            "cycle_length": None,
            "symptoms": ["acne", "weight gain", "mood swings"],
            "acanthosis_nigricans": True,
            "bmi": 26.5,
            "waist_size": 90.0
        }
        
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.post(f"{BASE_URL}/api/patient/data", json=patient_data, headers=headers)
        
        if response.status_code != 200:
            print(f"Basic assessment failed: {response.status_code} - {response.text}")
            return
            
        basic_result = response.json()
        print(f"✓ Basic assessment: {basic_result['risk_level']} risk ({basic_result['probability_percent']:.1f}%)")
        
        # Now test advanced lab analysis
        lab_data = {
            "testosterone": 65.0,  # High
            "fsh": 4.2,
            "lh": 12.8,  # High LH/FSH ratio
            "insulin": 28.5,  # High insulin
            "glucose": 105,  # Slightly elevated
            "cholesterol": 220,
            "triglycerides": 180,  # High
            "vitamin_d": 18.5,  # Low
            "thyroid_tsh": 3.2
        }
        
        response = requests.post(f"{BASE_URL}/api/patient/advanced-analysis", json=lab_data, headers=headers)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✓ Advanced analysis successful!")
            print(f"  Risk Level: {result['risk_level']}")
            print(f"  Probability: {result['probability_percent']:.1f}%")
            print(f"  Insights: {len(result['insights'])} recommendations")
            
            # Print first few insights
            for i, insight in enumerate(result['insights'][:3]):
                print(f"    {i+1}. {insight}")
                
        else:
            print(f"✗ Advanced analysis failed: {response.status_code}")
            print(f"  Error: {response.text}")
            
    except requests.exceptions.ConnectionError:
        print("✗ Connection failed. Make sure the server is running on localhost:8000")
    except Exception as e:
        print(f"✗ Test failed: {e}")

if __name__ == "__main__":
    test_advanced_analysis()