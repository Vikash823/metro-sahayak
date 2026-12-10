
import os

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.integrations.ondc_db import get_connection


# =========================================
# CLOUD SECURITY CONFIGURATION
# =========================================

if os.getenv(
    "ONDC_LOCAL_AUTH_TEST", "false"
).strip().lower() != "false":

    raise RuntimeError(
        "Local authentication testing is not allowed "
        "on the public cloud server"
    )


from app.integrations.ondc_callbacks import (
    receive_callback
)

from app.integrations.ondc_sandbox_callbacks import (
    router as sandbox_router,
    sandbox_enabled
)


# =========================================
# INITIALIZE CLOUD SERVER
# =========================================

app = FastAPI(
    title="Metro Sahayak - ONDC Sandbox",
    version="2.1.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)


# =========================================
# APPLICATION HEALTH CHECK
# =========================================

@app.get("/")
def health_check():

    return {
        "service": "Metro Sahayak",
        "domain": "ONDC:TRV11",
        "version": "2.1.0",
        "environment": "sandbox",
        "database": "PostgreSQL",
        "authentication": "required",
        "callbacks": "enabled",
        "sandbox_callbacks": sandbox_enabled(),
        "local_auth_test": False,
        "status": "running"
    }


# =========================================
# DATABASE HEALTH CHECK
# =========================================

@app.get("/health/db")
def database_health():

    try:

        with get_connection() as conn:

            with conn.cursor() as cursor:

                cursor.execute("SELECT 1 AS result")

                result = cursor.fetchone()

                if result["result"] != 1:

                    raise RuntimeError(
                        "Database check failed"
                    )

        return {
            "service": "Metro Sahayak",
            "database": "PostgreSQL",
            "connection": "successful",
            "status": "healthy"
        }

    except Exception as error:

        print(
            "[DATABASE ERROR]",
            type(error).__name__
        )

        return JSONResponse(
            status_code=503,
            content={
                "database": "PostgreSQL",
                "connection": "failed",
                "status": "unhealthy"
            }
        )


# =========================================
# ISOLATED SANDBOX CALLBACK ROUTES
# =========================================

app.include_router(sandbox_router)


# =========================================
# AUTHENTICATED ONDC CALLBACK ROUTES
# =========================================

app.add_api_route(
    "/{action}",
    receive_callback,
    methods=["POST"]
)
