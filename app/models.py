from sqlalchemy import Column, String, Integer, Float, Boolean, Date, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class Customer(Base):
    __tablename__ = "customers"
    
    customer_id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    age = Column(Integer, nullable=False)
    city = Column(String, nullable=False)
    state = Column(String(2), nullable=False)
    is_fraud = Column(Boolean, default=False, nullable=False)
    
    policies = relationship("Policy", back_populates="customer", cascade="all, delete-orphan")

class Policy(Base):
    __tablename__ = "policies"
    
    policy_id = Column(String, primary_key=True, index=True)
    customer_id = Column(String, ForeignKey("customers.customer_id"), nullable=False, index=True)
    policy_issue_date = Column(Date, nullable=False)
    coverage_limit = Column(Float, nullable=False)
    deductible = Column(Float, nullable=False)
    state = Column(String(2), nullable=False)
    
    customer = relationship("Customer", back_populates="policies")
    claims = relationship("Claim", back_populates="policy", cascade="all, delete-orphan")

class Claim(Base):
    __tablename__ = "claims"
    
    claim_id = Column(String, primary_key=True, index=True)
    policy_id = Column(String, ForeignKey("policies.policy_id"), nullable=False, index=True)
    loss_date = Column(Date, nullable=False)
    loss_amount = Column(Float, nullable=False)
    cause = Column(String, nullable=False)
    payout = Column(Float, nullable=False)
    
    policy = relationship("Policy", back_populates="claims")
