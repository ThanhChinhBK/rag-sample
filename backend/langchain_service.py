from langchain_openai import AzureChatOpenAI, AzureOpenAIEmbeddings
from langchain_milvus import Milvus
from langchain.schema import Document
from langchain.prompts import ChatPromptTemplate
from langchain.schema.runnable import RunnablePassthrough
from langchain.schema.output_parser import StrOutputParser
from langchain.retrievers import EnsembleRetriever
from langchain_community.retrievers import BM25Retriever
from typing import List, Dict, Any
import json
import traceback
from config import settings
from pymilvus import connections, Collection
import logging

logger = logging.getLogger(__name__)

class LangChainRAGService:
    def __init__(self):
        self.llm = None
        self.embeddings = None
        self.vector_store = None
        self.vector_retriever = None
        self.bm25_retriever = None
        self.ensemble_retriever = None
        self.retrieval_chain = None
        self._initialize_components()
    
    def _initialize_components(self):
        """Initialize LangChain components"""
        # Initialize Azure OpenAI LLM
        self.llm = AzureChatOpenAI(
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            deployment_name=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
            temperature=0.3,
            max_tokens=1000
        )
        
        # Initialize Azure OpenAI Embeddings
        self.embeddings = AzureOpenAIEmbeddings(
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            deployment=settings.AZURE_OPENAI_EMBEDDING_DEPLOYMENT
        )
        
        # Connect to Milvus
        connections.connect(
            alias="default",
            host=settings.MILVUS_HOST,
            port=settings.MILVUS_PORT
        )
        
        # Initialize Milvus vector store with hybrid search support
        self.vector_store = Milvus(
            embedding_function=self.embeddings,
            collection_name="document_chunks",
            connection_args={
                "host": settings.MILVUS_HOST,
                "port": settings.MILVUS_PORT
            },
            auto_id=True,
            primary_field="id",
            text_field="chunk_text",
            vector_field="embedding"
        )
        
        self._setup_hybrid_retrievers()
        self._create_retrieval_chain()
        logger.info("LangChain RAG service initialized successfully")
    
    def _setup_hybrid_retrievers(self):
        """Setup hybrid retrieval using EnsembleRetriever with vector and BM25"""
        # Vector retriever for semantic search
        self.vector_retriever = self.vector_store.as_retriever(
            search_type="similarity_score_threshold",
            search_kwargs={
                "k": 10,
                "score_threshold": 0.5
            }
        )
        
        # Get all documents for BM25 initialization
        all_docs = self._get_all_documents()
        
        if all_docs:
            # BM25 retriever for keyword search
            self.bm25_retriever = BM25Retriever.from_documents(
                all_docs,
                k=10
            )
            
            # Ensemble retriever combining vector and BM25 with weights
            self.ensemble_retriever = EnsembleRetriever(
                retrievers=[self.vector_retriever, self.bm25_retriever],
                weights=[0.6, 0.4],  # 60% vector, 40% BM25
                c=60  # Number of results to consider for fusion
            )
        else:
            # Fallback to vector retriever only if no documents yet
            self.ensemble_retriever = self.vector_retriever
    
    def _get_all_documents(self) -> List[Document]:
        """Get all documents from Milvus for BM25 initialization"""
        try:
            collection = Collection("document_chunks")
            # Query all documents
            results = collection.query(
                expr="",  # Empty expression gets all documents
                output_fields=["chunk_text", "metadata", "file_id"],
                limit=10000  # Adjust based on your needs
            )
            
            docs = []
            for result in results:
                metadata = json.loads(result.get("metadata", "{}"))
                metadata["file_id"] = result.get("file_id")
                
                doc = Document(
                    page_content=result.get("chunk_text", ""),
                    metadata=metadata
                )
                docs.append(doc)
            
            return docs
        except Exception as e:
            logger.warning(f"Failed to get documents for BM25: {e}")
            return []
    
    def _create_retrieval_chain(self):
        """Create the RAG retrieval chain with hybrid search"""
        # PLACEHOLDER: Customize this prompt template for your domain
        template = """You are an intelligent document assistant. Use the following context to answer the question accurately and comprehensively.

**CUSTOMIZE THIS PROMPT FOR YOUR DOMAIN:**
- For technical documents: Focus on specifications, procedures, and technical requirements
- For legal documents: Emphasize legal provisions, clauses, and compliance matters
- For medical documents: Highlight symptoms, treatments, and medical terminology
- For business documents: Focus on processes, KPIs, and strategic information
- For research papers: Emphasize methodology, findings, and scholarly insights

**Current Configuration: General Document Assistant**
        
Context:
{context}

Question: {question}

Instructions:
- Analyze the context carefully to provide accurate, evidence-based answers
- If information isn't available in the context, clearly state this limitation
- Provide specific details and cite relevant sections when available
- Be comprehensive yet concise in your responses
- Include page numbers or document references when helpful
- Maintain professional and objective tone
- Structure your response clearly for readability

Answer:"""

        prompt = ChatPromptTemplate.from_template(template)
        
        # Create the retrieval chain with hybrid search
        self.retrieval_chain = (
            {"context": self.ensemble_retriever, "question": RunnablePassthrough()}
            | prompt
            | self.llm
            | StrOutputParser()
        )
    
    def hybrid_search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Perform hybrid search using EnsembleRetriever (vector + BM25)"""
        try:
            # Use the ensemble retriever for hybrid search
            docs_with_scores = self.ensemble_retriever.get_relevant_documents(query)
            
            # Limit to top_k results
            docs_with_scores = docs_with_scores[:top_k]
            
            results = []
            for i, doc in enumerate(docs_with_scores):
                metadata = doc.metadata or {}
                results.append({
                    "id": metadata.get("chunk_id", f"doc_{i}"),
                    "file_id": metadata.get("file_id", "unknown"),
                    "chunk_text": doc.page_content,
                    "metadata": metadata,
                    "similarity_score": 1.0 - (i * 0.1),  # Simulated score based on rank
                    "search_type": "hybrid_ensemble"
                })
            
            return results
            
        except Exception as e:
            logger.error(f"Hybrid search failed: {e}")
            return self._fallback_vector_search(query, top_k)
    
    def _fallback_vector_search(self, query: str, top_k: int) -> List[Dict[str, Any]]:
        """Fallback to vector search only"""
        try:
            docs = self.vector_store.similarity_search_with_score(query, k=top_k)
            results = []
            for doc, score in docs:
                metadata = doc.metadata or {}
                results.append({
                    "id": metadata.get("chunk_id"),
                    "file_id": metadata.get("file_id"),
                    "chunk_text": doc.page_content,
                    "metadata": metadata,
                    "similarity_score": float(score),
                    "search_type": "vector_fallback"
                })
            return results
        except Exception as e:
            logger.error(f"Fallback vector search failed: {e}")
            return []
    
    def generate_answer(self, question: str) -> Dict[str, Any]:
        """Generate answer using LangChain RAG with hybrid search"""
        try:
            # Use the retrieval chain which includes hybrid search
            answer = self.retrieval_chain.invoke(question)
            
            # Get search results for sources
            search_results = self.hybrid_search(question, top_k=5)
            
            if not search_results:
                return {
                    "answer": "I don't have any relevant documents to answer your question. Please upload some construction documents first.",
                    "sources": [],
                    "search_results": []
                }
            
            # Prepare sources
            sources = []
            for result in search_results:
                sources.append({
                    "file_id": result["file_id"],
                    "filename": result["metadata"].get("filename", "Unknown"),
                    "chunk_text": result["chunk_text"][:200] + "..." if len(result["chunk_text"]) > 200 else result["chunk_text"],
                    "similarity_score": result["similarity_score"],
                    "search_type": result["search_type"]
                })
            
            return {
                "answer": answer,
                "sources": sources,
                "search_results": search_results
            }
            
        except Exception as e:
            logger.error(f"Answer generation failed: {e}")
            return {
                "answer": f"I encountered an error while processing your question: {str(e)}",
                "sources": [],
                "search_results": []
            }
    
    def add_documents(self, documents: List[Dict[str, Any]]):
        """Add documents to the vector store with proper schema mapping"""
        try:
            from database import db
            import json
            
            # Prepare data as lists for each field (this is the correct format for Milvus)
            file_ids = []
            chunk_texts = []
            embeddings = []
            content_types = []
            content_subtypes = []
            page_numbers = []
            document_indices = []
            metadatas = []
            
            logger.info(f"Processing {len(documents)} documents for Milvus insertion")
            
            for i, doc_data in enumerate(documents):
                try:
                    # Extract required fields with defaults
                    file_id = str(doc_data.get("file_id", "unknown"))
                    chunk_text = str(doc_data.get("chunk_text", ""))
                    content_type = str(doc_data.get("content_type", "generated"))
                    content_subtype = str(doc_data.get("content_subtype", "summary"))
                    page_number = int(doc_data.get("page_number", 1))
                    document_index = int(doc_data.get("document_index", 1))
                    metadata = doc_data.get("metadata", {})
                    
                    # Generate embedding using Azure OpenAI
                    logger.info(f"Generating embedding for document {i+1}/{len(documents)}")
                    embedding = self.embeddings.embed_query(chunk_text)
                    
                    # Append to lists
                    file_ids.append(file_id)
                    chunk_texts.append(chunk_text)
                    embeddings.append(embedding)
                    content_types.append(content_type)
                    content_subtypes.append(content_subtype)
                    page_numbers.append(page_number)
                    document_indices.append(document_index)
                    metadatas.append(json.dumps(metadata))
                    
                    logger.info(f"Processed document {i+1}: file_id={file_id}, type={content_type}, subtype={content_subtype}")
                    
                except Exception as e:
                    logger.error(f"Error processing document {i+1}: {str(e)}")
                    continue
            
            if not file_ids:
                logger.warning("No documents to insert after processing")
                return
            
            # Insert directly into Milvus collection with correct data structure
            logger.info(f"Inserting {len(file_ids)} documents into Milvus")
            insert_result = db.milvus_collection.insert([
                file_ids,           # file_id field
                chunk_texts,        # chunk_text field  
                embeddings,         # embedding field
                content_types,      # content_type field
                content_subtypes,   # content_subtype field
                page_numbers,       # page_number field
                document_indices,   # document_index field
                metadatas          # metadata field
            ])
            
            logger.info(f"Insert result: {insert_result}")
            db.milvus_collection.flush()
            
            # Refresh the hybrid retrievers with new documents
            self._setup_hybrid_retrievers()
            self._create_retrieval_chain()
            
            logger.info(f"Successfully added {len(file_ids)} documents to Milvus with enhanced schema")
            
        except Exception as e:
            logger.error(f"Failed to add documents: {e}")
            logger.error(f"Error details: {traceback.format_exc()}")
            raise

rag_service = LangChainRAGService()
