"""Dedicated API routes for Laboratory Dashboard AI & RAG Assistant."""
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies.auth import get_current_lab_technician_user
from app.models.user import User
from app.schemas.ai_assistant import AIConversationRead, AIConversationSummary
from app.schemas.lab_ai import LabAIChatRequest, LabAIChatResponse, LabAIContextSummary
from app.services.lab_ai_assistant_service import lab_ai_assistant_service

router = APIRouter(prefix="/lab/ai", tags=["Laboratory AI & RAG Assistant"])


@router.get(
    "/context-summary",
    response_model=LabAIContextSummary,
    summary="Get authorized laboratory AI context & RAG availability summary",
)
def get_lab_ai_context_summary(
    current_user: User = Depends(get_current_lab_technician_user),
    db: Session = Depends(get_db),
) -> LabAIContextSummary:
    """Return authorized assigned-order, catalog, and RAG source counts for Lab Tech."""
    return lab_ai_assistant_service.get_context_summary(db=db, user=current_user)


@router.post(
    "/chat",
    response_model=LabAIChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Chat with the Laboratory AI & RAG Assistant",
)
def chat_with_lab_assistant(
    request: LabAIChatRequest,
    current_user: User = Depends(get_current_lab_technician_user),
    db: Session = Depends(get_db),
) -> LabAIChatResponse:
    """
    Execute a grounded Laboratory AI/RAG turn:
    - Strictly verified LAB_TECHNICIAN access only.
    - Retrieves only LAB_TECHNICIAN-authorized RAG excerpts.
    - Scopes lab orders strictly to current assignments.
    """
    return lab_ai_assistant_service.send_chat_message(
        db=db,
        user=current_user,
        request=request,
    )


@router.get(
    "/conversations",
    response_model=List[AIConversationSummary],
    summary="List Laboratory AI conversation threads",
)
def list_lab_conversations(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_lab_technician_user),
    db: Session = Depends(get_db),
) -> List[AIConversationSummary]:
    return lab_ai_assistant_service.list_conversations(
        db=db,
        user=current_user,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=AIConversationRead,
    summary="Get Laboratory AI conversation thread history",
)
def get_lab_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_lab_technician_user),
    db: Session = Depends(get_db),
) -> AIConversationRead:
    return lab_ai_assistant_service.get_conversation(
        db=db,
        user=current_user,
        conversation_id=conversation_id,
    )


@router.delete(
    "/conversations/{conversation_id}",
    response_model=Dict[str, Any],
    summary="Delete a Laboratory AI conversation thread",
)
def delete_lab_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_lab_technician_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    lab_ai_assistant_service.delete_conversation(
        db=db,
        user=current_user,
        conversation_id=conversation_id,
    )
    return {
        "status": "success",
        "message": f"Laboratory conversation {conversation_id} deleted successfully.",
        "id": conversation_id,
    }
