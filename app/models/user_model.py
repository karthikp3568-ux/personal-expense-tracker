"""Parameterized SQL data-access functions for the users table."""

from app.db import execute, execute_rowcount, fetch_one


def create_user(first_name, last_name, email, username, password_hash):
    """Insert a new user record and return the newly created user ID."""
    query = """
        INSERT INTO users (first_name, last_name, email, username, password_hash)
        VALUES (%s, %s, %s, %s, %s)
    """
    return execute(
        query, (first_name, last_name, email.lower(), username, password_hash)
    )


def get_user_by_id(user_id):
    """Fetch public user profile fields by primary key (excludes password hash)."""
    query = """
        SELECT id, first_name, last_name, email, username, created_at
        FROM users
        WHERE id = %s
    """
    return fetch_one(query, (user_id,))


def get_user_with_password_by_id(user_id):
    """Fetch a user including password hash for password verification."""
    query = """
        SELECT id, first_name, last_name, email, username, password_hash, created_at
        FROM users
        WHERE id = %s
    """
    return fetch_one(query, (user_id,))


def get_user_by_email(email):
    """Fetch a user record by email address (case-insensitive)."""
    query = """
        SELECT id, first_name, last_name, email, username, password_hash, created_at
        FROM users
        WHERE LOWER(email) = LOWER(%s)
    """
    return fetch_one(query, (email,))


def get_user_by_username(username):
    """Fetch a user record by username (case-insensitive)."""
    query = """
        SELECT id, first_name, last_name, email, username, password_hash, created_at
        FROM users
        WHERE LOWER(username) = LOWER(%s)
    """
    return fetch_one(query, (username,))


def get_user_by_identifier(identifier):
    """Fetch a user by either email address or username."""
    query = """
        SELECT id, first_name, last_name, email, username, password_hash, created_at
        FROM users
        WHERE LOWER(email) = LOWER(%s) OR LOWER(username) = LOWER(%s)
    """
    return fetch_one(query, (identifier, identifier))


def update_password_hash(user_id, new_password_hash):
    """Update a user's stored password hash."""
    query = """
        UPDATE users
        SET password_hash = %s
        WHERE id = %s
    """
    return execute_rowcount(query, (new_password_hash, user_id))
