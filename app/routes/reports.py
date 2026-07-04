from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List
from app.database import get_db
from app.schemas import StateReportResponse
from app.config import logger

router = APIRouter()

@router.get("/reports/state", response_model=List[StateReportResponse])
def get_state_report(db: Session = Depends(get_db)):
    logger.info("API Request: GET /reports/state")
    
    # Raw SQL Query #2: Calculate summary statistics per state
    query = text("""
        SELECT 
            p.state AS state,
            COUNT(c.claim_id) AS total_claims,
            COALESCE(ROUND(AVG(c.payout), 2), 0.0) AS average_payout,
            COALESCE(MAX(c.payout), 0.0) AS max_payout,
            COALESCE(SUM(c.payout), 0.0) AS total_payout
        FROM claims c
        JOIN policies p ON c.policy_id = p.policy_id
        GROUP BY p.state
        ORDER BY total_payout DESC
    """)
    
    try:
        result = db.execute(query).mappings().all()
        return result
    except Exception as e:
        logger.exception("Exception occurred while generating state report raw SQL query")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "InternalServerError", "message": str(e)}
        )
