# Patient Chat, Approved RAG, and Doctor Booking: Local Verification

This runbook describes a local development flow only. It does not initialize a database, contact Gemini, or certify production readiness.

## Configuration and schema setup

Use the environment variable names already read by the application:

- Backend: `DATABASE_URL`, `SECRET_KEY`, `ENVIRONMENT`, `DEBUG`, `ALLOWED_ORIGINS`, `AI_PROVIDER`, `GEMINI_API_KEY`, `AI_MODEL_NAME`, and `RAG_EMBEDDING_MODEL`.
- Frontend: `VITE_API_URL` or `VITE_API_BASE_URL`.

Do not commit `.env` files or paste their values into logs or support requests. The SQLite value in `backend/.env.example` is for isolated tests; the README notes that the full Alembic chain contains PostgreSQL-specific operations. For local runtime, configure a dedicated local PostgreSQL database, verify its target without showing credentials, and run migrations from `backend/`:

```powershell
cd D:\capstone\CareAI-SaaS\backend
python -m alembic heads
python -m alembic upgrade head
```

The upgrade command changes the database. Run it only after confirming that `DATABASE_URL` targets the intended disposable/local development database. Do not use `Base.metadata.create_all()` as a replacement for Alembic history. The RAG migration is `e8f1c6a9d204`, following assignment revision `f4b7c8d9e012`; no migration was run while preparing this runbook.

For local application startup, use the configured ports:

```powershell
# Terminal 1, from backend/
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload

# Terminal 2, from frontend/
npm run dev -- --host 127.0.0.1 --port 5174
```

`GET http://127.0.0.1:8001/api/health` confirms that the process responds. It does not verify database readiness, Gemini configuration, or that RAG sources exist.

## Repeatable integration and unit test execution

From `backend/`, run:

```powershell
python -m pytest -q tests/test_patient_chat_booking_flow.py tests/test_rag_service.py tests/test_rag_api.py tests/test_doctor_availability.py tests/test_appointments.py
```

The tests verify that:

1. A patient chat turn retrieves a patient-approved source and returns its server-validated citation token `[S1]`.
2. Doctor-only source text and another synthetic patient's records are strictly excluded from the prompt.
3. Approved doctor search matches approved doctor specialty, clinical bio, and clinician full name (`User.full_name`).
4. The live availability service excludes unavailable dates and already booked/pending time slots.
5. No appointment exists before the patient's explicit review and confirmation step; the appointment service then creates a `PENDING` request with doctor row-locking.
6. Starlette `TestClient` API tests (`test_rag_api.py`, `test_ai_assistant.py`, `test_role_specific_ai.py`) execute and pass synchronously in sub-second time.

## Manual patient workflow

1. Start the local PostgreSQL database and apply the Alembic chain only after verifying the local target.
2. Create or seed a doctor, complete profile review, and set an active availability window through the existing doctor workflow.
3. As an administrator, add reviewed non-patient text through `POST /api/v1/ai-assistant/knowledge-sources`. Gemini embeddings are needed for real ingestion; test fixtures use fake embeddings instead.
4. Start the backend and frontend using the commands above. Sign in as a patient.
5. Ask a health question or request help finding a clinician. For a matching patient query (for example, a headache-related query), the chat shows a doctor search card. Search is based on the user's query matched against approved doctors' specialty and profile text; it does not invent doctor names or specialties.
6. Select a returned doctor. The UI calls the existing live slot endpoint for the selected date. Choose one of the returned slots and enter a reason.
7. Review the doctor, specialty, date, time, duration, and reason. Only the explicit **Confirm and send request** action calls the existing appointment API.
8. Confirm that the response displays the actual appointment ID and status. The existing service creates a `PENDING` appointment request; the doctor must confirm it separately.

Example read-only discovery calls with synthetic values:

```text
GET /api/v1/doctors/directory?q=headache
GET /api/v1/doctors/42/available-slots?date=2030-05-20
```

Example booking payload (send only after the patient reviews and confirms the details):

```json
{
  "doctor_id": 42,
  "scheduled_start": "2030-05-20T09:30:00",
  "scheduled_end": "2030-05-20T10:00:00",
  "reason": "Synthetic follow-up request"
}
```

The slot endpoint returns timezone-naive values. The chat UI preserves the returned wall-clock date and time, but the application has no explicit doctor/patient timezone policy yet. Availability can change after retrieval; the appointment service rechecks overlap and returns a conflict if the slot has been taken. The PostgreSQL row lock added around the doctor lookup is intended to serialize concurrent requests, but that behavior still needs a PostgreSQL integration test.

## Known limits

- Knowledge corpus size: Without admin-approved sources or authorized patient live records, chat abstains safely. Real embedding and generation quality depends on administrative ingestion of high-quality approved clinical guidelines.
- Knowledge-source ingestion accepts admin-submitted text and an administrator attestation (`attests_no_patient_data=True`); it relies on administrative governance rather than automated PHI anonymization.
- Doctor matching searches approved doctor specialty, clinical bio, and clinician full name; specialty matching is string-based rather than backed by a formalized medical taxonomy (e.g. SNOMED-CT).
- Timezone representation: The slot endpoint and appointments currently operate on wall-clock local date/time strings; an explicit multi-region timezone translation policy across cross-timezone consultations remains future scope.
- Database locking: SQLite tests verify service logic and transactional correctness; PostgreSQL row-level locking (`with_for_update`) serializes concurrent booking requests in production environments.
