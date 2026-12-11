from fastapi import FastAPI

app = FastAPI(
    title="Knowledge & Research Platform — development environment",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@app.get("/api/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}
