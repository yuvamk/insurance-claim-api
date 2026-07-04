import io
import pandas as pd
from datetime import datetime, date
from app.config import logger
from app.models import Customer, Policy, Claim
from app.services.calculator import calculate_payout

def validate_and_process_data(customer_content: bytes, policy_content: bytes, claim_content: bytes, db) -> dict:
    errors = []
    total_records = 0

    # 1. Parse Customer CSV
    try:
        df_cust = pd.read_csv(io.BytesIO(customer_content))
        total_records += len(df_cust)
    except Exception as e:
        msg = f"Failed to parse customer CSV: {str(e)}"
        logger.error(msg)
        return {"total_records": 0, "inserted": 0, "rejected": 0, "errors": [msg]}

    # 2. Parse Policy CSV
    try:
        df_pol = pd.read_csv(io.BytesIO(policy_content))
        total_records += len(df_pol)
    except Exception as e:
        msg = f"Failed to parse policy CSV: {str(e)}"
        logger.error(msg)
        return {"total_records": len(df_cust), "inserted": 0, "rejected": len(df_cust), "errors": [msg]}

    # 3. Parse Claims CSV
    try:
        df_claim = pd.read_csv(io.BytesIO(claim_content))
        total_records += len(df_claim)
    except Exception as e:
        msg = f"Failed to parse claims CSV: {str(e)}"
        logger.error(msg)
        return {"total_records": len(df_cust) + len(df_pol), "inserted": 0, "rejected": len(df_cust) + len(df_pol), "errors": [msg]}

    # Trim whitespaces from columns and string values
    for df in [df_cust, df_pol, df_claim]:
        df.columns = df.columns.str.strip()
        for col in df.select_dtypes(include=['object']).columns:
            df[col] = df[col].astype(str).str.strip()

    # Retrieve existing records from Database to check relationships & handle updates
    existing_customers = {c.customer_id: c for c in db.query(Customer).all()}
    existing_policies = {p.policy_id: p for p in db.query(Policy).all()}
    existing_claims = {cl.claim_id: cl for cl in db.query(Claim).all()}

    valid_customers = {}
    valid_policies = {}
    valid_claims = []

    # --- CUSTOMER VALIDATION ---
    seen_cust_ids = set()
    for idx, row in df_cust.iterrows():
        row_num = idx + 2  # 1-indexed plus header row
        cust_id = row.get('customer_id')
        name = row.get('name')
        age_raw = row.get('age')
        city = row.get('city')
        state = row.get('state')

        # Check missing values
        if pd.isna(cust_id) or cust_id == 'nan' or not cust_id:
            msg = f"customer.csv, Row {row_num}: Missing customer_id"
            errors.append(msg)
            logger.warning(msg)
            continue
        if pd.isna(name) or name == 'nan' or not name:
            msg = f"customer.csv, Row {row_num}: Missing name"
            errors.append(msg)
            logger.warning(msg)
            continue
        if pd.isna(city) or city == 'nan' or not city:
            msg = f"customer.csv, Row {row_num}: Missing city"
            errors.append(msg)
            logger.warning(msg)
            continue
        if pd.isna(state) or state == 'nan' or not state:
            msg = f"customer.csv, Row {row_num}: Missing state"
            errors.append(msg)
            logger.warning(msg)
            continue

        try:
            age = int(float(age_raw))
            if age < 0:
                raise ValueError("Age cannot be negative")
        except (ValueError, TypeError):
            msg = f"customer.csv, Row {row_num}: Invalid age value '{age_raw}'"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Check duplicates in CSV
        if cust_id in seen_cust_ids:
            msg = f"customer.csv, Row {row_num}: Duplicate Customer ID '{cust_id}'"
            errors.append(msg)
            logger.warning(msg)
            continue
        seen_cust_ids.add(cust_id)

        valid_customers[cust_id] = {
            "customer_id": cust_id,
            "name": name,
            "age": age,
            "city": city,
            "state": state
        }

    # --- POLICY VALIDATION ---
    seen_policy_ids = set()
    for idx, row in df_pol.iterrows():
        row_num = idx + 2
        pol_id = row.get('policy_id')
        cust_id = row.get('customer_id')
        issue_date_raw = row.get('policy_issue_date')
        coverage_raw = row.get('coverage_limit')
        deductible_raw = row.get('deductible')
        state = row.get('state')

        # Check missing values
        if pd.isna(pol_id) or pol_id == 'nan' or not pol_id:
            msg = f"policy.csv, Row {row_num}: Missing policy_id"
            errors.append(msg)
            logger.warning(msg)
            continue
        if pd.isna(cust_id) or cust_id == 'nan' or not cust_id:
            msg = f"policy.csv, Row {row_num}: Missing customer_id"
            errors.append(msg)
            logger.warning(msg)
            continue
        if pd.isna(issue_date_raw) or issue_date_raw == 'nan' or not issue_date_raw:
            msg = f"policy.csv, Row {row_num}: Missing policy_issue_date"
            errors.append(msg)
            logger.warning(msg)
            continue
        if pd.isna(state) or state == 'nan' or not state:
            msg = f"policy.csv, Row {row_num}: Missing state"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Rule 10: Policies referencing non-existing customers should be rejected.
        if cust_id not in valid_customers and cust_id not in existing_customers:
            msg = f"policy.csv, Row {row_num}: Policy '{pol_id}' references non-existing customer '{cust_id}'"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Validate numbers
        try:
            coverage = float(coverage_raw)
            if coverage < 0:
                raise ValueError()
        except (ValueError, TypeError):
            msg = f"policy.csv, Row {row_num}: Invalid coverage limit '{coverage_raw}'"
            errors.append(msg)
            logger.warning(msg)
            continue

        try:
            deductible = float(deductible_raw)
            if deductible < 0:
                raise ValueError()
        except (ValueError, TypeError):
            msg = f"policy.csv, Row {row_num}: Invalid deductible '{deductible_raw}'"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Parse date
        try:
            issue_date = datetime.strptime(issue_date_raw, "%Y-%m-%d").date()
        except ValueError:
            msg = f"policy.csv, Row {row_num}: Invalid date format '{issue_date_raw}' (expected YYYY-MM-DD)"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Check duplicates in CSV
        if pol_id in seen_policy_ids:
            msg = f"policy.csv, Row {row_num}: Duplicate Policy ID '{pol_id}'"
            errors.append(msg)
            logger.warning(msg)
            continue
        seen_policy_ids.add(pol_id)

        valid_policies[pol_id] = {
            "policy_id": pol_id,
            "customer_id": cust_id,
            "policy_issue_date": issue_date,
            "coverage_limit": coverage,
            "deductible": deductible,
            "state": state
        }

    # --- CLAIM VALIDATION ---
    seen_claim_ids = set()
    today = date.today()
    for idx, row in df_claim.iterrows():
        row_num = idx + 2
        claim_id = row.get('claim_id')
        pol_id = row.get('policy_id')
        loss_date_raw = row.get('loss_date')
        loss_amount_raw = row.get('loss_amount')
        cause = row.get('cause')

        # Check missing values
        if pd.isna(claim_id) or claim_id == 'nan' or not claim_id:
            msg = f"claims.csv, Row {row_num}: Missing claim_id"
            errors.append(msg)
            logger.warning(msg)
            continue
        if pd.isna(pol_id) or pol_id == 'nan' or not pol_id:
            msg = f"claims.csv, Row {row_num}: Missing policy_id"
            errors.append(msg)
            logger.warning(msg)
            continue
        if pd.isna(loss_date_raw) or loss_date_raw == 'nan' or not loss_date_raw:
            msg = f"claims.csv, Row {row_num}: Missing loss_date"
            errors.append(msg)
            logger.warning(msg)
            continue
        if pd.isna(cause) or cause == 'nan' or not cause:
            msg = f"claims.csv, Row {row_num}: Missing cause"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Validate relationship: Policy must exist (in new upload or DB)
        policy_obj = None
        if pol_id in valid_policies:
            policy_obj = valid_policies[pol_id]
        elif pol_id in existing_policies:
            p = existing_policies[pol_id]
            policy_obj = {
                "policy_id": p.policy_id,
                "customer_id": p.customer_id,
                "policy_issue_date": p.policy_issue_date,
                "coverage_limit": p.coverage_limit,
                "deductible": p.deductible,
                "state": p.state
            }
        else:
            msg = f"claims.csv, Row {row_num}: Policy '{pol_id}' not found for claim"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Parse numbers & apply Rule 1
        try:
            loss_amount = float(loss_amount_raw)
            if loss_amount < 0:
                msg = f"claims.csv, Row {row_num}: Loss amount cannot be negative ({loss_amount})"
                errors.append(msg)
                logger.warning(msg)
                continue
        except (ValueError, TypeError):
            msg = f"claims.csv, Row {row_num}: Invalid loss amount '{loss_amount_raw}'"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Parse date
        try:
            loss_date = datetime.strptime(loss_date_raw, "%Y-%m-%d").date()
        except ValueError:
            msg = f"claims.csv, Row {row_num}: Invalid date format '{loss_date_raw}' (expected YYYY-MM-DD)"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Rule 2: Loss date cannot be in the future
        if loss_date > today:
            msg = f"claims.csv, Row {row_num}: Loss date cannot be in the future ({loss_date})"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Rule 3: Claim date cannot be earlier than the policy issue date
        if loss_date < policy_obj['policy_issue_date']:
            msg = f"claims.csv, Row {row_num}: Claim date/loss date ({loss_date}) cannot be earlier than policy issue date ({policy_obj['policy_issue_date']})"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Rule 9 / Duplicate claim ID in CSV
        if claim_id in seen_claim_ids:
            msg = f"claims.csv, Row {row_num}: Duplicate Claim ID '{claim_id}'"
            errors.append(msg)
            logger.warning(msg)
            continue
        seen_claim_ids.add(claim_id)

        # Rule 9 / Duplicate claim ID in Database
        if claim_id in existing_claims:
            msg = f"claims.csv, Row {row_num}: Claim ID '{claim_id}' already exists in database"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Get customer's age for payout calculation
        cust_id = policy_obj['customer_id']
        cust_age = None
        if cust_id in valid_customers:
            cust_age = valid_customers[cust_id]['age']
        elif cust_id in existing_customers:
            cust_age = existing_customers[cust_id].age
        else:
            msg = f"claims.csv, Row {row_num}: Customer reference not found for calculation"
            errors.append(msg)
            logger.warning(msg)
            continue

        # Calculate final payout
        payout = calculate_payout(
            loss_amount=loss_amount,
            deductible=policy_obj['deductible'],
            coverage_limit=policy_obj['coverage_limit'],
            policy_state=policy_obj['state'],
            cause=cause,
            customer_age=cust_age
        )

        valid_claims.append({
            "claim_id": claim_id,
            "policy_id": pol_id,
            "loss_date": loss_date,
            "loss_amount": loss_amount,
            "cause": cause,
            "payout": payout
        })

    # --- SAVE VALID RECORDS TO DATABASE ---
    # Save/Update Customers
    for c_id, c_data in valid_customers.items():
        if c_id in existing_customers:
            c = existing_customers[c_id]
            c.name = c_data['name']
            c.age = c_data['age']
            c.city = c_data['city']
            c.state = c_data['state']
        else:
            db.add(Customer(
                customer_id=c_data['customer_id'],
                name=c_data['name'],
                age=c_data['age'],
                city=c_data['city'],
                state=c_data['state'],
                is_fraud=False
            ))

    # Save/Update Policies
    for p_id, p_data in valid_policies.items():
        if p_id in existing_policies:
            p = existing_policies[p_id]
            p.customer_id = p_data['customer_id']
            p.policy_issue_date = p_data['policy_issue_date']
            p.coverage_limit = p_data['coverage_limit']
            p.deductible = p_data['deductible']
            p.state = p_data['state']
        else:
            db.add(Policy(
                policy_id=p_data['policy_id'],
                customer_id=p_data['customer_id'],
                policy_issue_date=p_data['policy_issue_date'],
                coverage_limit=p_data['coverage_limit'],
                deductible=p_data['deductible'],
                state=p_data['state']
            ))

    # Save Claims
    for c_data in valid_claims:
        db.add(Claim(
            claim_id=c_data['claim_id'],
            policy_id=c_data['policy_id'],
            loss_date=c_data['loss_date'],
            loss_amount=c_data['loss_amount'],
            cause=c_data['cause'],
            payout=c_data['payout']
        ))

    # Commit initial additions/modifications to make them queryable for fraud calculation
    db.commit()

    # Rule 8: If a customer has more than 5 claims, flag as Potential Fraud
    all_customers = db.query(Customer).all()
    for cust in all_customers:
        claim_count = db.query(Claim).join(Policy).filter(Policy.customer_id == cust.customer_id).count()
        cust.is_fraud = (claim_count > 5)
    db.commit()

    inserted_count = len(valid_customers) + len(valid_policies) + len(valid_claims)
    rejected_count = total_records - inserted_count

    summary_msg = f"Upload Ingestion Summary: total={total_records}, inserted={inserted_count}, rejected={rejected_count}, errors={len(errors)}"
    logger.info(summary_msg)

    return {
        "total_records": total_records,
        "inserted": inserted_count,
        "rejected": rejected_count,
        "errors": errors
    }
