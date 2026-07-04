# Insurance Claim Processing API

A production-quality REST API built with **FastAPI**, **SQLite**, **SQLAlchemy**, and **Pandas** for processing, validating, and performing analytics on insurance claims.

---

## Technical Stack & Architecture

- **Web Framework**: [FastAPI](https://fastapi.tiangolo.com/) (modern, fast, built-in validation, auto Swagger documentation).
- **ORM / Database**: [SQLAlchemy 2.0](https://www.sqlalchemy.org/) (for mapping, query execution, and transactions).
- **Database Engine**: [SQLite](https://www.sqlite.org/) (stored in local database `insurance.db`).
- **Data Ingestion & Cleaning**: [Pandas](https://pandas.pydata.org/) (for reading, stripping whitespace, parsing dates, and checking relational integrity between CSVs).
- **Validation**: [Pydantic v2](https://docs.pydantic.dev/latest/) (for strict API schema validation).
- **Testing**: [pytest](https://docs.pytest.org/) and `httpx` (for unit & integration testing).

---

## Design Decisions & Assumptions

### 1. Choice of Web Framework (FastAPI)
Although Flask was listed as preferred in the prompt, FastAPI was selected because:
- **Pydantic Validation**: It natively supports robust validation and serializing of structured payloads.
- **Unified Error Responses**: We created custom exception handlers to ensure all input validation failures (including query params and forms) are caught and return a clean, unified format: `{"error": "ValidationError", "message": "..."}`.
- **Swagger Documentation**: The `/docs` interactive playground is automatically generated and updated.

### 2. Business Rules & Payout Calculation
- **Deductible for CA Flood Claims**: Under Rule 7 (*Flood claims in California incur an additional 10% deductible*), the effective deductible is calculated as:
  $$\text{Effective Deductible} = \text{Base Deductible} + (0.10 \times \text{Loss Amount})$$
  This is applied to claims where `cause` is "Flood" and the policy's state is "CA".
- **Capping**: The final payout is capped by the policy's coverage limit and floored at zero:
  $$\text{Payout} = \min(\max(0, \text{Loss Amount} - \text{Effective Deductible}), \text{Coverage Limit})$$
- **Underage Policyholders**: Under Rule 6, if the customer's age is under 18, their final payout is halved:
  $$\text{Final Payout} = \text{Payout} \times 0.5$$

### 3. Fraud Flag Rule
- Under Rule 8 (*If a customer has more than 5 claims, flag the customer as Potential Fraud*), a fraud check runs post-upload. It counts the total claims (historical + new) for each customer. If the count exceeds 5, `is_fraud` is set to `True` on the customer record.

### 4. Raw SQL Queries
To satisfy the database requirements, we bypassed the ORM for two main analytics/reporting endpoints and executed raw SQL statements:
- **`GET /customers/top`**: Performs a raw SQL query with groups and aggregate joins to sum payouts per customer.
- **`GET /reports/state`**: Performs a raw SQL query executing aggregate statistics (`AVG`, `MAX`, `SUM`, `COUNT`) grouped by state.

---

## API Endpoints Reference

### 1. Ingestion
- **`POST /upload`**: Accept the three CSV files (`customer_file`, `policy_file`, and `claims_file`) in a form-data request. It sanitizes whitespaces, validates data types, handles null values, parses dates, validates relational integrity, stores valid rows, and returns a JSON summary listing any validation errors.
  * **Status Code**: `201 Created`

### 2. Retrieval & Search
- **`GET /claims/{claim_id}`**: Retrieves details of a specific claim, including nested customer and policy information, as well as the calculated payout.
- **`GET /claims`**: Allows searching/filtering by `city`, `state`, `cause`, `date_start`/`date_end`, and `min_payout`/`max_payout`. Supports sorting via `sort_by` (`loss_date`, `payout`, `loss_amount`) and `sort_order` (`asc`, `desc`).

### 3. Analytics & Reports
- **`GET /customers/top?n=10`**: Returns the top `n` customers having the highest cumulative payouts. Uses raw SQL query.
- **`GET /reports/state`**: Returns claims statistics (total claims, average, max, and total payout) for each state. Uses raw SQL query.

### 4. Operations
- **`GET /health`**: Returns API status, database connectivity confirmation, and application uptime.

---

## Setup & Run Instructions

### Prerequisites
- Python 3.11+

### Installation Steps

1. **Clone/Navigate to the workspace**:
   ```bash
   cd /Users/yuvamrajput/Downloads/assginment-at-cyberboxer
   ```

2. **Create and activate a virtual environment**:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

### Running the Project

Run the FastAPI application with Uvicorn:
```bash
uvicorn app.main:app --reload
```
The server will start at `http://127.0.0.1:8000`.

- **Swagger Documentation**: Open `http://127.0.0.1:8000/docs` in your browser.
- **Alternative Redoc Documentation**: Open `http://127.0.0.1:8000/redoc`.

### Running Tests

To run the complete unit and integration test suite:
```bash
pytest -v
```
The tests run on an isolated, in-memory SQLite instance using pytest fixtures.
