import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
import datetime
from app import app, get_db, PatientData, ai_risk_generator

client = TestClient(app)

# Mock database dependency
def override_get_db():
    return MagicMock()

app.dependency_overrides[get_db] = override_get_db

class TestPatientDataValidation:
    def test_valid_patient_data(self):
        data = PatientData(
            age=25,
            last_menstrual_period=datetime.date(2024, 1, 1),
            cycle_regularity="regular",
            cycle_length=28,
            symptoms=["acne"],
            acanthosis_nigricans=False,
            bmi=22.0,
            waist_size=75.0
        )
        assert data.age == 25
        assert data.cycle_length == 28

    def test_future_lmp_validation(self):
        with pytest.raises(ValueError, match="cannot be in the future"):
            PatientData(
                age=25,
                last_menstrual_period=datetime.date.today() + datetime.timedelta(days=1),
                cycle_regularity="regular",
                cycle_length=28,
                symptoms=[],
                bmi=22.0,
                waist_size=75.0
            )

    def test_regular_cycle_validation(self):
        with pytest.raises(ValueError, match="Regular cycle must have a length"):
            PatientData(
                age=25,
                cycle_regularity="regular",
                cycle_length=None,
                symptoms=[],
                bmi=22.0,
                waist_size=75.0
            )

class TestAIRiskGenerator:
    def test_high_risk_assessment(self):
        data = PatientData(
            age=25,
            cycle_regularity="irregular",
            cycle_length=45,
            symptoms=["excess facial/body hair (hirsutism)", "acne"],
            acanthosis_nigricans=True,
            bmi=32.0,
            waist_size=95.0
        )
        result = ai_risk_generator(data)
        assert result.risk_level == "High"
        assert result.probability_percent == 92.0

    def test_low_risk_assessment(self):
        data = PatientData(
            age=25,
            cycle_regularity="regular",
            cycle_length=28,
            symptoms=[],
            acanthosis_nigricans=False,
            bmi=22.0,
            waist_size=70.0
        )
        result = ai_risk_generator(data)
        assert result.risk_level == "Low"
        assert result.probability_percent == 15.0

class TestAuthEndpoints:
    @patch('app.bcrypt.hashpw')
    @patch('app.bcrypt.checkpw')
    def test_signup_success(self, mock_checkpw, mock_hashpw):
        mock_hashpw.return_value = b'hashed_password'
        
        response = client.post("/api/signup", json={
            "email": "test@example.com",
            "password": "password123"
        })
        assert response.status_code == 200
        data = response.json()
        assert "token" in data
        assert data["user_id"]

    @patch('app.bcrypt.checkpw')
    def test_login_success(self, mock_checkpw):
        mock_checkpw.return_value = True
        
        response = client.post("/api/login", json={
            "email": "test@example.com", 
            "password": "password123"
        })
        assert response.status_code == 200

class TestPatientDataEndpoint:
    @patch('app.authenticate_user')
    def test_submit_patient_data(self, mock_auth):
        mock_auth.return_value = {"user_id": "1", "role": "patient"}
        
        response = client.post("/api/patient/data", json={
            "age": 25,
            "last_menstrual_period": "2024-01-01",
            "cycle_regularity": "regular",
            "cycle_length": 28,
            "symptoms": ["acne"],
            "acanthosis_nigricans": False,
            "bmi": 22.0,
            "waist_size": 75.0
        })
        assert response.status_code == 200
        data = response.json()
        assert "risk_level" in data
        assert "probability_percent" in data
        assert "insights" in data