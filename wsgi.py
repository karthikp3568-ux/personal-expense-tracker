"""WSGI entry point for Vercel zero-config Flask deployment."""

from app import create_app

app = create_app()
