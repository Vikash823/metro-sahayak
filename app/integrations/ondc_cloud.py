from fastapi import FastAPI

app = FastAPI(
    title="Metro Sahayak - ONDC Sandbox",
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)


@app.get("/")
def health_check():

    return {
        "service": "Metro Sahayak",
        "domain": "ONDC:TRV11",
        "version": "2.1.0",
        "environment": "sandbox",
        "status": "running"
    }