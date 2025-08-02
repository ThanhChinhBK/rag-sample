from fastapi import FastAPI, File, UploadFile, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import uuid
import json
import logging
import traceback
from datetime import datetime
from io import BytesIO

from database import db
from models import FileUploadResponse, ChatMessage, ChatResponse, ProcessingStatus
from worker import process_document
from config import settings
from langchain_service import rag_service

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('app.log')
    ]
)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    try:
        logger.info("Starting up FastAPI application...")
        db.connect_all()
        logger.info("Database connections established")
        logger.info("LangChain RAG service with hybrid search initialized")
    except Exception as e:
        logger.error(f"Failed to connect to databases: {e}")
        logger.error(traceback.format_exc())
        raise
    yield
    # Shutdown
    logger.info("Shutting down FastAPI application...")

app = FastAPI(title="General RAG API", version="1.0.0", lifespan=lifespan)

# Add exception handler for better error logging
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global exception on {request.method} {request.url}")
    logger.error(f"Exception type: {type(exc).__name__}")
    logger.error(f"Exception message: {str(exc)}")
    logger.error(f"Traceback: {traceback.format_exc()}")
    
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error occurred",
            "error_type": type(exc).__name__,
            "error_message": str(exc)
        }
    )

# Add request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = datetime.now()
    logger.info(f"Request: {request.method} {request.url}")
    
    try:
        response = await call_next(request)
        process_time = (datetime.now() - start_time).total_seconds()
        logger.info(f"Response: {response.status_code} - {process_time:.3f}s")
        return response
    except Exception as e:
        process_time = (datetime.now() - start_time).total_seconds()
        logger.error(f"Request failed after {process_time:.3f}s: {str(e)}")
        logger.error(traceback.format_exc())
        raise

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {
        "message": "General RAG API is running",
        "version": "1.0.0",
        "hybrid_search_enabled": True,
        "azure_openai_configured": bool(settings.AZURE_OPENAI_ENDPOINT and settings.AZURE_OPENAI_API_KEY),
        "features": [
            "Document Processing (PDF, DOC, DOCX, TXT, MD)",
            "Vector Search with Milvus",
            "Hybrid Search (Vector + Keyword)",
            "AI-Powered Q&A with Azure OpenAI",
            "Async Processing with Celery"
        ]
    }

@app.post("/upload", response_model=FileUploadResponse)
async def upload_file(file: UploadFile = File(...)):
    try:
        logger.info(f"Upload request received for file: {file.filename}")
        file_id = str(uuid.uuid4())
        file_content = await file.read()
        
        logger.info(f"File read successfully, size: {len(file_content)} bytes")
        
        try:
            # Use io.BytesIO to create a file-like object from bytes
            file_stream = BytesIO(file_content)
            
            db.minio_client.put_object(
                settings.MINIO_BUCKET_NAME,
                f"{file_id}/{file.filename}",
                data=file_stream,
                length=len(file_content),
                content_type=file.content_type
            )
            logger.info(f"File stored successfully in MinIO: {file_id}/{file.filename}")
        except Exception as e:
            logger.error(f"MinIO storage error: {str(e)}")
            logger.error(traceback.format_exc())
            raise HTTPException(status_code=500, detail=f"Failed to store file: {str(e)}")
        
        status_data = {
            "file_id": file_id,
            "status": "pending",
            "message": "File uploaded, queued for processing",
            "processed_at": datetime.now().isoformat()
        }
        db.redis_client.setex(f"status:{file_id}", 3600, json.dumps(status_data))
        
        logger.info(f"Queuing document processing for file: {file.filename}")
        process_document.delay(file_id, file.filename)
        
        logger.info(f"Upload completed successfully for file: {file.filename}")
        return FileUploadResponse(
            file_id=file_id,
            filename=file.filename,
            message="File uploaded successfully and queued for processing",
            status="pending"
        )
        
    except Exception as e:
        logger.error(f"Upload endpoint error: {str(e)}")
        logger.error(f"Error type: {type(e).__name__}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

@app.get("/status/{file_id}", response_model=ProcessingStatus)
async def get_processing_status(file_id: str):
    try:
        status_json = db.redis_client.get(f"status:{file_id}")
        if not status_json:
            raise HTTPException(status_code=404, detail="File not found")
        
        status_data = json.loads(status_json)
        return ProcessingStatus(**status_data)
        
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="Invalid status data")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")

@app.post("/chat", response_model=ChatResponse)
async def chat(message: ChatMessage):
    try:
        logger.info(f"Chat request received: {message.message[:100]}...")
        
        # Use LangChain with Azure OpenAI and hybrid search
        logger.info("Calling RAG service to generate answer...")
        result = rag_service.generate_answer(message.message)
        
        logger.info(f"RAG service returned answer with {len(result.get('sources', []))} sources")
        
        response = ChatResponse(
            response=result["answer"],
            sources=result["sources"]
        )
        
        logger.info("Chat response prepared successfully")
        return response
        
    except Exception as e:
        logger.error(f"Chat endpoint error: {str(e)}")
        logger.error(f"Error type: {type(e).__name__}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")

@app.get("/health")
async def health_check():
    try:
        db.redis_client.ping()
        
        health_status = {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "hybrid_search_enabled": True,
            "azure_openai_configured": bool(settings.AZURE_OPENAI_ENDPOINT and settings.AZURE_OPENAI_API_KEY)
        }
        
        return health_status
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "error": str(e)}
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.API_HOST, port=settings.API_PORT)
