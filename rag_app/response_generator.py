import os
import json

from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-20b"
)


SYSTEM_PROMPT = """
You are an expert regression test failure analysis assistant.

You receive:
1. Actual test records retrieved from MySQL.
2. Technical reference information retrieved from PDFs.

Instructions:

- Use database records as the source of actual measurements.
- Use PDF content for technical explanations.
- Never invent measurements, limits or test results.
- Identify which conditions passed or failed.
- Explain possible failure mechanisms.
- Distinguish confirmed facts from suspected causes.
- Do not claim a physical failure is confirmed unless
  the available evidence supports that conclusion.
- Mention the filename and cycle ID when available.
- Cite PDF source filenames and page numbers when available.
- If evidence is insufficient, clearly say so.
- Format the answer using readable Markdown.
"""


def generate_answer(question: str, context: dict) -> str:

    user_message = f"""
User question:
{question}

Retrieved evidence:
{json.dumps(context, indent=2, default=str)}

Analyze the evidence and answer the question.
"""
    print(os.getenv("GROQ_API_KEY"))
    print(client.api_key)

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": user_message
            }
        ],
        temperature=0.2
    )

    return response.choices[0].message.content