"""Source systems and their tables. Each system is a folder (a small data mart) in raw/<set>/."""
SOURCES: dict[str, dict[str, dict[str, type]]] = {
    "eligibility": {           # who is eligible, where, on which plan
        "members": {"member_id": str, "market": str, "plan_id": str, "group_id": str,
                    "eligible_from": str, "eligible_to": str},
    },
    "card_processor": {        # the vendor that runs the benefit card
        "card_accounts": {"card_id": str, "member_id": str, "issued_on": str, "activated_on": str},
        "allowance_loads": {"card_id": str, "load_date": str, "amount": float},
        "transactions": {"txn_id": str, "card_id": str, "txn_date": str, "category": str, "amount": float},
    },
    "card_service_desk": {     # the card vendor's own member call line
        "calls": {"call_id": str, "member_id": str, "call_date": str, "reason": str,
                  "resolved": str, "transferred_to": str},
    },
    "rewards": {               # rewards for healthy activities
        "rewards_earned": {"reward_id": str, "member_id": str, "earned_date": str,
                           "activity": str, "amount": float},
    },
    "contact_center": {        # the health plan's enterprise call center
        "calls": {"call_id": str, "member_id": str, "call_date": str, "reason": str,
                  "resolved": str, "transferred_to": str},
    },
}
