"""
Vercel Python serverless entrypoint.

Vercel auto-detects an ASGI `app` object exported from a file under /api
and serves it as a serverless function. This just re-exports the existing
FastAPI app from src/main.py so the Railway Dockerfile path keeps working
unchanged alongside this one.
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.main import app  # noqa: E402
