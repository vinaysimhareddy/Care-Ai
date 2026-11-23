
"""API authorization and response-safety tests for knowledge source management."""
from app.ai.client import ai_client
from app.core.security import create_access_token
from app.models.user import User, UserRole


def create_user(db_session, email: str, role: UserRole) -> User:
    user = User(
        email=email,
        hashed_password="test-hash",
        full_name=f"Test {role.value}",
        role=role,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def headers_for(user: User) -> dict:
    token = create_access_token(subject=str(user.id), role=user.role.value)
    return {"Authorization": f"Bearer {token}"}


def source_payload():
    return {
        "source_key": "approved-workflow-guide-v1",
        "title": "Approved workflow guide",
        "citation": "https://example.test/workflow-guide",
        "approval_basis": "Reviewed against the organization's approved source policy.",
        "allowed_roles": ["LAB_TECHNICIAN"],
        "content": "# Overview\n" + "Trusted workflow guidance for an authorized role. " * 12,
        "attests_no_patient_data": True,
    }


def test_admin_can_ingest_and_deactivate_without_source_text_in_responses(client, db_session, monkeypatch):
    admin = create_user(db_session, "rag-api-admin@test.local", UserRole.ADMIN)
    monkeypatch.setattr(ai_client, "embed_texts", lambda texts, task: [[1.0, 0.0] for _ in texts])

    response = client.post(
        "/api/v1/ai-assistant/knowledge-sources",
        headers=headers_for(admin),
        json=source_payload(),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["source_key"] == "approved-workflow-guide-v1"
    assert data["chunk_count"] >= 1
    assert "content" not in data
    assert "embedding" not in data

    listed = client.get(
        "/api/v1/ai-assistant/knowledge-sources", headers=headers_for(admin)
    )
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    deactivated = client.delete(
        "/api/v1/ai-assistant/knowledge-sources/approved-workflow-guide-v1",
        headers=headers_for(admin),
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False


def test_non_admin_cannot_ingest_or_list_shared_knowledge_sources(client, db_session, monkeypatch):
    patient = create_user(db_session, "rag-api-patient@test.local", UserRole.PATIENT)
    monkeypatch.setattr(
        ai_client,
        "embed_texts",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not embed")),
    )
    headers = headers_for(patient)

    response = client.post(
        "/api/v1/ai-assistant/knowledge-sources",
        headers=headers,
        json=source_payload(),
    )
    assert response.status_code == 403
    assert client.get("/api/v1/ai-assistant/knowledge-sources", headers=headers).status_code == 403
    assert client.delete(
        "/api/v1/ai-assistant/knowledge-sources/approved-workflow-guide-v1",
        headers=headers,
    ).status_code == 403


def test_unauthenticated_users_cannot_manage_knowledge_sources(client):
    assert client.get("/api/v1/ai-assistant/knowledge-sources").status_code == 401
    assert client.post(
        "/api/v1/ai-assistant/knowledge-sources", json=source_payload()
    ).status_code == 401


def test_invalid_source_and_chat_requests_are_rejected(client, db_session, monkeypatch):
    admin = create_user(db_session, "rag-invalid-admin@test.local", UserRole.ADMIN)
    patient = create_user(db_session, "rag-invalid-patient@test.local", UserRole.PATIENT)
    monkeypatch.setattr(
        ai_client,
        "embed_texts",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("invalid source must not embed")),
    )
    invalid_source = source_payload()
    invalid_source["attests_no_patient_data"] = False

    source_response = client.post(
        "/api/v1/ai-assistant/knowledge-sources",
        headers=headers_for(admin),
        json=invalid_source,
    )
    assert source_response.status_code == 422

    blank_message = client.post(
        "/api/v1/ai-assistant/chat",
        headers=headers_for(patient),
        json={"message": "   "},
    )
    invalid_conversation_id = client.post(
        "/api/v1/ai-assistant/chat",
        headers=headers_for(patient),
        json={"message": "Hello", "conversation_id": 0},
    )
    assert blank_message.status_code == 422
    assert invalid_conversation_id.status_code == 422


def test_chat_round_trip_filters_by_role_and_returns_citation(
    client, db_session, monkeypatch
):
    admin = create_user(db_session, "rag-e2e-admin@test.local", UserRole.ADMIN)
    patient = create_user(db_session, "rag-e2e-patient@test.local", UserRole.PATIENT)
    payload = source_payload()
    payload["allowed_roles"] = ["PATIENT"]

    monkeypatch.setattr(
        ai_client, "embed_texts", lambda texts, task: [[1.0, 0.0] for _ in texts]
    )
    generation_calls = []

    def fake_generation(*, system_prompt, user_prompt, response_mime_type):
        generation_calls.append((system_prompt, user_prompt))
        return "The reviewed guide supports this workflow [S1]."

    monkeypatch.setattr(ai_client, "generate_grounded_completion", fake_generation)

    ingested = client.post(
        "/api/v1/ai-assistant/knowledge-sources",
        headers=headers_for(admin),
        json=payload,
    )
    assert ingested.status_code == 201

    response = client.post(
        "/api/v1/ai-assistant/chat",
        headers=headers_for(patient),
        json={"message": "Explain the approved workflow guide."},
    )
    assert response.status_code == 200
    assert "[S1]" in response.json()["assistant_response"]
    assert "https://example.test/workflow-guide" in response.json()["assistant_response"]
    assert len(generation_calls) == 1


def test_role_disallowed_source_does_not_reach_chat_generation(
    client, db_session, monkeypatch
):
    admin = create_user(db_session, "rag-role-admin@test.local", UserRole.ADMIN)
    patient = create_user(db_session, "rag-role-patient@test.local", UserRole.PATIENT)
    payload = source_payload()
    payload["allowed_roles"] = ["LAB_TECHNICIAN"]

    embedding_calls = []
    monkeypatch.setattr(
        ai_client,
        "embed_texts",
        lambda texts, task: embedding_calls.append(task) or [[1.0, 0.0] for _ in texts],
    )
    monkeypatch.setattr(
        ai_client,
        "generate_grounded_completion",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("must abstain")),
    )

    ingested = client.post(
        "/api/v1/ai-assistant/knowledge-sources",
        headers=headers_for(admin),
        json=payload,
    )
    assert ingested.status_code == 201
    embedding_calls.clear()

    response = client.post(
        "/api/v1/ai-assistant/chat",
        headers=headers_for(patient),
        json={"message": "Explain the approved workflow guide."},
    )
    assert response.status_code == 200
    assert "does not answer" in response.json()["assistant_response"]
    assert embedding_calls == []
