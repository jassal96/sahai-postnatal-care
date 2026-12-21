from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager

from app.config import get_settings
from app.routes import auth, chat, dashboard, encounters, escalation, nfc, system, vitals, voice
from app.seed import bootstrap

@asynccontextmanager
async def lifespan(app):
    bootstrap()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="SahAI API",
    description=(
        "Voice-first postnatal danger-sign triage assistant. "
        "Clinical decision-support and escalation — not an autonomous diagnostic system. "
        "Local XGBoost classifies risk. Gemini Flash is used only for guideline-grounded conversation "
        "within a ₹1,500 monthly budget."
    ),
    version="1.0.0",
)

@app.exception_handler(RequestValidationError)
async def handle_invalid_request(request: Request, exc: RequestValidationError):
    if request.url.path == "/api/auth/login":
        return JSONResponse(status_code=422, content={"detail": "Invalid sign-in fields"})
    return await request_validation_exception_handler(request, exc)


@app.middleware("http")
async def private_responses(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(auth.router)
app.include_router(nfc.router)
app.include_router(encounters.router)
app.include_router(vitals.router)
app.include_router(voice.router)
app.include_router(chat.router)
app.include_router(escalation.router)
app.include_router(dashboard.router)
app.include_router(system.router)


@app.get("/")
def root():
    settings = get_settings()
    return {
        "name": "SahAI",
        "promise": "A voice-first, explainable, guideline-grounded second-opinion and escalation layer for frontline postnatal care.",
        "not": "A doctor replacement or autonomous diagnostic system.",
        "remote_operations_mode": settings.remote_operations_mode,
        "docs": "/docs",
    }
