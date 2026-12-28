from datetime import datetime, timezone
from typing import Optional


def user_document(name: str, email: str, hashed_password: str,
                   age: Optional[int], monthly_income: Optional[float],
                   risk_appetite: str) -> dict:
    return {
        "name": name,
        "email": email,
        "hashed_password": hashed_password,
        "age": age,
        "monthly_income": monthly_income,
        "risk_appetite": risk_appetite,
        "created_at": datetime.now(timezone.utc),
    }


def user_to_out(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "name": doc["name"],
        "email": doc["email"],
        "age": doc.get("age"),
        "monthly_income": doc.get("monthly_income"),
        "risk_appetite": doc.get("risk_appetite"),
    }
