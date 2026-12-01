"""Dedicated API routes for Pharmacy Dashboard AI & RAG Assistant."""
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies.auth import get_current_pharmacy_staff_user
from app.models.user import User
from app.schemas.ai_assistant import AIConversationRead, AIConversationSummary
from app.schemas.pharmacy_ai import (
    PharmacyAIChatRequest,
    PharmacyAIChatResponse,
    PharmacyAIContextSummary,
)
from app.services.pharmacy_ai_assistant_service import pharmacy_ai_assistant_service

router = APIRouter(prefix="/pharmacy/ai", tags=["Pharmacy AI & RAG Assistant"])


@router.get(
    "/context-summary",
    response_model=PharmacyAIContextSummary,
    summary="Get authorized pharmacy AI context, inventory, & RAG availability summary",
)
def get_pharmacy_ai_context_summary(
    current_user: User = Depends(get_current_pharmacy_staff_user),
    db: Session = Depends(get_db),
) -> PharmacyAIContextSummary:
    return pharmacy_ai_assistant_service.get_context_summary(db=db, user=current_user)


@router.post(
    "/chat",
    response_model=PharmacyAIChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Chat with the Pharmacy AI & RAG Assistant",
)
def chat_with_pharmacy_assistant(
    request: PharmacyAIChatRequest,
    current_user: User = Depends(get_current_pharmacy_staff_user),
    db: Session = Depends(get_db),
) -> PharmacyAIChatResponse:
    return pharmacy_ai_assistant_service.send_chat_message(
        db=db,
        user=current_user,
        request=request,
    )


@router.get(
    "/conversations",
    response_model=List[AIConversationSummary],
    summary="List Pharmacy AI conversation threads",
)
def list_pharmacy_conversations(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_pharmacy_staff_user),
    db: Session = Depends(get_db),
) -> List[AIConversationSummary]:
    return pharmacy_ai_assistant_service.list_conversations(
        db=db,
        user=current_user,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=AIConversationRead,
    summary="Get Pharmacy AI conversation thread history",
)
def get_pharmacy_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_pharmacy_staff_user),
    db: Session = Depends(get_db),
) -> AIConversationRead:
    return pharmacy_ai_assistant_service.get_conversation(
        db=db,
        user=current_user,
        conversation_id=conversation_id,
    )


@router.delete(
    "/conversations/{conversation_id}",
    response_model=Dict[str, Any],
    summary="Delete a Pharmacy AI conversation thread",
)
def delete_pharmacy_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_pharmacy_staff_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    pharmacy_ai_assistant_service.delete_conversation(
        db=db,
        user=current_user,
        conversation_id=conversation_id,
    )
    return {
        "status": "success",
        "message": f"Pharmacy conversation {conversation_id} deleted successfully.",
        "id": conversation_id,
    }
