from __future__ import annotations

import uuid
from typing import Any

import pytest
from httpx import AsyncClient


# ============================================================================
# Helper Functions
# ============================================================================

def generate_unique_identifier(prefix: str) -> str:
    """Generate a unique identifier with the given prefix.
    
    Args:
        prefix: The prefix for the identifier.
        
    Returns:
        A string combining the prefix and a random 8-character hex string.
    """
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


async def register_user(
    client: AsyncClient,
    login: str,
    password: str,
    email: str | None = None,
) -> dict[str, Any]:
    """Register a new user via the /auth endpoint.
    
    Args:
        client: The HTTP client to use.
        login: The user's login name.
        password: The user's password.
        email: Optional email address.
        
    Returns:
        The JSON response from the registration endpoint.
        
    Raises:
        AssertionError: If registration fails.
    """
    payload = {
        "login": login,
        "password": password,
        "repeat_password": password,
    }
    if email:
        payload["email"] = email
        
    response = await client.post("/auth", json=payload)
    assert response.status_code == 201, f"Registration failed: {response.text}"
    return response.json()


async def login_user(client: AsyncClient, login: str, password: str) -> str:
    """Authenticate a user and retrieve their access token.
    
    Args:
        client: The HTTP client to use.
        login: The user's login name.
        password: The user's password.
        
    Returns:
        The access token string.
        
    Raises:
        AssertionError: If login fails.
    """
    response = await client.post("/login", json={"login": login, "password": password})
    assert response.status_code == 200, f"Login failed: {response.text}"
    return response.json()["access_token"]


def create_auth_header(token: str) -> dict[str, str]:
    """Create an authorization header with the given token.
    
    Args:
        token: The bearer token.
        
    Returns:
        A dictionary with the Authorization header.
    """
    return {"Authorization": f"Bearer {token}"}


# ============================================================================
# Test Cases
# ============================================================================

@pytest.mark.asyncio
async def test_project_lifecycle_with_owner_and_participant(client: AsyncClient):
    """Test complete project lifecycle: creation, invitation, access, and deletion.
    
    Verifies:
    - Owner can create projects
    - Owner can see their projects
    - Participants don't see projects until invited
    - Owner can invite participants
    - Participants can read and update project info
    - Participants cannot delete projects
    - Owner can delete projects
    - Deleted projects are inaccessible to all users
    """
    # Arrange: Create two users with unique identifiers
    owner_login = generate_unique_identifier("owner")
    participant_login = generate_unique_identifier("participant")
    password = "Secret123!"

    await register_user(client, owner_login, password, f"{owner_login}@example.com")
    await register_user(
        client, participant_login, password, f"{participant_login}@example.com"
    )

    owner_token = await login_user(client, owner_login, password)
    participant_token = await login_user(client, participant_login, password)

    # Act & Assert: Owner creates a project
    response = await client.post(
        "/projects",
        headers=create_auth_header(owner_token),
        json={"name": "PM MVP", "description": "Proyecto inicial"},
    )
    assert response.status_code == 201, f"Project creation failed: {response.text}"
    
    project_data = response.json()
    project_id = project_data["id"]
    assert project_data["role"] == "owner", "Creator should have owner role"
    assert project_data["name"] == "PM MVP", "Project name should match"

    # Assert: Owner sees project in their list
    response = await client.get("/projects", headers=create_auth_header(owner_token))
    assert response.status_code == 200
    owner_projects = response.json()
    assert any(
        p["id"] == project_id and p["role"] == "owner" for p in owner_projects
    ), "Owner should see their project with owner role"

    # Assert: Participant doesn't see project yet
    response = await client.get(
        "/projects", headers=create_auth_header(participant_token)
    )
    assert response.status_code == 200
    participant_projects = response.json()
    assert all(
        p["id"] != project_id for p in participant_projects
    ), "Participant should not see project before invitation"

    # Act: Owner invites participant
    response = await client.post(
        f"/project/{project_id}/invite?user={participant_login}",
        headers=create_auth_header(owner_token),
    )
    assert response.status_code == 200, f"Invitation failed: {response.text}"
    assert (
        response.json().get("status") == "ok"
    ), "Invitation should return success status"

    # Assert: Participant now sees project with participant role
    response = await client.get(
        "/projects", headers=create_auth_header(participant_token)
    )
    assert response.status_code == 200
    participant_projects = response.json()
    assert any(
        p["id"] == project_id and p["role"] == "participant"
        for p in participant_projects
    ), "Participant should see project with participant role after invitation"

    # Assert: Participant can read project info
    response = await client.get(
        f"/project/{project_id}/info",
        headers=create_auth_header(participant_token),
    )
    assert response.status_code == 200
    assert (
        response.json()["role"] == "participant"
    ), "Participant role should be confirmed in project info"

    # Act & Assert: Participant can update project
    response = await client.put(
        f"/project/{project_id}/info",
        headers=create_auth_header(participant_token),
        json={"description": "Actualizada por participant"},
    )
    assert response.status_code == 200, f"Participant update failed: {response.text}"
    assert (
        response.json()["description"] == "Actualizada por participant"
    ), "Description should be updated"

    # Assert: Participant cannot delete project
    response = await client.delete(
        f"/project/{project_id}", headers=create_auth_header(participant_token)
    )
    assert (
        response.status_code == 403
    ), "Participant should not be able to delete project"

    # Act: Owner deletes project
    response = await client.delete(
        f"/project/{project_id}", headers=create_auth_header(owner_token)
    )
    assert response.status_code == 204, "Owner should be able to delete project"

    # Assert: Project is inaccessible after deletion
    response = await client.get(
        f"/project/{project_id}/info", headers=create_auth_header(owner_token)
    )
    assert response.status_code in (
        403,
        404,
    ), "Deleted project should not be accessible to owner"

    response = await client.get(
        f"/project/{project_id}/info",
        headers=create_auth_header(participant_token),
    )
    assert response.status_code in (
        403,
        404,
    ), "Deleted project should not be accessible to participant"


@pytest.mark.asyncio
async def test_non_member_cannot_access_project(client: AsyncClient):
    """Test that users who are not project members cannot access the project.
    
    Verifies:
    - Owner can create a project
    - Non-invited users cannot access project information
    - Project cleanup works correctly
    """
    # Arrange: Create owner and project
    owner_login = generate_unique_identifier("owner")
    password = "Secret123!"
    
    await register_user(client, owner_login, password)
    owner_token = await login_user(client, owner_login, password)

    response = await client.post(
        "/projects",
        headers=create_auth_header(owner_token),
        json={"name": "Solo del owner", "description": None},
    )
    assert response.status_code == 201, "Project creation should succeed"
    project_id = response.json()["id"]

    # Arrange: Create outsider user (not invited to project)
    outsider_login = generate_unique_identifier("outsider")
    await register_user(client, outsider_login, password)
    outsider_token = await login_user(client, outsider_login, password)

    # Assert: Outsider cannot access project
    response = await client.get(
        f"/project/{project_id}/info",
        headers=create_auth_header(outsider_token),
    )
    assert response.status_code in (
        403,
        404,
    ), "Non-member should not be able to access project"

    # Cleanup: Owner deletes project
    response = await client.delete(
        f"/project/{project_id}", headers=create_auth_header(owner_token)
    )
    assert response.status_code == 204, "Project deletion should succeed"
