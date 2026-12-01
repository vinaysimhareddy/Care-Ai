"""Safe, admin-governed RAG ingestion utility for Laboratory Technician reference documents."""
import argparse
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.database.session import SessionLocal
from app.models.lab import LabTest
from app.models.user import User, UserRole
from app.schemas.rag import KnowledgeSourceCreate
from app.services.rag_service import rag_service

DEFAULT_LAB_SOP_SOURCE_KEY = "careai-lab-sop-specimen-workflow-v1"
DEFAULT_LAB_SOP_TITLE = "CareAI Laboratory Specimen Collection & Diagnostic Workflow SOP"
DEFAULT_LAB_SOP_CITATION = "CareAI Institutional Laboratory SOP & Active Diagnostic Catalog"
DEFAULT_LAB_SOP_APPROVAL_BASIS = (
    "Approved institutional non-patient laboratory standard operating procedure and catalog reference."
)


def build_institutional_lab_sop_text(db: Session) -> str:
    """Build non-patient institutional SOP text from CareAI workflow rules and active LabTest catalog."""
    catalog_tests = (
        db.query(LabTest)
        .filter(LabTest.is_active.is_(True))
        .order_by(LabTest.category.asc(), LabTest.test_name.asc())
        .all()
    )

    lines = [
        "# CareAI Laboratory Diagnostic Workflow",
        "Laboratory requisitions progress through these authorized stages: ORDERED -> SAMPLE_PENDING -> "
        "SAMPLE_COLLECTED -> IN_PROGRESS -> RESULTS_ENTERED -> VERIFIED -> RELEASED (or CANCELLED). "
        "AI assistants may explain workflow steps and reference ranges, but only certified laboratory "
        "technicians may enter, verify, or release diagnostic reports.",
        "",
        "# Pre-Analytical Specimen Acceptance & Rejection Criteria",
        "Collected specimens are evaluated using standardized SampleCondition codes: "
        "ACCEPTABLE (sample integrity verified for analysis), HEMOLYZED (red blood cell lysis affecting serum/plasma assays; recollection required), "
        "CLOTTED (improper anticoagulation in EDTA/citrate tubes; recollection required), "
        "INSUFFICIENT (quantity not sufficient for ordered panel; recollection required), and "
        "CONTAMINATED (sterility or container integrity compromised; recollection required). "
        "When a specimen is rejected, order status returns to SAMPLE_PENDING and a new collection is required.",
        "",
        "# Critical Panic Value Escalation & Verification",
        "Analytical entries are screened against reference intervals for NORMAL, LOW, HIGH, and CRITICAL flags. "
        "Critical panic values must be double-checked for analytical validity, documented with verification notes, "
        "and escalated promptly to the ordering physician. Verification locks results prior to release.",
    ]

    if catalog_tests:
        lines.append("")
        lines.append("# Active Laboratory Test Catalog Reference")
        for test in catalog_tests:
            lines.append(
                f"Test: {test.test_name} ({test.test_code}) | Category: {test.category} | "
                f"Specimen: {test.specimen_type} | Reference Range: {test.reference_range or 'Qualitative'} "
                f"{test.unit or ''} | Preparation: {test.preparation_instructions or 'Standard collection'} | "
                f"Turnaround: {test.estimated_turnaround_time or 'Standard'} | "
                f"Purpose: {test.description or 'Diagnostic laboratory assay.'}"
            )

    return "\n".join(lines).strip()


def ingest_lab_knowledge_source(
    db: Session,
    admin_user: User,
    *,
    source_key: str = DEFAULT_LAB_SOP_SOURCE_KEY,
    title: str = DEFAULT_LAB_SOP_TITLE,
    citation: str = DEFAULT_LAB_SOP_CITATION,
    approval_basis: str = DEFAULT_LAB_SOP_APPROVAL_BASIS,
    content: Optional[str] = None,
):
    """Ingest a non-patient laboratory knowledge source scoped strictly to LAB_TECHNICIAN."""
    body = (content if content is not None else build_institutional_lab_sop_text(db)).strip()
    payload = KnowledgeSourceCreate(
        source_key=source_key,
        title=title,
        citation=citation,
        approval_basis=approval_basis,
        allowed_roles=[UserRole.LAB_TECHNICIAN],
        content=body,
        attests_no_patient_data=True,
    )
    return rag_service.add_approved_source(db=db, admin_user=admin_user, request=payload)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest approved LAB_TECHNICIAN RAG knowledge sources.")
    parser.add_argument("--admin-email", required=True, help="Email of an active ADMIN user.")
    parser.add_argument("--file", default=None, help="Optional path to a non-patient markdown/text reference file.")
    parser.add_argument("--source-key", default=DEFAULT_LAB_SOP_SOURCE_KEY)
    parser.add_argument("--title", default=DEFAULT_LAB_SOP_TITLE)
    parser.add_argument("--citation", default=DEFAULT_LAB_SOP_CITATION)
    parser.add_argument("--approval-basis", default=DEFAULT_LAB_SOP_APPROVAL_BASIS)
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

        custom_content = Path(args.file).read_text(encoding="utf-8") if args.file else None
        source, chunk_count, created = ingest_lab_knowledge_source(
            db,
            admin_user,
            source_key=args.source_key,
            title=args.title,
            citation=args.citation,
            approval_basis=args.approval_basis,
            content=custom_content,
        )
        action = "Created" if created else "Verified existing"
        print(f"[OK] {action} LAB_TECHNICIAN source '{source.source_key}' ({chunk_count} chunks).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
