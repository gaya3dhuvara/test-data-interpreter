import os
import json

from groq import Groq
from pydantic import BaseModel
from typing import Literal, Optional
from dotenv import load_dotenv

load_dotenv()

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-20b"
)


class QueryIntent(BaseModel):
    route: Literal["DATABASE", "PDF", "BOTH"]

    database_action: Literal[
        "TEST_FILES",
        "CYCLE_RESULTS",
        "FAILED_CYCLES",
        "NONE"
    ] = "NONE"

    filename: Optional[str] = None
    cycle_id: Optional[int] = None
    explanation: str


SYSTEM_PROMPT = SYSTEM_PROMPT = """
You are a query-routing assistant for a regression
test analysis application.

Available sources:

DATABASE:
- Actual test records
- Test filenames
- Cycle readings
- Failed cycles

PDF:
- Sensor specifications
- Failure mechanisms
- Troubleshooting information
- Electrical and physical characteristics

Routing rules:

1. Questions asking for available files:
   route = DATABASE
   database_action = TEST_FILES

2. Questions asking for readings of a particular cycle:
   route = DATABASE
   database_action = CYCLE_RESULTS

3. Questions asking for failed cycles:
   route = DATABASE
   database_action = FAILED_CYCLES

4. Questions asking why an actual cycle failed:
   route = BOTH
   database_action = CYCLE_RESULTS

5. General technical questions:
   route = PDF
   database_action = NONE

6. Questions about actual sensor readings and their
   technical failure mechanisms:
   route = BOTH

Never invent filenames or cycle IDs.
Only extract them when explicitly mentioned or
unambiguously established in conversation context.

Return valid JSON with:
route, database_action, filename, cycle_id, explanation.

Use null for unknown filename and cycle_id.
"""

def classify_question(question: str) -> QueryIntent:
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
                "content": question
            }
        ],
        response_format={"type": "json_object"},
        temperature=0.1
    )

    result = response.choices[0].message.content

    parsed = json.loads(result)

    return QueryIntent(**parsed)