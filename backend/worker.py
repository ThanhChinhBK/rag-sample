from celery import Celery
from database import db
from config import settings
from langchain_service import rag_service
import json
import logging
from datetime import datetime
from document_processor import process_draw_pdf

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

celery_app = Celery(
    'document_worker',
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
)

@celery_app.task
def process_document(file_id: str, filename: str):
    try:
        logger.info(f"Processing document: {filename} (ID: {file_id})")
        
        db.connect_all()
        
        status_data = {
            "file_id": file_id,
            "status": "processing",
            "message": "Processing document chunks with structured extraction",
            "processed_at": datetime.now().isoformat()
        }
        db.redis_client.setex(f"status:{file_id}", 3600, json.dumps(status_data))
        
        # Use structured PDF processing for PDF files, mock for others
        if filename.lower().endswith('.pdf'):
            chunks = process_draw_pdf(file_id, filename)
        else:
            raise Exception(f"Unsupported file type: {filename}")
        adapted_chunks = []
        for chunk in chunks:
            adapted_chunk = {
                "file_id": chunk["file_id"],
                "chunk_text": chunk["chunk_text"],
                "metadata": chunk["metadata"]
            }
            # Add new fields if they exist (for PDF processing)
            if "content_type" in chunk:
                adapted_chunk["content_type"] = chunk["content_type"]
                adapted_chunk["content_subtype"] = chunk["content_subtype"]
                adapted_chunk["page_number"] = chunk["page_number"]
                adapted_chunk["document_index"] = chunk["document_index"]
            else:
                # Set defaults for non-PDF files
                adapted_chunk["content_type"] = "generated"
                adapted_chunk["content_subtype"] = "summary"
                adapted_chunk["page_number"] = 1
                adapted_chunk["document_index"] = chunk["metadata"].get("chunk_index", 1)
            
            adapted_chunks.append(adapted_chunk)
        
        rag_service.add_documents(adapted_chunks)
        logger.info(f"Added {len(chunks)} chunks to LangChain hybrid search with structured data")
        
        status_data.update({
            "status": "completed",
            "message": f"Successfully processed {len(chunks)} chunks with structured extraction",
            "processed_at": datetime.now().isoformat()
        })
        db.redis_client.setex(f"status:{file_id}", 3600, json.dumps(status_data))
        
        logger.info(f"Successfully processed document: {filename} ({len(chunks)} chunks)")
        return {"status": "completed", "chunks_count": len(chunks), "structured_extraction": True}
        
    except Exception as e:
        logger.error(f"Error processing document {filename}: {str(e)}")
        
        status_data = {
            "file_id": file_id,
            "status": "failed",
            "message": f"Processing failed: {str(e)}",
            "processed_at": datetime.now().isoformat()
        }
        db.redis_client.setex(f"status:{file_id}", 3600, json.dumps(status_data))
        
        raise
