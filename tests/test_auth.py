"""
Authentication API test suite.

This module contains integration tests for user registration and login endpoints.
Tests cover successful flows, validation errors, and authentication failures.
"""

import uuid
from typing import Final

import pytest
from httpx import AsyncClient

# Constants
DEFAULT_PASSWORD: Final[str] = "Secret123!"
VALID_PASSWORD_STRENGTH: Final[str] = "Secret123!"
WEAK_PASSWORD: Final[str] = "123"
INVALID_EMAIL: Final[str] = "not-an-email"


def generate_unique_username(prefix: str = "user") -> str:
    """
    Generate a unique username with a random suffix.
    
    Args:
        prefix: The prefix for the username (default: "user")
        
    Returns:
        A unique username string in the format "{prefix}_{random_hex}"
    """
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def generate_user_email(username: str) -> str:
    """
    Generate a valid email address from a username.
    
    Args:
        username: The username to use in the email
        
    Returns:
        An email address in the format "{username}@example.com"
    """
    return f"{username}@example.com"


@pytest.mark.asyncio
async def test_user_registration_with_valid_data_succeeds(client: AsyncClient) -> None:
    """
    Test that a user can successfully register with valid credentials.
    
    Verifies:
        - Registration returns 201 status code
        - Response contains user login and ID
        - User data is correctly stored
    """
    username = generate_unique_username()
    password = VALID_PASSWORD_STRENGTH
    
    response = await client.post(
        "/auth",
        json={
            "login": username,
            "password": password,
            "repeat_password": password,
            "email": generate_user_email(username),
        },
    )
    
    assert response.status_code == 201, f"Expected 201, got {response.status_code}: {response.text}"
    
    response_data = response.json()
    assert response_data["login"] == username, "Login in response doesn't match"
    assert "id" in response_data, "Response missing user ID"


@pytest.mark.asyncio
async def test_registered_user_can_login_successfully(client: AsyncClient) -> None:
    """
    Test that a registered user can successfully authenticate.
    
    Verifies:
        - User registration succeeds
        - Login returns 200 status code
        - Response contains valid JWT token
        - Token has correct type and expiration
    """
    username = generate_unique_username()
    password = VALID_PASSWORD_STRENGTH
    
    # Register user
    registration_response = await client.post(
        "/auth",
        json={
            "login": username,
            "password": password,
            "repeat_password": password,
            "email": generate_user_email(username),
        },
    )
    assert registration_response.status_code == 201, registration_response.text
    
    # Attempt login
    login_response = await client.post(
        "/login",
        json={
            "login": username,
            "password": password,
        },
    )
    
    assert login_response.status_code == 200, f"Login failed: {login_response.text}"
    
    token_data = login_response.json()
    assert "access_token" in token_data, "Access token missing in response"
    assert token_data["token_type"] == "bearer", "Token type should be 'bearer'"
    assert token_data["expires_in"] > 0, "Token expiration should be positive"


@pytest.mark.asyncio
async def test_registration_with_duplicate_username_fails(client: AsyncClient) -> None:
    """
    Test that registering with an existing username returns an error.
    
    Verifies:
        - First registration succeeds
        - Second registration with same login returns 400
        - Error message indicates duplicate login
    """
    username = generate_unique_username()
    password = VALID_PASSWORD_STRENGTH
    
    # First registration
    first_response = await client.post(
        "/auth",
        json={
            "login": username,
            "password": password,
            "repeat_password": password,
        },
    )
    assert first_response.status_code == 201, first_response.text
    
    # Attempt duplicate registration
    duplicate_response = await client.post(
        "/auth",
        json={
            "login": username,
            "password": password,
            "repeat_password": password,
        },
    )
    
    assert duplicate_response.status_code == 400, "Duplicate registration should return 400"
    error_detail = duplicate_response.json()["detail"]
    assert error_detail == "Login already exists", f"Unexpected error message: {error_detail}"


@pytest.mark.asyncio
async def test_registration_with_mismatched_passwords_fails(client: AsyncClient) -> None:
    """
    Test that registration fails when passwords don't match.
    
    Verifies:
        - Returns 422 validation error
        - Error message mentions password mismatch
    """
    username = generate_unique_username()
    
    response = await client.post(
        "/auth",
        json={
            "login": username,
            "password": "Secret123!",
            "repeat_password": "Different123!",
        },
    )
    
    assert response.status_code == 422, "Should return validation error for password mismatch"
    assert "match" in response.text.lower(), "Error message should mention password mismatch"


@pytest.mark.asyncio
async def test_registration_with_weak_password_fails(client: AsyncClient) -> None:
    """
    Test that registration fails when password is too short.
    
    Verifies:
        - Returns 422 validation error for weak password
    """
    username = generate_unique_username()
    
    response = await client.post(
        "/auth",
        json={
            "login": username,
            "password": WEAK_PASSWORD,
            "repeat_password": WEAK_PASSWORD,
        },
    )
    
    assert response.status_code == 422, "Should return validation error for weak password"


@pytest.mark.asyncio
async def test_registration_with_invalid_email_fails(client: AsyncClient) -> None:
    """
    Test that registration fails when email format is invalid.
    
    Verifies:
        - Returns 422 validation error for invalid email
    """
    username = generate_unique_username()
    password = VALID_PASSWORD_STRENGTH
    
    response = await client.post(
        "/auth",
        json={
            "login": username,
            "password": password,
            "repeat_password": password,
            "email": INVALID_EMAIL,
        },
    )
    
    assert response.status_code == 422, "Should return validation error for invalid email"


@pytest.mark.asyncio
async def test_login_with_incorrect_password_fails(client: AsyncClient) -> None:
    """
    Test that login fails with wrong password for existing user.
    
    Verifies:
        - User registration succeeds
        - Login with wrong password returns 401
        - Error message indicates invalid credentials
    """
    username = generate_unique_username()
    correct_password = VALID_PASSWORD_STRENGTH
    
    # Register user
    registration_response = await client.post(
        "/auth",
        json={
            "login": username,
            "password": correct_password,
            "repeat_password": correct_password,
        },
    )
    assert registration_response.status_code == 201, registration_response.text
    
    # Attempt login with wrong password
    login_response = await client.post(
        "/login",
        json={
            "login": username,
            "password": "WrongPass!",
        },
    )
    
    assert login_response.status_code == 401, "Should return 401 for wrong password"
    assert "Invalid credentials" in login_response.text, "Should indicate invalid credentials"


@pytest.mark.asyncio
async def test_login_with_nonexistent_user_fails(client: AsyncClient) -> None:
    """
    Test that login fails for a user that doesn't exist.
    
    Verifies:
        - Login attempt for non-existent user returns 401
    """
    nonexistent_username = generate_unique_username("nonexistent")
    
    response = await client.post(
        "/login",
        json={
            "login": nonexistent_username,
            "password": "Whatever123!",
        },
    )
    
    assert response.status_code == 401, "Should return 401 for non-existent user"
