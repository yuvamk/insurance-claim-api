from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List
from app.database import get_db
from app.schemas import TopCustomerResponse
from app.config import logger

router = APIRouter()

@router.get("/customers/top", response_model=List[TopCustomerResponse])
def get_top_customers(n: int = Query(10, alias="n", ge=1), db: Session = Depends(get_db)):
    logger.info(f"API Request: GET /customers/top - limit: {n}")
    
    # Raw SQL Query #1: Fetch top customers by cumulative payouts
    query = text("""
        SELECT 
            cust.customer_id,
            cust.name,
            cust.age,
            cust.city,
            cust.state,
            cust.is_fraud,
            SUM(cl.payout) AS total_payout
        FROM customers cust
        JOIN policies pol ON cust.customer_id = pol.customer_id
        JOIN claims cl ON pol.policy_id = cl.policy_id
        GROUP BY cust.customer_id
        ORDER BY total_payout DESC
        LIMIT :limit
    """)
    
    try:
        result = db.execute(query, {"limit": n}).mappings().all()
        return result
    except Exception as e:
        logger.exception("Exception occurred while retrieving top customers raw SQL query")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "InternalServerError", "message": str(e)}
        )
