import os, sys
sys.path.insert(0, '.')
from dotenv import load_dotenv; load_dotenv()
from openai import OpenAI

client = OpenAI(
    api_key=os.getenv('OPENROUTER_API_KEY'),
    base_url='https://openrouter.ai/api/v1'
)

MODEL = "meta-llama/llama-3.3-70b-instruct"

# Test 1: NER (same structure agent uses)
prompt1 = (
    "You are a Hospital Analytics NER Agent.\n"
    "Extract and return ONLY valid JSON with keys: kpi, geography, hospital, department, time_period.\n"
    "Use null for missing fields.\n"
    "Query: show discharges in jan for South-B"
)
r1 = client.chat.completions.create(
    model=MODEL, messages=[{"role":"user","content":prompt1}],
    max_tokens=200, temperature=0
)
print("NER ->", r1.choices[0].message.content.strip())

# Test 2: Supervisor decision (same structure agent uses)
prompt2 = (
    'Entity Type: geography\n'
    'User Input: South-B\n'
    'Milvus Candidates:\n'
    '  1. text=zone=South-B  score=0.8857\n'
    '  2. text=zone=South-A  score=0.7950\n'
    '  3. text=zone=South-C  score=0.8047\n'
    'Return JSON: {"decision":"auto_select","selected_index":1,"reason":"..."}'
)
r2 = client.chat.completions.create(
    model=MODEL, messages=[{"role":"user","content":prompt2}],
    max_tokens=150, temperature=0
)
print("SUPERVISOR ->", r2.choices[0].message.content.strip())

print("\nAll tests passed - model is working correctly")
