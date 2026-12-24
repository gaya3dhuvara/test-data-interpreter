import os

from docling.document_converter import DocumentConverter
from docling_core.transforms.chunker import HierarchicalChunker
from hierarchical.postprocessor import ResultPostprocessor

from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct,
    Filter, FieldCondition, MatchValue,
)
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# ":memory:" keeps the demo isolated and avoids the exclusive local-storage lock.
# For persistence, set QDRANT_LOCATION to a directory instead.
# Production use: QdrantClient(url="http://localhost:6333")

SOURCE = "pdf_files\\temperature_sensor_failure_analysis_reference.pdf"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
embedder = SentenceTransformer(EMBEDDING_MODEL)
COLLECTION_NAME = "docs"
QDRANT_LOCATION = os.getenv("QDRANT_LOCATION", ":memory:")

def load_document(source: str):
    """
    Parse a PDF using Docling.
    Returns a DoclingDocument object — not a plain string.
    """
    try:
        converter = DocumentConverter()
        result = converter.convert(source)
        ResultPostprocessor(result).process()
        return result.document
    except Exception as e:
        print(f"Error occurred while loading document: {e}")
        return None

def convert_chunk(doc_chunk) -> dict:
    """
    Convert a Docling DocChunk into a plain dict.

    headings   → list preserved as-is
    content    → paragraph text
    chunk_text → breadcrumb + content  (what gets embedded)
    """
    headings   = doc_chunk.meta.headings or []
    content    = doc_chunk.text.strip()
    breadcrumb = " > ".join(headings)
    chunk_text = f"{breadcrumb}\n\n{content}" if breadcrumb else content

    return {
        "headings":   headings,
        "content":    content,
        "chunk_text": chunk_text,
    }

def ingestion(question: str, topk: int):
    """
    Ingest a document into Qdrant.
    """
    client = None
    try:
        doc = load_document(SOURCE)
        print(f"Document loaded: {doc.name}")

        chunker   = HierarchicalChunker()
        doc_chunks = list(chunker.chunk(doc))

        print(f"Total chunks: {len(doc_chunks)}")

        chunks = [convert_chunk(c) for c in doc_chunks]

        client = QdrantClient(location=QDRANT_LOCATION)

        chunk_texts = [c["chunk_text"] for c in chunks]

        print(f"Embedding {len(chunk_texts)} chunks …")
        embeddings = embedder.encode(chunk_texts, show_progress_bar=True)

        print(f"Shape: {embeddings.shape}")

        DIM = embedder.get_embedding_dimension()
        client.recreate_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(
                size=DIM,
                distance=Distance.COSINE,
            ),
        )
        print("Collection created.")

        points = [
            PointStruct(
                id=idx,
                vector=embedding.tolist(),
                payload={
                    "headings":   chunk["headings"],   # stored as a JSON array
                    "content":    chunk["content"],
                    "chunk_text": chunk["chunk_text"],
                },
            )
            for idx, (chunk, embedding) in enumerate(zip(chunks, embeddings))
        ]

        result = client.upsert(
            collection_name=COLLECTION_NAME,
            points=points,
            wait=True,
        )
        print(f"Indexed {len(points)} points — status: {result.status}")

        info = client.get_collection(COLLECTION_NAME)
        print(f"Points     : {info.points_count}")
        print(f"Dimensions : {info.config.params.vectors.size}")

        query_vector = embedder.encode(question).tolist()
        
        hits = client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            limit=topk,
            with_payload=True,
        )

        return [{**hit.payload, "score": round(hit.score, 4)} for hit in hits.points]

    finally:
        if client is not None:
            client.close()

from query_router import classify_question

from database import (
    get_test_filenames,
    get_cycle_results,
    get_failed_cycles
)

from response_generator import generate_answer


def process_question(question):

    # 1. Ask Groq to classify the question
    intent = classify_question(question)

    database_data = []
    pdf_data = []

    # 2. Handle database requests
    if intent.route in ["DATABASE", "BOTH"]:

        if intent.database_action == "TEST_FILES":

            database_data = get_test_filenames()

        else:

            # Resolve filename
            filename = intent.filename

            if not filename:
                files = get_test_filenames()

                if len(files) == 0:
                    return {
                        "status": "not_found",
                        "message": "No test files found."
                    }

                if len(files) > 1:
                    return {
                        "status": "clarification_required",
                        "message": "Which test file should I use?",
                        "available_files": files
                    }

                filename = files[0]

            # Retrieve cycle results
            if intent.database_action == "CYCLE_RESULTS":

                if intent.cycle_id is None:
                    return {
                        "status": "clarification_required",
                        "message": "Please specify the cycle ID."
                    }

                database_data = get_cycle_results(
                    filename,
                    intent.cycle_id
                )

            # Retrieve failed cycles
            elif intent.database_action == "FAILED_CYCLES":

                database_data = get_failed_cycles(filename)

    # 3. Retrieve technical PDF information
    if intent.route in ["PDF", "BOTH"]:

        pdf_data = ingestion(
            question,
            top_k=4
        )

    # 4. Combine retrieved information
    context = {
        "database_records": database_data,
        "pdf_evidence": pdf_data
    }

    # 5. Generate final answer using Groq
    answer = generate_answer(
        question,
        context
    )

    return {
        "status": "success",
        "route": intent.route,
        "database_action": intent.database_action,
        "answer": answer,
        "database_records": database_data,
        "pdf_sources": [
            {
                "source": item.get("source"),
                "page": item.get("page")
            }
            for item in pdf_data
        ]
    }