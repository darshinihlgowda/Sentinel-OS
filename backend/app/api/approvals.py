"""Admin endpoints for Human-in-the-Loop (HITL) approval workflow."""

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import require_admin
from app.core.approval_manager import admin_decide_approval, get_approval_by_id, list_approvals
from app.database import get_db
from app.models import ApprovalDecisionRequest, ApprovalRequestResponse

router = APIRouter(
    prefix="/api/v1/approvals",
    tags=["Human Approvals"],
    dependencies=[Depends(require_admin)],
)


@router.get("", response_model=list[ApprovalRequestResponse])
def get_approvals(
    status_filter: str | None = Query(default=None, alias="status"),
) -> list[ApprovalRequestResponse]:
    """List HITL approval requests, automatically expiring stale entries."""
    with get_db() as conn:
        return list_approvals(conn, status_filter=status_filter)


@router.get("/{approval_id}", response_model=ApprovalRequestResponse)
def read_approval(approval_id: str) -> ApprovalRequestResponse:
    """Inspect a specific approval request."""
    with get_db() as conn:
        item = get_approval_by_id(conn, approval_id)
        if item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Approval '{approval_id}' not found",
            )
        return item


@router.post("/{approval_id}/approve", response_model=ApprovalRequestResponse)
def approve_request(
    approval_id: str,
    payload: ApprovalDecisionRequest | None = None,
) -> ApprovalRequestResponse:
    """Approve a pending sensitive operation for single-use execution."""
    note = payload.note if payload else ""
    with get_db() as conn:
        updated, err = admin_decide_approval(
            conn, approval_id=approval_id, approve=True, note=note
        )
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=err)
    if err is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=err)
    return updated


@router.post("/{approval_id}/reject", response_model=ApprovalRequestResponse)
def reject_request(
    approval_id: str,
    payload: ApprovalDecisionRequest | None = None,
) -> ApprovalRequestResponse:
    """Reject a pending sensitive operation."""
    note = payload.note if payload else ""
    with get_db() as conn:
        updated, err = admin_decide_approval(
            conn, approval_id=approval_id, approve=False, note=note
        )
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=err)
    if err is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=err)
    return updated
