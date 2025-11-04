from __future__ import annotations

import io
import uuid
from typing import Any

import pytest
from httpx import AsyncClient


# ============================================================================
# Helper Functions
# ============================================================================


def generate_unique_username(prefix: str) -> str:
    """Generate a unique username with a random suffix."""
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


async def register_user(
    client: AsyncClient,
    login: str,
    password: str,
    email: str | None = None,
) -> str:
    """Register a new user and return their ID."""
    payload: dict[str, Any] = {
        "login": login,
        "password": password,
        "repeat_password": password,
    }
    if email:
        payload["email"] = email

    response = await client.post("/auth", json=payload)
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def login_user(client: AsyncClient, login: str, password: str) -> str:
    """Login a user and return their access token."""
    response = await client.post(
        "/login",
        json={"login": login, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def create_auth_header(token: str) -> dict[str, str]:
    """Create authorization header with bearer token."""
    return {"Authorization": f"Bearer {token}"}


# ============================================================================
# Tests
# ============================================================================


@pytest.mark.asyncio
async def test_documents_end_to_end(client: AsyncClient):
    """
    End-to-end test for document management functionality.

    Tests the complete workflow including:
    - User registration and authentication
    - Project creation
    - Document upload (single and multiple)
    - Document download
    - Document rename
    - Document content update
    - Permission checks (owner, participant, outsider)
    - Document deletion
    - Error handling for non-existent resources
    """
    # ========================================================================
    # Arrange: Create test users
    # ========================================================================
    PASSWORD = "Secret123!"

    owner_username = generate_unique_username("owner")
    participant_username = generate_unique_username("participant")
    outsider_username = generate_unique_username("outsider")

    await register_user(client, owner_username, PASSWORD, f"{owner_username}@ex.com")
    await register_user(client, participant_username, PASSWORD, f"{participant_username}@ex.com")
    await register_user(client, outsider_username, PASSWORD, f"{outsider_username}@ex.com")

    owner_token = await login_user(client, owner_username, PASSWORD)
    participant_token = await login_user(client, participant_username, PASSWORD)
    outsider_token = await login_user(client, outsider_username, PASSWORD)

    # ========================================================================
    # Act & Assert: Owner creates project
    # ========================================================================
    response = await client.post(
        "/projects",
        headers=create_auth_header(owner_token),
        json={"name": "DocsFlow", "description": "Demo"},
    )
    assert response.status_code == 201, response.text
    project_id = response.json()["id"]

    # ========================================================================
    # Verify empty document list initially
    # ========================================================================
    response = await client.get(
        f"/project/{project_id}/documents",
        headers=create_auth_header(owner_token),
    )
    assert response.status_code == 200
    assert response.json()["items"] == []

    # ========================================================================
    # Upload single document
    # ========================================================================
    original_content = b"hola mundo 1\n"
    response = await client.post(
        f"/project/{project_id}/documents",
        headers=create_auth_header(owner_token),
        files=[("files", ("hello.txt", io.BytesIO(original_content), "text/plain"))],
    )
    assert response.status_code == 201, response.text
    items = response.json()["items"]
    assert len(items) == 1
    document_id = items[0]["id"]

    # ========================================================================
    # Download and verify document content
    # ========================================================================
    response = await client.get(
        f"/document/{document_id}",
        headers=create_auth_header(owner_token),
    )
    assert response.status_code == 200
    assert response.content == original_content
    content_disposition = response.headers.get("content-disposition", "")
    assert "hello.txt" in content_disposition

    # ========================================================================
    # Rename document (filename only)
    # ========================================================================
    new_filename = "renombrado.txt"
    response = await client.put(
        f"/document/{document_id}",
        headers=create_auth_header(owner_token),
        files=[("filename", (None, new_filename))],
    )
    assert response.status_code == 200, response.text
    assert response.json()["filename"] == new_filename

    # Verify content unchanged after rename
    response = await client.get(
        f"/document/{document_id}",
        headers=create_auth_header(owner_token),
    )
    assert response.status_code == 200
    assert response.content == original_content
    assert new_filename in response.headers.get("content-disposition", "")

    # ========================================================================
    # Update document content
    # ========================================================================
    updated_content = b"contenido actualizado\n"
    response = await client.put(
        f"/document/{document_id}",
        headers=create_auth_header(owner_token),
        files=[("file", (new_filename, io.BytesIO(updated_content), "text/plain"))],
    )
    assert response.status_code == 200

    # Verify updated content
    response = await client.get(
        f"/document/{document_id}",
        headers=create_auth_header(owner_token),
    )
    assert response.status_code == 200
    assert response.content == updated_content

    # ========================================================================
    # Upload multiple documents in a single request
    # ========================================================================
    second_content = b"segundo\n"
    third_content = b"tercero\n"
    response = await client.post(
        f"/project/{project_id}/documents",
        headers=create_auth_header(owner_token),
        files=[
            ("files", ("second.txt", io.BytesIO(second_content), "text/plain")),
            ("files", ("third.txt", io.BytesIO(third_content), "text/plain")),
        ],
    )
    assert response.status_code == 201
    items = response.json()["items"]
    assert len(items) == 2
    second_document_id = items[0]["id"]
    third_document_id = items[1]["id"]

    # ========================================================================
    # Verify participant cannot access without invitation
    # ========================================================================
    response = await client.get(
        f"/project/{project_id}/documents",
        headers=create_auth_header(participant_token),
    )
    assert response.status_code in (403, 404)

    # ========================================================================
    # Owner invites participant to project
    # ========================================================================
    response = await client.post(
        f"/project/{project_id}/invite?user={participant_username}",
        headers=create_auth_header(owner_token),
    )
    assert response.status_code == 200, response.text

    # ========================================================================
    # Verify participant can now list documents
    # ========================================================================
    response = await client.get(
        f"/project/{project_id}/documents",
        headers=create_auth_header(participant_token),
    )
    assert response.status_code == 200, response.text
    assert len(response.json()["items"]) == 3

    # ========================================================================
    # Verify participant can download but not delete
    # ========================================================================
    response = await client.get(
        f"/document/{second_document_id}",
        headers=create_auth_header(participant_token),
    )
    assert response.status_code == 200
    assert response.content == second_content

    response = await client.delete(
        f"/document/{second_document_id}",
        headers=create_auth_header(participant_token),
    )
    assert response.status_code == 403

    # ========================================================================
    # Owner deletes documents
    # ========================================================================
    response = await client.delete(
        f"/document/{second_document_id}",
        headers=create_auth_header(owner_token),
    )
    assert response.status_code == 204

    response = await client.delete(
        f"/document/{third_document_id}",
        headers=create_auth_header(owner_token),
    )
    assert response.status_code == 204

    # Verify deleted documents cannot be accessed
    response = await client.get(
        f"/document/{second_document_id}",
        headers=create_auth_header(owner_token),
    )
    assert response.status_code in (404, 403)

    response = await client.get(
        f"/document/{third_document_id}",
        headers=create_auth_header(owner_token),
    )
    assert response.status_code in (404, 403)

    # ========================================================================
    # Verify outsider cannot access project or documents
    # ========================================================================
    response = await client.get(
        f"/project/{project_id}/documents",
        headers=create_auth_header(outsider_token),
    )
    assert response.status_code in (403, 404)

    response = await client.get(
        f"/document/{document_id}",
        headers=create_auth_header(outsider_token),
    )
    assert response.status_code in (403, 404)

    # ========================================================================
    # Verify error handling for non-existent project
    # ========================================================================
    fake_project_id = "00000000-0000-0000-0000-000000000000"
    response = await client.post(
        f"/project/{fake_project_id}/documents",
        headers=create_auth_header(owner_token),
        files=[("files", ("ghost.txt", io.BytesIO(b"x"), "text/plain"))],
    )
    assert response.status_code in (403, 404)
