import os
from fastapi import status

# Path to the actual test CSV files
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUSTOMER_CSV = os.path.join(BASE_DIR, "customer.csv")
POLICY_CSV = os.path.join(BASE_DIR, "policy.csv")
CLAIMS_CSV = os.path.join(BASE_DIR, "claims.csv")

def test_health_check(client):
    """Test GET /health endpoint."""
    response = client.get("/health")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"
    assert "uptime" in data

def test_upload_success_and_validation(client):
    """Test uploading the provided customer, policy, and claims CSVs."""
    # Ensure test files exist
    assert os.path.exists(CUSTOMER_CSV)
    assert os.path.exists(POLICY_CSV)
    assert os.path.exists(CLAIMS_CSV)
    
    with open(CUSTOMER_CSV, "rb") as f_cust, \
         open(POLICY_CSV, "rb") as f_pol, \
         open(CLAIMS_CSV, "rb") as f_claim:
             
        files = {
            "customer_file": ("customer.csv", f_cust, "text/csv"),
            "policy_file": ("policy.csv", f_pol, "text/csv"),
            "claims_file": ("claims.csv", f_claim, "text/csv")
        }
        
        response = client.post("/upload", files=files)
        assert response.status_code == status.HTTP_201_CREATED
        
        data = response.json()
        assert "total_records" in data
        assert "inserted" in data
        assert "rejected" in data
        assert "errors" in data
        
        # 10 Customers (10 valid, 0 invalid)
        # 12 Policies (10 valid, 1 references C999, 1 duplicate P1002)
        # 15 Claims (9 valid, 1 negative loss, 1 future loss, 1 missing policy, 2 date earlier than policy, 1 duplicate CL001)
        # Total Records = 10 + 12 + 15 = 37
        # Valid Records = 10 + 10 + 9 = 29
        # Rejected Records = 0 + 2 + 6 = 8
        assert data["total_records"] == 37
        assert data["inserted"] == 29
        assert data["rejected"] == 8
        assert len(data["errors"]) == 8
        
        # Verify specific error messages are present
        errors_str = " ".join(data["errors"])
        assert "references non-existing customer 'C999'" in errors_str
        assert "Duplicate Policy ID 'P1002'" in errors_str
        assert "Loss amount cannot be negative" in errors_str
        assert "Loss date cannot be in the future" in errors_str
        assert "not found for claim" in errors_str
        assert "Duplicate Claim ID 'CL001'" in errors_str
        assert "cannot be earlier than policy issue date" in errors_str

def test_upload_missing_files(client):
    """Test upload fails if a required file is missing."""
    with open(CUSTOMER_CSV, "rb") as f_cust:
        files = {
            "customer_file": ("customer.csv", f_cust, "text/csv")
        }
        response = client.post("/upload", files=files)
        # Should fail request validation with 422
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        data = response.json()
        assert data["error"] == "ValidationError"
