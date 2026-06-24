"""
AWS Bedrock client — Claude 3 Haiku
Uses the credentials already configured via `aws configure` / SSO.
"""
import json
import boto3

# Model ID and region
BEDROCK_MODEL_ID = "anthropic.claude-3-haiku-20240307-v1:0"
BEDROCK_REGION   = "us-east-1"


def call_bedrock(
    prompt: str,
    system: str = "",
    temperature: float = 0.0,
    max_tokens: int = 512,
) -> str:
    """
    Send a prompt to Claude 3 Haiku on Amazon Bedrock.
    Returns the plain text response.
    """
    client = boto3.client(
        service_name="bedrock-runtime",
        region_name=BEDROCK_REGION,
    )

    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": max_tokens,
        "temperature": temperature,
        "messages": [
            {"role": "user", "content": prompt}
        ],
    }

    if system:
        body["system"] = system

    response = client.invoke_model(
        modelId=BEDROCK_MODEL_ID,
        contentType="application/json",
        accept="application/json",
        body=json.dumps(body),
    )

    result = json.loads(response["body"].read())
    return result["content"][0]["text"].strip()
