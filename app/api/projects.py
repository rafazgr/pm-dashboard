from __future__ import annotations

from typing import List, Literal
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.base import get_async_session
from app.db import crud
from app.schemas.project import ProjectCreate, ProjectUpdate, ProjectOut

router = APIRouter(prefix="", tags=["projects"])

# Helpers

def _to_project_out(project, role: Literal['owner', 'participant']) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        owner_id=project.owner_id,
        name=project.name,
        description=project.description,
        created_at=project.created_at,
        role=role,
        documents=[],
    )

# Endpoints 

@router.post("/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    session: AsyncSession = Depends(get_async_session),
    current_user = Depends(get_current_user),
):
    proj = await crud.create_project(session, owner_id=current_user.id, name=payload.name, description=payload.description)
    return _to_project_out(proj, role="owner")

@router.get("/projects", response_model=List[ProjectOut])
async def list_projects(
    session: AsyncSession = Depends(get_async_session),
    current_user = Depends(get_current_user),
):
    rows = await crud.list_projects_for_user(session, user_id=current_user.id)
    validated_role: Literal['owner', 'participant']
    return [_to_project_out(proj, 'owner' if role == 'owner' else 'participant') for (proj, role) in rows]

@router.get("/project/{project_id}/info", response_model=ProjectOut)
async def get_project_info(
    project_id: str,
    session: AsyncSession = Depends(get_async_session),
    current_user = Depends(get_current_user),
):
    proj, role = await crud.get_project_accessible(session, project_id=project_id, user_id=current_user.id)
    if not proj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found or no access")
    validated_role: Literal['owner', 'participant'] = 'owner' if role == 'owner' else 'participant'
    return _to_project_out(proj, validated_role)

@router.put("/project/{project_id}/info", response_model=ProjectOut)
async def update_project_info(
    project_id: str,
    payload: ProjectUpdate,
    session: AsyncSession = Depends(get_async_session),
    current_user = Depends(get_current_user),
):
    updated = await crud.update_project_if_member(
        session, project_id=project_id, user_id=current_user.id, name=payload.name, description=payload.description
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No permission to update")
    role = await crud.get_membership_role(session, project_id=project_id, user_id=current_user.id) or "participant"
    validated_role: Literal['owner', 'participant'] = 'owner' if role == 'owner' else 'participant'
    return _to_project_out(updated, validated_role)

@router.delete("/project/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: str,
    session: AsyncSession = Depends(get_async_session),
    current_user = Depends(get_current_user),
):
    ok = await crud.delete_project_if_owner(session, project_id=project_id, user_id=current_user.id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only owner can delete project")
    return None

@router.post("/project/{project_id}/invite")
async def invite_user(
    project_id: str,
    user: str = Query(..., description="login del usuario a invitar"),
    session: AsyncSession = Depends(get_async_session),
    current_user = Depends(get_current_user),
):
    ok = await crud.invite_participant_by_login(session, project_id=project_id, requester_id=current_user.id, target_login=user)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invite failed (not owner or user not found)")
    return {"status": "ok"}
