from __future__ import annotations

from typing import Optional, Sequence, Tuple
import uuid
from sqlalchemy import select, update, delete, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User, Project, ProjectMember, Document
from app.core.security import get_password_hash, verify_password
from pathlib import Path

def _safe_name(name: str) -> str:
    return Path(name).name.replace("\\", "_").replace("/", "_")

# User CRUD operations

async def get_user_by_login(session: AsyncSession, login: str) -> User | None:
    res = await session.execute(select(User).where(User.login == login))
    return res.scalars().first()


async def get_user_by_id(session: AsyncSession, user_id: str) -> User | None:
    res = await session.execute(select(User).where(User.id == user_id))
    return res.scalars().first()


async def create_user(session: AsyncSession, *, login: str, password: str, email: str | None = None) -> User:
    user = User(login=login, email=email, password_hash=get_password_hash(password))
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def authenticate_user(session: AsyncSession, *, login: str, password: str) -> User | None:
    user = await get_user_by_login(session, login)
    if not user:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user

# Project CRUD operations

async def create_project(session: AsyncSession, *, owner_id: str, name: str, description: str | None) -> Project:
    project = Project(owner_id=owner_id, name=name, description=description)
    session.add(project)
    await session.flush()
    session.add(ProjectMember(project_id=project.id, user_id=owner_id, role="owner"))
    await session.commit()
    await session.refresh(project)
    return project

async def get_membership_role(session: AsyncSession, *, project_id: str, user_id: str) -> Optional[str]:
    res = await session.execute(
        select(ProjectMember.role).where(
            and_(ProjectMember.project_id == project_id, ProjectMember.user_id == user_id)
        )
    )
    return res.scalar()

async def list_projects_for_user(session: AsyncSession, *, user_id: str) -> Sequence[Tuple[Project, str]]:
    res = await session.execute(
        select(Project, ProjectMember.role)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == user_id)
        .order_by(Project.created_at.desc())
    )
    return [(row[0], row[1]) for row in res.all()]

async def get_project_accessible(session: AsyncSession, *, project_id: str, user_id: str) -> Tuple[Optional[Project], Optional[str]]:
    res = await session.execute(
        select(Project, ProjectMember.role)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(and_(Project.id == project_id, ProjectMember.user_id == user_id))
        .limit(1)
    )
    row = res.first()
    if not row:
        return None, None
    return row[0], row[1]

async def update_project_if_member(session: AsyncSession, *, project_id: str, user_id: str, name: str | None, description: str | None) -> Optional[Project]:
    role = await get_membership_role(session, project_id=project_id, user_id=user_id)
    if role not in {"owner", "participant"}:
        return None
    values = {}
    if name is not None: values["name"] = name
    if description is not None: values["description"] = description
    if not values:
        res = await session.execute(select(Project).where(Project.id == project_id))
        return res.scalars().first()
    await session.execute(update(Project).where(Project.id == project_id).values(**values))
    await session.commit()
    res = await session.execute(select(Project).where(Project.id == project_id))
    return res.scalars().first()

async def delete_project_if_owner(session: AsyncSession, *, project_id: str, user_id: str) -> bool:
    role = await get_membership_role(session, project_id=project_id, user_id=user_id)
    if role != "owner":
        return False
    await session.execute(delete(Project).where(Project.id == project_id))
    await session.commit()
    return True

async def invite_participant_by_login(session: AsyncSession, *, project_id: str, requester_id: str, target_login: str) -> bool:
    role = await get_membership_role(session, project_id=project_id, user_id=requester_id)
    if role != "owner":
        return False
    target = await get_user_by_login(session, target_login)
    if not target:
        return False
    existing = await session.execute(
        select(ProjectMember).where(
            and_(ProjectMember.project_id == project_id, ProjectMember.user_id == target.id)
        )
    )
    if existing.scalars().first():
        return True  # ya estaba
    session.add(ProjectMember(project_id=project_id, user_id=target.id, role="participant"))
    await session.commit()
    return True

# ---------------- Documents ----------------

async def list_documents_for_project_if_member(
    session, *, project_id: str, user_id: str
) -> Sequence[Document]:
    role = await get_membership_role(session, project_id=project_id, user_id=user_id)
    if role not in {"owner", "participant"}:
        return []
    res = await session.execute(
        select(Document).where(Document.project_id == project_id).order_by(Document.filename.asc())
    )
    return list(res.scalars().all())

async def create_document_row(
    session: AsyncSession, *, project_id: str, filename: str, content_type: str | None = None
) -> Document:
    """
    Crea el registro con id propio y storage_path relativo:
      <project_id>/<doc_id>_<filename>
    """
    doc_id = uuid.uuid4()
    safe = _safe_name(filename or "file")
    storage_rel = f"{project_id}/{doc_id}_{safe}"

    doc = Document(
        id=doc_id,
        project_id=project_id,
        filename=safe,
        content_type=content_type,
        storage_path=storage_rel,
    )
    session.add(doc)
    await session.commit()
    await session.refresh(doc)
    return doc

async def get_document_and_role(
    session, *, document_id: str, user_id: str
) -> Tuple[Optional[Document], Optional[str]]:
    res = await session.execute(
        select(Document).where(Document.id == document_id).limit(1)
    )
    doc = res.scalars().first()
    if not doc:
        return None, None
    role = await get_membership_role(session, project_id=doc.project_id, user_id=user_id)
    return doc, role

async def rename_document_if_member(
    session: AsyncSession, *, document_id: str, user_id: str, new_filename: str
) -> Optional[Document]:
    doc, role = await get_document_and_role(session, document_id=document_id, user_id=user_id)
    if not doc or role not in {"owner", "participant"}:
        return None
    safe = _safe_name(new_filename)
    new_storage = f"{doc.project_id}/{doc.id}_{safe}"
    await session.execute(
        update(Document)
        .where(Document.id == document_id)
        .values(filename=safe, storage_path=new_storage)
    )
    await session.commit()
    res = await session.execute(select(Document).where(Document.id == document_id))
    return res.scalars().first()

async def delete_document_if_owner(
    session, *, document_id: str, user_id: str
) -> Optional[Document]:
    doc, role = await get_document_and_role(session, document_id=document_id, user_id=user_id)
    if not doc or role != "owner":
        return None
    await session.execute(delete(Document).where(Document.id == document_id))
    await session.commit()
    return doc

async def update_document_size_checksum(
    session: AsyncSession, *, document_id: str, size_bytes: int | None, checksum: str | None = None
) -> None:
    await session.execute(
        update(Document)
        .where(Document.id == document_id)
        .values(size_bytes=size_bytes, checksum=checksum)
    )
    await session.commit()