"""CLI script to securely provision predefined development Lab & Pharmacy accounts from env."""
from app.database.session import SessionLocal
from app.services.dev_staff_provisioning import provision_dev_staff_accounts


def main() -> None:
    db = SessionLocal()
    try:
        results = provision_dev_staff_accounts(db)
        if not results:
            print("[INFO] No development staff credentials configured or ENVIRONMENT != development.")
            return
        for item in results:
            print(f"[OK] {item['role']} ({item['email']}): {item['status']}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
