from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.validator import validate_and_process_data
from app.schemas import UploadResponse
from app.config import logger

router = APIRouter()

@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_files(
    customer_file: UploadFile = File(...),
    policy_file: UploadFile = File(...),
    claims_file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    logger.info(
        f"API Request: POST /upload - Received files: "
        f"{customer_file.filename}, {policy_file.filename}, {claims_file.filename}"
    )
    
    try:
        customer_content = await customer_file.read()
        policy_content = await policy_file.read()
        claim_content = await claims_file.read()
        
        result = validate_and_process_data(
            customer_content,
            policy_content,
            claim_content,
            db
        )
        return result
    except Exception as e:
        logger.exception("Exception occurred during CSV upload processing")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "InternalServerError", "message": str(e)}
        )
