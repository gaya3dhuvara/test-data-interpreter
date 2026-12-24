
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from database import (
    get_cycle_results,
    get_failed_cycles,
    get_test_filenames
)

from rag import (ingestion)

app = FastAPI(title="Regression Test API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET"],
    allow_headers=["*"]
)

from dotenv import load_dotenv

load_dotenv()
import os
print("GROQ_API_KEY:", os.getenv("GROQ_API_KEY"))

from rag import process_question

app = FastAPI()


@app.post("/api/chat")
def chat(request: dict):

    try:
        question = request.get("question")

        if not question:
            raise HTTPException(
                status_code=400,
                detail="Question is required"
            )

        result = process_question(question)

        return result

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


@app.get("/api/test-files")
def test_files():

    return get_test_filenames()


@app.get("/api/test-cycle")
def test_cycle(
    filename: str,
    cycle_id: int = Query(gt=0)
):

    results = get_cycle_results(filename, cycle_id)

    if not results:
        raise HTTPException(
            status_code=404,
            detail="Test cycle not found"
        )

    return results


@app.get("/api/failed-cycles")
def failed_cycles(filename: str):

    return get_failed_cycles(filename)

@app.get("/api/check-pdf")
def check_pdf(question: str, topk: int):
    results = ingestion(question, topk)
    return results
