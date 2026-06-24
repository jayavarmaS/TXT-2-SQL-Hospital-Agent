"""Test AWS Bedrock — Claude 3 Haiku."""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from app.config.bedrock_client import call_bedrock

response = call_bedrock("Say hello in one sentence.")
print("Bedrock response:", response)
