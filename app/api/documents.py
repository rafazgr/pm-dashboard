from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.db.base import get_async_session
from app.db import crud
from app.schemas.document import DocumentOut, DocumentList

router = APIRouter(tags=["documents"])
settings = get_settings()

def _storage_root() -> Path:
    return Path(settings.file_storage_dir).resolve()

def _project_dir(project_id: str) -> Path:
    return _storage_root() / project_id

def _abs_path_from_storage(storage_path: str) -> Path:
    return (_storage_root() / storage_path).resolve()

def _safe_name(name: str) -> str:
    return Path(name).name.replace("\\", "_").replace("/", "_")

def _doc_path(doc_id: str, project_id: str, filename: str) -> Path:
    return _project_dir(project_id) / f"{doc_id}_{_safe_name(filename)}"


@router.get("/project/{project_id}/documents", response_model=DocumentList)
async def list_documents(
    project_id: str,
    session: AsyncSession = Depends(get_async_session),
    current_user = Depends(get_current_user),
):
    items = await crud.list_documents_for_project_if_member(session, project_id=project_id, user_id=current_user.id)
    if not items:
        role = await crud.get_membership_role(session, project_id=project_id, user_id=current_user.id)
        if role is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found or no access")
    return {"items": [DocumentOut.model_validate(d.__dict__) for d in items]}


@router.post("/project/{project_id}/documents", response_model=DocumentList, status_code=status.HTTP_201_CREATED)
async def upload_documents(
    project_id: str,
    files: List[UploadFile] = File(...),
    session: AsyncSession = Depends(get_async_session),
    current_user = Depends(get_current_user),
):
    role = await crud.get_membership_role(session, project_id=project_id, user_id=current_user.id)
    if role not in {"owner", "participant"}:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found or no access")

    saved_docs: List[DocumentOut] = []

    for f in files:
        doc = await crud.create_document_row(session,
                                             project_id=project_id,
                                             filename=f.filename or "file",
                                             content_type=f.content_type)
        abs_path = _abs_path_from_storage(doc.storage_path)
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        with open(abs_path, "wb") as out:
            while True:
                chunk = await f.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        await f.close()

        try:
            size_bytes = abs_path.stat().st_size
        except FileNotFoundError:
            size_bytes = None
        await crud.update_document_size_checksum(session, document_id=doc.id, size_bytes=size_bytes)

        saved_docs.append(DocumentOut.model_validate(doc.__dict__))

    return {"items": saved_docs}


@router.get("/document/{document_id}")
async def download_document(
    document_id: str,
    session: AsyncSession = Depends(get_async_session),
    current_user = Depends(get_current_user),
):
    doc, role = await crud.get_document_and_role(session, document_id=document_id, user_id=current_user.id)
    if not doc or role not in {"owner", "participant"}:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found or no access")

    path = _abs_path_from_storage(doc.storage_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File missing on disk")

    return FileResponse(path, filename=doc.filename)


@router.put("/document/{document_id}", response_model=DocumentOut)
async def update_document(
    document_id: str,
    filename: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    session: AsyncSession = Depends(get_async_session),
    current_user = Depends(get_current_user),
):
    doc, role = await crud.get_document_and_role(session, document_id=document_id, user_id=current_user.id)
    if not doc or role not in {"owner", "participant"}:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found or no access")

    old_abs = _abs_path_from_storage(doc.storage_path)

    if filename and filename != doc.filename:
        new_doc = await crud.rename_document_if_member(session, document_id=document_id, user_id=current_user.id, new_filename=_safe_name(filename))
        if not new_doc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No permission to rename")
        doc = new_doc  # actualizado
        new_abs = _abs_path_from_storage(doc.storage_path)
        new_abs.parent.mkdir(parents=True, exist_ok=True)
        if old_abs.exists() and old_abs != new_abs:
            try:
                old_abs.rename(new_abs)
            except Exception:
                data = old_abs.read_bytes()
                new_abs.write_bytes(data)
                old_abs.unlink(missing_ok=True)
        old_abs = new_abs

    if file is not None:
        abs_path = _abs_path_from_storage(doc.storage_path)
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        with open(abs_path, "wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        await file.close()
        try:
            size_bytes = abs_path.stat().st_size
        except FileNotFoundError:
            size_bytes = None
        await crud.update_document_size_checksum(session, document_id=doc.id, size_bytes=size_bytes)

    return DocumentOut.model_validate(doc.__dict__)


@router.delete("/document/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: str,
    session: AsyncSession = Depends(get_async_session),
    current_user = Depends(get_current_user),
):
    doc = await crud.delete_document_if_owner(session, document_id=document_id, user_id=current_user.id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only owner can delete document")

    path = _abs_path_from_storage(doc.storage_path)
    try:
        path.unlink(missing_ok=True)
    except Exception:
        pass
    return None
