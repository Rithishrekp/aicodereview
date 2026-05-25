from fastapi import FastAPI
from pydantic import BaseModel
from groq import Groq
from fastapi.middleware.cors import CORSMiddleware

# Create Groq client
import os
from dotenv import load_dotenv

load_dotenv()

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create FastAPI app
app = FastAPI()

# Request model
class CodeRequest(BaseModel):
    code: str

# API endpoint
@app.post("/review")
def review_code(data: CodeRequest):

    # AI prompt
    prompt = f"""
You are a strict Java compiler and senior code reviewer.

Analyze the code carefully.

Rules:
- Detect syntax errors strictly
- Do not assume missing code
- Do not explain extra theory
- Give concise output only

Return format:

Syntax Errors:
Bugs:
Security Issues:
Optimization Issues:

Code:
{data.code}
"""

    try:

        # Send request to Groq AI
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )

        # Extract AI response
        ai_review = response.choices[0].message.content

        # Return review
        return {
            "review": ai_review
        }

    except Exception as e:

        # Error handling
        return {
            "error": str(e)
        }