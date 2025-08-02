from typing import List, Dict, Any
from datetime import datetime
import base64
import io
import json
import re
from pdf2image import convert_from_bytes
import openai
from config import settings

# Configurable prompt for document extraction - customize for your domain
DOCUMENT_EXTRACTION_PROMPT = """Analyze this document page and extract content by location and type.

**CUSTOMIZE THIS PROMPT FOR YOUR DOMAIN:**
- For technical documents: Focus on specifications, procedures, and technical details
- For legal documents: Extract clauses, terms, and legal provisions  
- For medical documents: Identify symptoms, treatments, and medical terminology
- For business documents: Extract KPIs, processes, and business logic
- For research papers: Focus on methodology, findings, and citations

**Current Configuration: General Document Processing**
- Preserve all original text/tables from headers, footers, and margins using exact wording
- For main content areas, generate comprehensive descriptions covering all visible elements
- Include context about document structure, formatting, and relationships between elements

Return results as a JSON array in this format:

[
  {
    "text": "Either extracted text content OR detailed description of visual elements",
    "type": "text|table|figure|header|footer|metadata",
    "subtype": "title|paragraph|list|chart|diagram|annotation|reference"
  }
]

Instructions:
- For text content: Extract exactly as written, preserve formatting
- For tables: Include all data with clear structure and relationships
- For figures/diagrams: Generate detailed descriptions of visual elements
- For generated descriptions: Be comprehensive and include context
- Ensure valid JSON formatting with proper escaping"""

def process_draw_pdf(file_id: str, filename: str) -> List[Dict[str, Any]]:
    """Process PDF by converting pages to images and extracting structured documents using OpenAI Vision API"""
    from database import db
    
    try:
        # Get PDF file from MinIO
        pdf_data = db.minio_client.get_object(
            settings.MINIO_BUCKET_NAME,
            f"{file_id}/{filename}"
        )
        pdf_bytes = pdf_data.read()
        
        # Convert PDF pages to images
        images = convert_from_bytes(pdf_bytes, dpi=300, fmt='PNG')
        
        chunks = []
        
        for page_num, image in enumerate(images, 1):
            # Convert PIL image to base64 for OpenAI API
            buffered = io.BytesIO()
            image.save(buffered, format="PNG")
            img_base64 = base64.b64encode(buffered.getvalue()).decode()
            
            # Extract structured documents from image using OpenAI Vision API
            extracted_docs = extract_structured_documents_from_image(img_base64, page_num)
            extracted_docs_json = json.dumps(extracted_docs)
            print(f"Extracted docs for page {page_num} of {filename}: {extracted_docs_json}")
            # Process each extracted document as a separate chunk with enhanced metadata
            for doc_idx, doc_data in enumerate(extracted_docs, 1):
                chunk = {
                    "file_id": file_id,
                    "chunk_text": doc_data["text"],
                    "content_type": doc_data.get("type", "unknown"),
                    "content_subtype": doc_data.get("subtype", "unknown"),
                    "page_number": page_num,
                    "document_index": doc_idx,
                    "metadata": {
                        "chunk_id": f"{file_id}_page_{page_num}_doc_{doc_idx}",
                        "filename": filename,
                        "page_number": page_num,
                        "document_index": doc_idx,
                        "total_pages": len(images),
                        "file_type": "pdf",
                        "extraction_method": "openai_vision_structured",
                        "content_type": doc_data.get("type", "unknown"),
                        "content_subtype": doc_data.get("subtype", "unknown"),
                        "text_length": len(doc_data["text"]),
                        "processed_at": datetime.now().isoformat()
                    }
                }
                chunks.append(chunk)
        
        return chunks
        
    except Exception as e:
        print(f"Error processing PDF {filename}: {str(e)}")
        raise Exception(f"Failed to process PDF {filename}: {str(e)}")

def extract_structured_documents_from_image(image_base64: str, page_num: int) -> List[Dict[str, str]]:
    """Extract structured documents from a single image using OpenAI Vision API with JSON response"""
    try:
        client = openai.AzureOpenAI(
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION
        )
        
        response = client.chat.completions.create(
            model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": DOCUMENT_EXTRACTION_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{image_base64}",
                                "detail": "high"
                            }
                        }
                    ]
                }
            ],
            max_tokens=4000,
            temperature=0.1
        )
        
        extracted_text = response.choices[0].message.content
        
        # Parse JSON response
        documents = parse_json_response(extracted_text, page_num)
        
        # Validate and filter documents
        valid_documents = []
        for doc in documents:
            if validate_document_structure(doc):
                # Ensure minimum content length for meaningful extraction
                if len(doc.get("text", "").strip()) > 20:
                    valid_documents.append(doc)
        
        # If no valid documents were extracted, create a fallback
        if not valid_documents:
            valid_documents = [{
                "text": f"Page {page_num}: Unable to extract structured content from this image. The page may contain graphics, diagrams, or text that requires manual review.",
                "type": "generated",
                "subtype": "note"
            }]
        
        return valid_documents
        
    except Exception as e:
        print(f"Error extracting structured documents from image on page {page_num}: {str(e)}")
        # Return a fallback document
        return [{
            "text": f"Page {page_num}: Error occurred during document extraction. Manual review recommended. Error: {str(e)}",
            "type": "generated",
            "subtype": "note"
        }]

