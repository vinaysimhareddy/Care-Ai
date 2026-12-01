"""Safe, admin-governed RAG ingestion & inventory seed utility for Pharmacy Staff."""
import argparse
from pathlib import Path
from typing import List, Optional

from sqlalchemy.orm import Session

from app.ai.knowledge_base import knowledge_base
from app.database.session import SessionLocal
from app.models.pharmacy_inventory import PharmacyInventory
from app.models.user import User, UserRole
from app.schemas.rag import KnowledgeSourceCreate
from app.services.rag_service import rag_service

DEFAULT_PHARMACY_SOP_SOURCE_KEY = "careai-pharmacy-sop-formulary-v1"
DEFAULT_PHARMACY_SOP_TITLE = "CareAI Pharmacy Dispensary SOP, Interaction Rules & Storage Guide"
DEFAULT_PHARMACY_SOP_CITATION = "CareAI Institutional Pharmacy SOP & Clinical Pharmacology Rulebook"
DEFAULT_PHARMACY_SOP_APPROVAL_BASIS = (
    "Approved institutional non-patient dispensary operating procedure and safety rules."
)

DEFAULT_DEV_INVENTORY = [
    {
        "medicine_name": "Lisinopril 20mg",
        "generic_name": "Lisinopril",
        "category": "ACE Inhibitor (Cardiovascular)",
        "dosage_form": "Tablet",
        "strength": "20 mg",
        "stock_quantity": 120,
        "unit": "tablets",
        "reorder_level": 30,
        "storage_instructions": "Store at controlled room temperature 20°C-25°C away from moisture.",
        "precautions": "Monitor serum potassium and renal function; contraindicated in pregnancy.",
        "requires_prescription": True,
    },
    {
        "medicine_name": "Hydrochlorothiazide 12.5mg",
        "generic_name": "Hydrochlorothiazide",
        "category": "Thiazide Diuretic",
        "dosage_form": "Tablet",
        "strength": "12.5 mg",
        "stock_quantity": 95,
        "unit": "tablets",
        "reorder_level": 25,
        "storage_instructions": "Store in a tightly closed, light-resistant container at 20°C-25°C.",
        "precautions": "Assess sulfonamide allergy history and monitor electrolytes.",
        "requires_prescription": True,
    },
    {
        "medicine_name": "Metformin 500mg",
        "generic_name": "Metformin Hydrochloride",
        "category": "Biguanide (Antidiabetic)",
        "dosage_form": "Tablet",
        "strength": "500 mg",
        "stock_quantity": 15,
        "unit": "tablets",
        "reorder_level": 25,
        "storage_instructions": "Store at 20°C-25°C in a dry place.",
        "precautions": "Take with meals to minimize GI upset; assess renal eGFR before dispensing.",
        "requires_prescription": True,
    },
    {
        "medicine_name": "Warfarin 5mg",
        "generic_name": "Warfarin Sodium",
        "category": "Anticoagulant",
        "dosage_form": "Tablet",
        "strength": "5 mg",
        "stock_quantity": 45,
        "unit": "tablets",
        "reorder_level": 20,
        "storage_instructions": "Protect from light; store at 20°C-25°C.",
        "precautions": "Narrow therapeutic index; screen for NSAID, aspirin, and CYP interaction risks.",
        "requires_prescription": True,
    },
    {
        "medicine_name": "Paracetamol 500mg",
        "generic_name": "Acetaminophen",
        "category": "Analgesic / Antipyretic",
        "dosage_form": "Tablet",
        "strength": "500 mg",
        "stock_quantity": 240,
        "unit": "tablets",
        "reorder_level": 40,
        "storage_instructions": "Store below 25°C in original blister pack.",
        "precautions": "Check total daily acetaminophen exposure across combination products.",
        "requires_prescription": False,
    },
]


def seed_default_pharmacy_inventory(db: Session) -> List[PharmacyInventory]:
    """Idempotently ensure baseline development inventory records exist without resetting existing counts."""
    items: List[PharmacyInventory] = []
    for entry in DEFAULT_DEV_INVENTORY:
        existing = (
            db.query(PharmacyInventory)
            .filter(PharmacyInventory.medicine_name == entry["medicine_name"])
            .first()
        )
        if existing is None:
            existing = PharmacyInventory(**entry, is_active=True)
            db.add(existing)
            db.flush()
        items.append(existing)
    db.commit()
    return items


