"""FastAPI エントリポイント"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routers import planning, interview, generation

app = FastAPI(title="InterviewAI", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(planning.router, prefix="/api/planning", tags=["planning"])
app.include_router(interview.router, prefix="/api/interview", tags=["interview"])
app.include_router(generation.router, prefix="/api/generation", tags=["generation"])


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/sessions")
async def list_all_sessions():
    from backend.services.interview_manager import list_sessions
    return {"sessions": list_sessions()}
