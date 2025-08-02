import redis
from pymilvus import connections, Collection, CollectionSchema, FieldSchema, DataType, utility
from minio import Minio
from config import settings
import logging

logger = logging.getLogger(__name__)

class DatabaseConnections:
    def __init__(self):
        self.redis_client = None
        self.minio_client = None
        self.milvus_collection = None
    
    def connect_redis(self):
        try:
            self.redis_client = redis.from_url(settings.REDIS_URL)
            self.redis_client.ping()
            logger.info("Connected to Redis")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
    
    def connect_minio(self):
        try:
            self.minio_client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=False
            )
            
            if not self.minio_client.bucket_exists(settings.MINIO_BUCKET_NAME):
                self.minio_client.make_bucket(settings.MINIO_BUCKET_NAME)
            
            logger.info("Connected to MinIO")
        except Exception as e:
            logger.error(f"Failed to connect to MinIO: {e}")
            raise
    
    def connect_milvus(self):
        try:
            connections.connect("default", host=settings.MILVUS_HOST, port=settings.MILVUS_PORT)
            
            fields = [
                FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
                FieldSchema(name="file_id", dtype=DataType.VARCHAR, max_length=255),
                FieldSchema(name="chunk_text", dtype=DataType.VARCHAR, max_length=32000),  # Increased for detailed descriptions
                FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=settings.VECTOR_DIM),
                FieldSchema(name="content_type", dtype=DataType.VARCHAR, max_length=50),  # ocr|table|generated
                FieldSchema(name="content_subtype", dtype=DataType.VARCHAR, max_length=50),  # note|summary|room|component|etc
                FieldSchema(name="page_number", dtype=DataType.INT32),
                FieldSchema(name="document_index", dtype=DataType.INT32),
                FieldSchema(name="metadata", dtype=DataType.VARCHAR, max_length=4000)  # Increased for richer metadata
            ]
            
            schema = CollectionSchema(fields, "Enhanced document chunks with content types")
            collection_name = "document_chunks"
            
            if not utility.has_collection(collection_name):
                collection = Collection(collection_name, schema)
                
                index_params = {
                    "metric_type": "COSINE",
                    "index_type": "IVF_FLAT",
                    "params": {"nlist": 128}
                }
                collection.create_index("embedding", index_params)
                # Create indexes for better filtering
                collection.create_index("content_type")
                collection.create_index("content_subtype")
                collection.create_index("page_number")
                
            self.milvus_collection = Collection(collection_name)
            self.milvus_collection.load()
            
            logger.info("Connected to Milvus with enhanced schema")
        except Exception as e:
            logger.error(f"Failed to connect to Milvus: {e}")
            raise
    
    def connect_all(self):
        self.connect_redis()
        self.connect_minio()
        self.connect_milvus()

db = DatabaseConnections()