def build_institutional_pharmacy_sop_text(db: Session) -> str:
    """Build non-patient pharmacy SOP text from CareAI dispensary rules, inventory metadata, and interaction rules."""
    inventory_items = (
        db.query(PharmacyInventory)
        .filter(PharmacyInventory.is_active.is_(True))
        .order_by(PharmacyInventory.medicine_name.asc())
        .all()
    )

    lines = [
        "# CareAI Pharmacy Dispensary Workflow & Prescription Verification",
        "Digital prescriptions follow the authorized dispensary lifecycle: PRESCRIBED -> UNDER_REVIEW -> "
        "READY -> DISPENSED (or CANCELLED). Pharmacy staff verify drug-drug, drug-food, and drug-allergy "
        "screening findings, confirm exact dosage, frequency, and duration as ordered, and verify physical stock "
        "before marking a prescription READY or DISPENSED. Ambiguous, incomplete, or potentially unsafe prescriptions "
        "must always be referred to the prescribing doctor; pharmacy AI cannot prescribe, modify dosages, substitute "
        "drugs, or approve prescription-only dispensing.",
        "",
        "# Institutional Drug-Drug & Drug-Food Safety Reference",
    ]

    for rule in knowledge_base.DRUG_DRUG_RULES[:10]:
        lines.append(
            f"Rule: {rule['title']} (Severity: {rule['severity'].value}) — {rule['explanation']} "
            f"Action: {rule['recommended_action']}"
        )

    for rule in knowledge_base.DRUG_FOOD_RULES[:5]:
        lines.append(
            f"Food/Drug Rule ({rule['drug'].title()}): {rule['title']} — {rule['explanation']} "
            f"Action: {rule['recommended_action']}"
        )

    if inventory_items:
        lines.append("")
        lines.append("# Pharmacy Formulary & Storage Guidelines")
        for item in inventory_items:
            rx_req = "Prescription-only" if item.requires_prescription else "OTC / Non-prescription"
            lines.append(
                f"{item.medicine_name} ({item.generic_name or item.medicine_name}) | Category: {item.category} | "
                f"Form: {item.dosage_form} {item.strength} | Status: {rx_req} | "
                f"Storage: {item.storage_instructions or 'Room temperature'} | "
                f"Precautions: {item.precautions or 'Dispense per prescribing guidance.'}"
            )

    return "\n".join(lines).strip()


def ingest_pharmacy_knowledge_source(
    db: Session,
    admin_user: User,
    *,
    source_key: str = DEFAULT_PHARMACY_SOP_SOURCE_KEY,
    title: str = DEFAULT_PHARMACY_SOP_TITLE,
    citation: str = DEFAULT_PHARMACY_SOP_CITATION,
    approval_basis: str = DEFAULT_PHARMACY_SOP_APPROVAL_BASIS,
    content: Optional[str] = None,
):
    """Ingest a non-patient pharmacy knowledge source scoped strictly to PHARMACY_STAFF."""
    body = (content if content is not None else build_institutional_pharmacy_sop_text(db)).strip()
    payload = KnowledgeSourceCreate(
        source_key=source_key,
        title=title,
        citation=citation,
        approval_basis=approval_basis,
        allowed_roles=[UserRole.PHARMACY_STAFF],
        content=body,
        attests_no_patient_data=True,
    )
    return rag_service.add_approved_source(db=db, admin_user=admin_user, request=payload)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed pharmacy inventory and ingest PHARMACY_STAFF RAG sources.")
    parser.add_argument("--admin-email", required=True, help="Email of an active ADMIN user.")
    parser.add_argument("--seed-inventory", action="store_true", help="Idempotently seed baseline pharmacy inventory.")
    parser.add_argument("--file", default=None, help="Optional path to a non-patient markdown/text reference file.")
    parser.add_argument("--source-key", default=DEFAULT_PHARMACY_SOP_SOURCE_KEY)
    parser.add_argument("--title", default=DEFAULT_PHARMACY_SOP_TITLE)
    parser.add_argument("--citation", default=DEFAULT_PHARMACY_SOP_CITATION)
    parser.add_argument("--approval-basis", default=DEFAULT_PHARMACY_SOP_APPROVAL_BASIS)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        admin_user = (
            db.query(User)
            .filter(User.email == args.admin_email.strip().lower(), User.role == UserRole.ADMIN)
            .first()
        )
        if not admin_user:
            raise SystemExit(f"Active ADMIN user not found for email '{args.admin_email}'.")

        if args.seed_inventory:
            items = seed_default_pharmacy_inventory(db)
            print(f"[OK] Verified/seeded {len(items)} pharmacy inventory items.")

        custom_content = Path(args.file).read_text(encoding="utf-8") if args.file else None
        source, chunk_count, created = ingest_pharmacy_knowledge_source(
            db,
            admin_user,
            source_key=args.source_key,
            title=args.title,
            citation=args.citation,
            approval_basis=args.approval_basis,
            content=custom_content,
        )
        action = "Created" if created else "Verified existing"
        print(f"[OK] {action} PHARMACY_STAFF source '{source.source_key}' ({chunk_count} chunks).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
