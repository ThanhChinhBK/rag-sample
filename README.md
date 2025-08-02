# General RAG System

A scalable, production-ready Retrieval-Augmented Generation (RAG) system built with FastAPI, Milvus vector database, and Azure OpenAI. This system enables intelligent document processing, vector storage, and AI-powered question answering.

## Features

- **Document Processing**: Support for PDF, DOC, DOCX, TXT, and MD files
- **Intelligent Chunking**: Advanced document parsing with OCR and vision AI for complex documents
- **Vector Search**: High-performance similarity search using Milvus vector database
- **Hybrid Search**: Combines vector similarity with keyword matching for better results
- **AI-Powered Q&A**: Azure OpenAI integration for natural language responses
- **Scalable Architecture**: Async processing with Celery and Redis
- **Object Storage**: MinIO for reliable file storage
- **Production Ready**: Docker containerization and comprehensive logging

## Architecture

```
Frontend (React) → FastAPI Backend → Celery Workers
                     ↓
Vector DB (Milvus) + Redis Cache + MinIO Storage
                     ↓
Azure OpenAI (Embeddings + Chat)
```

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.10+
- Node.js 16+

### Environment Setup

1. Clone the repository:
```bash
git clone <your-repo-url>
cd general-rag-system
```

2. Create environment file:
```bash
cp .env.example .env
```

3. Configure your `.env` file with Azure OpenAI credentials:
```env
# Azure OpenAI Configuration (Required)
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your-api-key
AZURE_OPENAI_API_VERSION=2024-02-15-preview
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-ada-002

# Optional: Custom service configurations
REDIS_URL=redis://localhost:6379/0
MILVUS_HOST=localhost
MILVUS_PORT=19530
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET_NAME=documents
```

### Run with Docker

```bash
docker-compose up -d
```

### Local Development

1. Install backend dependencies:
```bash
cd backend
pip install -r requirements.txt
```

2. Install frontend dependencies:
```bash
cd frontend
npm install
```

3. Start services:
```bash
# Start infrastructure
docker-compose up -d redis milvus minio

# Start backend
cd backend
uvicorn main:app --reload

# Start worker (new terminal)
cd backend
celery -A worker worker --loglevel=info

# Start frontend (new terminal)
cd frontend
npm start
```

## API Documentation

Once running, visit:
- **API Docs**: http://localhost:8000/docs
- **Frontend**: http://localhost:3000
- **MinIO Console**: http://localhost:9001

### Key Endpoints

- `POST /upload` - Upload documents for processing
- `GET /status/{file_id}` - Check processing status
- `POST /chat` - Ask questions about uploaded documents
- `GET /documents` - List processed documents

## Customization Guide

### 1. Document Processing

Customize document parsing in `backend/document_processor.py`:

```python
# Modify DOCUMENT_EXTRACTION_PROMPT for your domain
DOCUMENT_EXTRACTION_PROMPT = """
Analyze this [YOUR_DOMAIN] document and extract relevant information...
[Customize the prompt for your specific use case]
"""

# Add custom file type handlers
def process_custom_format(file_id: str, filename: str) -> List[Dict[str, Any]]:
    # Your custom processing logic
    pass
```

### 2. Search and Retrieval

Customize search behavior in `backend/langchain_service.py`:

```python
# Modify search parameters
SEARCH_PARAMS = {
    "metric_type": "COSINE",
    "params": {"nprobe": 10},
    "limit": 10  # Adjust result count
}

# Customize response generation
def generate_response(query: str, context: str) -> str:
    # Your custom response logic
    pass
```

### 3. Frontend Customization

Update the React frontend in `frontend/src/`:

- `components/FileUpload.tsx` - File upload interface
- `components/ChatInterface.tsx` - Q&A interface
- `components/DocumentList.tsx` - Document management
- `App.tsx` - Main application layout

### 4. Domain-Specific Adaptations

For specialized domains, consider:

1. **Medical/Legal**: Implement HIPAA/compliance features
2. **E-commerce**: Add product-specific metadata extraction
3. **Research**: Include citation and reference tracking
4. **Technical**: Add code and diagram analysis

## Deployment

### Production Configuration

1. **Security**: Update default credentials and enable SSL
2. **Scaling**: Configure Celery workers based on load
3. **Monitoring**: Add logging and health checks
4. **Backup**: Implement vector database backup strategy

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI service endpoint | Required |
| `AZURE_OPENAI_API_KEY` | Azure OpenAI API key | Required |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `MILVUS_HOST` | Milvus database host | `localhost` |
| `MINIO_ENDPOINT` | MinIO storage endpoint | `localhost:9000` |

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For questions and support:
- Create an issue on GitHub
- Check the documentation at `/docs`
- Review the API documentation at `/docs` when running

## Roadmap

- [ ] Multi-language support
- [ ] Advanced analytics dashboard
- [ ] Plugin system for custom processors
- [ ] Enhanced security features
- [ ] Performance optimizations
