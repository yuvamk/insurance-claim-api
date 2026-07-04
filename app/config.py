import os
import logging

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./insurance.db")

# Logging configuration
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler()
    ]
)

logger = logging.getLogger("insurance_api")
