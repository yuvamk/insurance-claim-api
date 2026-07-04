def calculate_payout(
    loss_amount: float,
    deductible: float,
    coverage_limit: float,
    policy_state: str,
    cause: str,
    customer_age: int
) -> float:
    """
    Calculate final payout based on policy deductible, coverage limits,
    special CA flood rules, and underage policy holders.
    """
    # 1. Determine effective deductible
    effective_deductible = deductible
    
    # Rule: Flood claims in California (CA) incur an additional 10% deductible (based on loss amount)
    if cause.strip().lower() == "flood" and policy_state.strip().upper() == "CA":
        effective_deductible += 0.10 * loss_amount
        
    # 2. Calculate initial payout (Loss - Deductible) capped by coverage limit and floored at 0
    payout = loss_amount - effective_deductible
    payout = max(0.0, payout)
    payout = min(payout, coverage_limit)
    
    # 3. Rule: Customers younger than 18 receive 50% payout
    if customer_age < 18:
        payout = payout * 0.5
        
    return round(payout, 2)
