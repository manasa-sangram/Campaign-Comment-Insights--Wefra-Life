from google import genai
import json
from google.genai import types

schema = {
    "type": "object",
    "properties": {
        "topic": {"type": "string", "enum": ["effect", "side_effect", "price_availability", "usage_question", "other", "spam"]},
        "sentiment": {"type": "string", "enum": ["positive", "neutral", "negative"]},
        "side_effect_flag": {"type": "boolean"},
        "reason": {"type": "string"},
    },
    "required": ["topic", "sentiment", "side_effect_flag", "reason"],
}

client = genai.Client()  
response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="Von Calmeryn hatte ich einen trockenen Mund. Is this a side effect? Answer in one sentence.",



config=types.GenerateContentConfig(system_instruction="Classify this comment about a medicine.",
         response_mime_type="application/json",   
        response_json_schema=schema,             
    ),
)

print(response.text)

answer = json.loads(response.text)

print(answer["side_effect_flag"])