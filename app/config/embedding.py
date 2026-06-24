from dotenv import load_dotenv, find_dotenv
from google import genai
import os

load_dotenv(find_dotenv(), override=True)

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

def get_embedding(text: str):
    response = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text
    )

    return response.embeddings[0].values