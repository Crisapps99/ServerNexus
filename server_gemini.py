from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from classify_action_router import router as classify_router

app = FastAPI(title="Nexus Gemini Classify API - Groq only")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(classify_router)

@app.get("/health")
def health():
    return {"status": "ok", "mode": "groq_only", "llama": False}
