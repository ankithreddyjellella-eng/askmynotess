from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pypdf import PdfReader
from openai import OpenAI
import os
import re

app = FastAPI(title="AskMyNotes API")


# ---------------------------------------------------------
# CORS
# ---------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------
# OpenAI
# ---------------------------------------------------------

# IMPORTANT:
# Set your API key as an environment variable.
#
# Windows PowerShell:
# $env:OPENAI_API_KEY="your_api_key_here"

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY")
)


# ---------------------------------------------------------
# Store currently uploaded PDF
# ---------------------------------------------------------

pdf_text = ""
pdf_filename = ""


# ---------------------------------------------------------
# Request model
# ---------------------------------------------------------

class QuestionRequest(BaseModel):
    question: str


# ---------------------------------------------------------
# Health check
# ---------------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "AskMyNotes backend is running"
    }


# ---------------------------------------------------------
# PDF text extraction
# ---------------------------------------------------------

def extract_pdf_text(file_path: str) -> str:
    reader = PdfReader(file_path)

    pages = []

    for page_number, page in enumerate(reader.pages):
        try:
            text = page.extract_text()

            if text:
                pages.append(
                    f"\n--- Page {page_number + 1} ---\n{text}"
                )

        except Exception as e:
            print(
                f"Could not read page {page_number + 1}: {e}"
            )

    return "\n".join(pages)


# ---------------------------------------------------------
# Split PDF into chunks
# ---------------------------------------------------------

def split_text(text: str, chunk_size: int = 5000):
    text = re.sub(r"\s+", " ", text).strip()

    chunks = []

    start = 0

    while start < len(text):
        end = start + chunk_size

        # Try to end at a sentence
        if end < len(text):
            possible_end = text.rfind(".", start, end)

            if possible_end > start + 1000:
                end = possible_end + 1

        chunks.append(text[start:end])

        start = end

    return chunks


# ---------------------------------------------------------
# Find relevant PDF chunks
# ---------------------------------------------------------

def find_relevant_chunks(question: str, text: str, max_chunks: int = 5):
    chunks = split_text(text)

    question_words = set(
        word.lower()
        for word in re.findall(r"\b[a-zA-Z0-9]+\b", question)
        if len(word) > 2
    )

    scored_chunks = []

    for chunk in chunks:

        chunk_words = set(
            word.lower()
            for word in re.findall(
                r"\b[a-zA-Z0-9]+\b",
                chunk
            )
        )

        score = len(question_words.intersection(chunk_words))

        scored_chunks.append(
            (score, chunk)
        )

    scored_chunks.sort(
        key=lambda x: x[0],
        reverse=True
    )

    return [
        chunk
        for score, chunk in scored_chunks[:max_chunks]
        if score > 0
    ]


# ---------------------------------------------------------
# Upload PDF
# ---------------------------------------------------------

@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):

    global pdf_text
    global pdf_filename

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed."
        )

    upload_dir = "uploads"

    os.makedirs(upload_dir, exist_ok=True)

    file_path = os.path.join(
        upload_dir,
        file.filename
    )

    contents = await file.read()

    with open(file_path, "wb") as f:
        f.write(contents)

    try:

        extracted_text = extract_pdf_text(file_path)

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"Could not read PDF: {str(e)}"
        )

    if not extracted_text.strip():

        raise HTTPException(
            status_code=400,
            detail=(
                "No text could be extracted from this PDF. "
                "If this is a scanned PDF, OCR is required."
            )
        )

    pdf_text = extracted_text
    pdf_filename = file.filename

    return {
        "message": "PDF uploaded successfully",
        "filename": file.filename,
        "pages_text_length": len(extracted_text)
    }


# ---------------------------------------------------------
# Ask question
# ---------------------------------------------------------

@app.post("/ask")
async def ask_question(request: QuestionRequest):

    global pdf_text
    global pdf_filename

    question = request.question.strip()

    if not question:

        raise HTTPException(
            status_code=400,
            detail="Please enter a question."
        )

    if not pdf_text:

        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF first."
        )

    if not os.getenv("OPENAI_API_KEY"):

        raise HTTPException(
            status_code=500,
            detail=(
                "OPENAI_API_KEY is not configured. "
                "Please add your API key before asking questions."
            )
        )

    # Find only relevant parts of the PDF
    relevant_chunks = find_relevant_chunks(
        question,
        pdf_text,
        max_chunks=5
    )

    if not relevant_chunks:

        return {
            "answer": (
                "I could not find information related to "
                "that question in the uploaded PDF."
            ),
            "filename": pdf_filename
        }

    context = "\n\n".join(relevant_chunks)

    prompt = f"""
You are AskMyNotes, an AI assistant that answers questions
ONLY from the uploaded PDF.

Uploaded PDF:
{pdf_filename}

Relevant content from the PDF:
-------------------------
{context}
-------------------------

User question:
{question}

Instructions:

1. Answer using ONLY the information contained in the PDF content above.
2. Do not invent information.
3. Do not use outside knowledge.
4. If the answer is not present in the provided PDF content,
   say clearly that the answer was not found in the PDF.
5. Give a clear and easy-to-understand answer.
6. If useful, mention the page number shown in the PDF text.
"""

    try:

        response = client.responses.create(
            model="gpt-5-mini",
            input=prompt
        )

        answer = response.output_text

    except Exception as e:

        print("OpenAI error:", e)

        raise HTTPException(
            status_code=500,
            detail=f"AI request failed: {str(e)}"
        )

    return {
        "answer": answer,
        "filename": pdf_filename
    }