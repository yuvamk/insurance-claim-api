import os
from fastapi import status

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUSTOMER_CSV = os.path.join(BASE_DIR, "customer.csv")
POLICY_CSV = os.path.join(BASE_DIR, "policy.csv")
CLAIMS_CSV = os.path.join(BASE_DIR, "claims.csv")

def seed_database(client):
    """Helper function to upload test data to seed DB."""
    with open(CUSTOMER_CSV, "rb") as f_cust, \
         open(POLICY_CSV, "rb") as f_pol, \
         open(CLAIMS_CSV, "rb") as f_claim:
             
        files = {
            "customer_file": ("customer.csv", f_cust, "text/csv"),
            "policy_file": ("policy.csv", f_pol, "text/csv"),
            "claims_file": ("claims.csv", f_claim, "text/csv")
        }
        client.post("/upload", files=files)

def test_get_claim_details_standard(client):
    """Test standard payout calculation for a regular claim (CL001)."""
    seed_database(client)
    
    # CL001,P1001,2023-06-15,25000,Fire
    # Policy P1001 details: C001, coverage_limit 50000, deductible 1000, state TX
    # Customer C001 details: John Smith, age 35, Dallas, TX
    # Calculated Payout: 25000 - 1000 = 24000
    response = client.get("/claims/CL001")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["claim_id"] == "CL001"
    assert data["payout"] == 24000.0
    assert data["customer"]["name"] == "John Smith"
    assert data["policy"]["policy_id"] == "P1001"

def test_get_claim_details_underage(client):
    """Test underage 50% payout reduction rule (CL003)."""
    seed_database(client)
    
    # CL003,P1003,2024-02-01,10000,Theft
    # Policy P1003 details: C003, coverage_limit 75000, deductible 2000, state CA
    # Customer C003 details: Bob Williams, age 16, Los Angeles, CA
    # Calculated Payout: (10000 - 2000) * 0.5 = 4000.0
    response = client.get("/claims/CL003")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["claim_id"] == "CL003"
    assert data["payout"] == 4000.0
    assert data["customer"]["age"] == 16

def test_get_claim_details_ca_flood(client):
    """Test CA Flood claim additional 10% deductible rule (CL002)."""
    seed_database(client)
    
    # CL002,P1002,2023-01-20,50000,Flood
    # Policy P1002 details: C002, coverage_limit 150000, deductible 5000, state CA
    # Customer C002 details: Alice Johnson, age 42, San Francisco, CA
    # Deductible: 5000 + (10% of 50000) = 10000
    # Calculated Payout: 50000 - 10000 = 40000
    response = client.get("/claims/CL002")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["claim_id"] == "CL002"
    assert data["payout"] == 40000.0

def test_get_claim_details_coverage_limit(client):
    """Test claim payout capped at the policy coverage limit (CL008)."""
    seed_database(client)
    
    # CL008,P1008,2023-04-10,120000,Flood
    # Policy P1008 details: C008, coverage_limit 90000, deductible 2500, state WA
    # Base Payout: 120000 - 2500 = 117500.0
    # Capped Payout: 90000.0
    response = client.get("/claims/CL008")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["claim_id"] == "CL008"
    assert data["payout"] == 90000.0

def test_get_claim_not_found(client):
    """Test retrieving non-existent claim ID returns 404."""
    response = client.get("/claims/CL_NONEXISTENT")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    data = response.json()
    assert data["error"] == "NotFoundError"
    assert "not found" in data["message"]

def test_search_claims_filtering(client):
    """Test searching claims using multiple filters."""
    seed_database(client)
    
    # 1. Filter by cause
    response = client.get("/claims?cause=Fire")
    assert response.status_code == status.HTTP_200_OK
    claims = response.json()
    assert len(claims) >= 1
    for claim in claims:
        assert claim["cause"].lower() == "fire"
        
    # 2. Filter by state
    response = client.get("/claims?state=TX")
    assert response.status_code == status.HTTP_200_OK
    claims = response.json()
    assert len(claims) >= 1
    # CL001 is P1001 in TX, check it exists
    assert any(c["claim_id"] == "CL001" for c in claims)
    
    # 3. Filter by payout range
    response = client.get("/claims?min_payout=10000&max_payout=80000")
    assert response.status_code == status.HTTP_200_OK
    claims = response.json()
    # Payouts of CL002 (40000), CL010 (8000), CL014 (22000)
    # CL010 (8000) is out of range, CL002 and CL014 should be inside
    assert any(c["claim_id"] == "CL002" for c in claims)
    assert not any(c["claim_id"] == "CL010" for c in claims)

def test_search_claims_sorting(client):
    """Test sorting search results by fields and direction."""
    seed_database(client)
    
    # Sort by loss_amount descending
    response = client.get("/claims?sort_by=loss_amount&sort_order=desc")
    assert response.status_code == status.HTTP_200_OK
    claims = response.json()
    amounts = [c["loss_amount"] for c in claims]
    assert amounts == sorted(amounts, reverse=True)
    
    # Sort by payout ascending
    response = client.get("/claims?sort_by=payout&sort_order=asc")
    assert response.status_code == status.HTTP_200_OK
    claims = response.json()
    payouts = [c["payout"] for c in claims]
    assert payouts == sorted(payouts)

def test_top_customers(client):
    """Test the top customers endpoint (Raw SQL Query 1)."""
    seed_database(client)
    
    # Fetch top 3 customers
    response = client.get("/customers/top?n=3")
    assert response.status_code == status.HTTP_200_OK
    top_custs = response.json()
    assert len(top_custs) == 3
    assert "total_payout" in top_custs[0]
    # Check descending order
    assert top_custs[0]["total_payout"] >= top_custs[1]["total_payout"]

def test_state_report(client):
    """Test the state summary report endpoint (Raw SQL Query 2)."""
    seed_database(client)
    
    response = client.get("/reports/state")
    assert response.status_code == status.HTTP_200_OK
    report = response.json()
    assert len(report) >= 1
    # Check format and elements
    first_item = report[0]
    assert "state" in first_item
    assert "total_claims" in first_item
    assert "average_payout" in first_item
    assert "max_payout" in first_item
    assert "total_payout" in first_item
