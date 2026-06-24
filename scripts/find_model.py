"""Find working models for this OpenRouter account."""
import os, sys
sys.path.insert(0, '.')
from dotenv import load_dotenv
load_dotenv()
from openai import OpenAI

client = OpenAI(
    api_key=os.getenv('OPENROUTER_API_KEY'),
    base_url='https://openrouter.ai/api/v1'
)

# Best candidates — strong JSON reasoning, cost-effective
candidates = [
    "deepseek/deepseek-chat-v3-0324",
    "deepseek/deepseek-chat",
    "meta-llama/llama-3.3-70b-instruct",
    "meta-llama/llama-3.1-8b-instruct",
    "mistralai/mistral-7b-instruct",
    "mistralai/mistral-small-3.1-24b-instruct",
    "google/gemma-3-4b-it",
    "qwen/qwen-2.5-7b-instruct",
    "qwen/qwen-2.5-72b-instruct",
]

TEST_PROMPT = 'Return ONLY this JSON, nothing else: {"status": "ok"}'

for model in candidates:
    try:
        r = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": TEST_PROMPT}],
            max_tokens=30,
            temperature=0
        )
        reply = r.choices[0].message.content.strip()
        print(f"  OK  {model:50s}  -> {reply[:50]}")
    except Exception as e:
        msg = str(e)[:80]
        print(f"  ERR {model:50s}  -> {msg}")
