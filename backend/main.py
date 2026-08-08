import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

from rag_engine import init_rag_pipeline
from ai_engine import run_ai_agent_stream

load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

app = FastAPI(title="AI Assistant Workshop Server")

# Cấu hình CORS để Widget nhúng được từ mọi Domain
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Tính toán đường dẫn tuyệt đối an toàn đến thư mục embed-widget và frontend
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EMBED_WIDGET_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "embed-widget"))
FRONTEND_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "frontend"))

# Phục vụ file tĩnh cho Embed Widget & Frontend
if os.path.exists(EMBED_WIDGET_DIR):
    app.mount("/embed-widget", StaticFiles(directory=EMBED_WIDGET_DIR), name="embed-widget")

if os.path.exists(FRONTEND_DIR):
    app.mount("/frontend", StaticFiles(directory=FRONTEND_DIR), name="frontend")

class ChatRequest(BaseModel):
    message: str
    page_context: dict = {}

@app.on_event("startup")
def startup_event():
    # Thử khởi tạo RAG DB khi chạy server
    try:
        init_rag_pipeline()
    except Exception as e:
        print(f"⚠️ Khởi tạo RAG thất bại: {e}")

@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest):
    if not OPENAI_API_KEY or OPENAI_API_KEY == "sk-proj-your-actual-api-key-here":
        raise HTTPException(
            status_code=500, 
            detail="Chưa cấu hình OPENAI_API_KEY hợp lệ trong file backend/.env. Vui lòng nhập API Key thực tế của bạn."
        )
    
    return StreamingResponse(
        run_ai_agent_stream(req.message, req.page_context, OPENAI_API_KEY),
        media_type="text/event-stream"
    )

@app.get("/")
def read_root():
    return {"status": "AI Assistant Server Ready!"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
