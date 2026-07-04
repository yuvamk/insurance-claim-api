from pydantic import BaseModel, ConfigDict, Field
from datetime import date
from typing import List, Optional

class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_id: str
    name: str
    age: int
    city: str
    state: str
    is_fraud: bool

class PolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    policy_id: str
    customer_id: str
    policy_issue_date: date
    coverage_limit: float
    deductible: float
    state: str

class ClaimResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    claim_id: str
    policy_id: str
    loss_date: date
    loss_amount: float
    cause: str
    payout: float

class ClaimDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    claim_id: str
    policy_id: str
    loss_date: date
    loss_amount: float
    cause: str
    payout: float
    policy: PolicyResponse
    customer: CustomerResponse

class UploadResponse(BaseModel):
    total_records: int
    inserted: int
    rejected: int
    errors: List[str]

class TopCustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_id: str
    name: str
    age: int
    city: str
    state: str
    is_fraud: bool
    total_payout: float

class StateReportResponse(BaseModel):
    state: str
    total_claims: int
    average_payout: float
    max_payout: float
    total_payout: float

class HealthCheckResponse(BaseModel):
    status: str
    database: str
    uptime: str
