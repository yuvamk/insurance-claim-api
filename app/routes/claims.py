from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional
from datetime import date
from app.database import get_db
from app.models import Claim, Policy, Customer
from app.schemas import ClaimDetailResponse, ClaimResponse
from app.config import logger

router = APIRouter()

@router.get("/claims/{claim_id}", response_model=ClaimDetailResponse)
def get_claim_details(claim_id: str, db: Session = Depends(get_db)):
    logger.info(f"API Request: GET /claims/{claim_id}")
    
    claim = db.query(Claim).options(
        joinedload(Claim.policy).joinedload(Policy.customer)
    ).filter(Claim.claim_id == claim_id).first()
    
    if not claim:
        msg = f"Claim ID '{claim_id}' not found"
        logger.warning(f"Claim retrieval failure: {msg}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "NotFoundError", "message": msg}
        )
        
    return {
        "claim_id": claim.claim_id,
        "policy_id": claim.policy_id,
        "loss_date": claim.loss_date,
        "loss_amount": claim.loss_amount,
        "cause": claim.cause,
        "payout": claim.payout,
        "policy": claim.policy,
        "customer": claim.policy.customer
    }

@router.get("/claims", response_model=List[ClaimResponse])
def search_claims(
    city: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    cause: Optional[str] = Query(None),
    date_start: Optional[date] = Query(None),
    date_end: Optional[date] = Query(None),
    min_payout: Optional[float] = Query(None),
    max_payout: Optional[float] = Query(None),
    sort_by: str = Query("loss_date"),
    sort_order: str = Query("desc"),
    db: Session = Depends(get_db)
):
    logger.info(
        f"API Request: GET /claims - Filters: city={city}, state={state}, cause={cause}, "
        f"date_start={date_start}, date_end={date_end}, min_payout={min_payout}, "
        f"max_payout={max_payout}, sort_by={sort_by}, sort_order={sort_order}"
    )
    
    query = db.query(Claim).join(Policy).join(Customer)
    
    # Apply filters
    if city:
        query = query.filter(Customer.city.ilike(f"%{city.strip()}%"))
    if state:
        query = query.filter(Policy.state.ilike(state.strip()))
    if cause:
        query = query.filter(Claim.cause.ilike(f"%{cause.strip()}%"))
    if date_start:
        query = query.filter(Claim.loss_date >= date_start)
    if date_end:
        query = query.filter(Claim.loss_date <= date_end)
    if min_payout is not None:
        query = query.filter(Claim.payout >= min_payout)
    if max_payout is not None:
        query = query.filter(Claim.payout <= max_payout)
        
    # Sorting Column Selection
    sort_column = Claim.loss_date
    if sort_by == "payout":
        sort_column = Claim.payout
    elif sort_by == "loss_amount":
        sort_column = Claim.loss_amount
        
    # Sorting Direction
    if sort_order.lower() == "asc":
        query = query.order_by(sort_column.asc())
    else:
        query = query.order_by(sort_column.desc())
        
    try:
        results = query.all()
        return results
    except Exception as e:
        logger.exception("Exception occurred during search claims processing")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "InternalServerError", "message": str(e)}
        )
