from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from .routes.rooms import router as rooms_router
from .routes.websocket import router as websocket_router
from .routes.recordings import router as recordings_router
from .routes.llm import router as llm_router




Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Meeting Tracker API",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(rooms_router)
app.include_router(websocket_router)
app.include_router(recordings_router)
app.include_router(llm_router)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
    }