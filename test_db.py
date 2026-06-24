# test_embedding.py

from google import genai
import os

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

response = client.models.embed_content(
    model="gemini-embedding-001",
    contents="Revenue"
)

print(len(response.embeddings[0].values))