def parse_json_response(response_text: str, page_num: int) -> List[Dict[str, str]]:
    """Parse JSON response from OpenAI, handling various response formats"""
    try:
        json_match = re.search(r'\[[\s\S]*\]', response_text)
        if json_match:
            json_str = json_match.group(0)
            documents = json.loads(json_str)
            return documents if isinstance(documents, list) else [documents]
        
        # If no JSON array found, try to parse the entire response as JSON
        try:
            parsed = json.loads(response_text)
            return parsed if isinstance(parsed, list) else [parsed]
        except json.JSONDecodeError:
            pass
        
        # If JSON parsing fails, create a structured document from the text
        return [{
            "text": response_text.strip(),
            "type": "generated",
            "subtype": "summary"
        }]
        
    except Exception as e:
        print(f"Error parsing JSON response for page {page_num}: {str(e)}")
        return [{
            "text": f"Page {page_num}: Failed to parse structured response. Raw content: {response_text[:500]}...",
            "type": "generated",
            "subtype": "note"
        }]

def validate_document_structure(doc: Dict[str, str]) -> bool:
    """Validate that a document has the required structure"""
    if not isinstance(doc, dict):
        return False
    
    # Check required fields
    if "text" not in doc or not isinstance(doc["text"], str):
        return False
    
    # Validate content type - generalized for any domain
    valid_types = ["text", "table", "figure", "header", "footer", "metadata", "generated"]
    if doc.get("type") not in valid_types:
        doc["type"] = "text"  # Default fallback
    
    # Validate content subtype - generalized categories
    valid_subtypes = ["title", "paragraph", "list", "chart", "diagram", "annotation", "reference", "summary", "note"]
    if doc.get("subtype") not in valid_subtypes:
        doc["subtype"] = "paragraph"  # Default fallback
    
    return True

def mock_extract_chunks(file_id: str, filename: str) -> List[Dict[str, Any]]:
    """Generate mock document chunks for testing - customize these examples for your domain"""
    file_ext = filename.lower().split('.')[-1] if '.' in filename else 'txt'
    
    # PLACEHOLDER: Customize these mock examples for your specific domain
    if file_ext in ['pdf', 'doc', 'docx']:
        base_texts = [
            f"Document overview and summary for {file_id[:8]}. Key topics include main objectives, scope, and important considerations.",
            f"Technical specifications and requirements: detailed parameters, standards compliance, and implementation guidelines for project {file_id[:8]}.",
            f"Process workflow and timeline: sequential steps from initiation through completion, including milestones and deliverables.",
            f"Quality assurance and validation: testing procedures, acceptance criteria, and verification methods for deliverable quality.",
            f"Risk management and mitigation: identified risks, probability assessments, and recommended mitigation strategies."
        ]
    elif file_ext in ['txt', 'md']:
        base_texts = [
            f"Meeting notes and discussion points from {filename}. Key decisions, action items, and follow-up requirements outlined.",
            f"Technical requirements and specifications: performance criteria, compatibility requirements, and implementation standards.",
            f"Operational procedures and guidelines: step-by-step processes, best practices, and standard operating procedures.",
            f"Analysis and findings: data interpretation, insights, and recommendations based on comprehensive evaluation.",
            f"Reference materials and documentation: supporting information, citations, and additional resources for context."
        ]
    else:
        base_texts = [
            f"Document {filename} contains structured information covering key concepts and procedures relevant to the domain.",
            f"Detailed specifications and guidelines outlined for compliance with established standards and best practices.",
            f"Comprehensive information including processes, requirements, and implementation details for successful execution."
        ]
    
    chunks = []
    for i, text in enumerate(base_texts):
        chunk = {
            "file_id": file_id,
            "chunk_text": text,
            "metadata": {
                "chunk_id": f"{file_id}_chunk_{i+1}",
                "filename": filename,
                "chunk_index": i + 1,
                "total_chunks": len(base_texts),
                "file_type": file_ext,
                "processed_at": datetime.now().isoformat()
            }
        }
        chunks.append(chunk)
    
    return chunks
