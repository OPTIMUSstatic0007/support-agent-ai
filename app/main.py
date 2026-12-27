"""
FastAPI application entry point for Support Agent AI.

Provides the ``app`` instance used by Uvicorn and the test suite.
Once the backend-foundation branch is merged, this module will be
replaced by the full implementation (lifespan, middleware, exception
handlers, config-driven settings, etc.).
"""

from fastapi import FastAPI

app = FastAPI(
    title="Support Agent AI",
    version="0.1.0",
)


@app.get("/health", tags=["Health"])
async def health_check() -> dict:
    """Basic health check endpoint."""
    return {
        "status": "healthy",
        "application": "Support Agent AI",
        "version": "0.1.0",
    }
