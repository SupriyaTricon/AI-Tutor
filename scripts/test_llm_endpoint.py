"""
Quick smoke test — hit the real Z.ai endpoint with a test prompt.

Usage:
    source .venv/bin/activate
    python scripts/test_llm_endpoint.py
"""
import asyncio

from app.core.config import settings
from app.modules.llm.factory import get_llm
from app.modules.llm.schemas import ChatMessage


async def main() -> None:
    print(f"Provider: {settings.llm_provider}")
    print(f"Model:    {settings.llm_model}")
    print(f"Base URL: {settings.llm_base_url}")
    print("-" * 50)

    llm = get_llm()

    # --- Test generate() ---
    messages = [
        ChatMessage(role="system", content="You are a helpful tutor. Be concise."),
        ChatMessage(role="user", content="What is Python in one sentence?"),
    ]

    print("\n[generate] Sending request...")
    response = await llm.generate(messages, prompt_version="test-v1")

    print(f"Content:           {response.content}")
    print(f"Model:             {response.model}")
    print(f"Prompt tokens:     {response.prompt_tokens}")
    print(f"Completion tokens: {response.completion_tokens}")
    print(f"Prompt version:    {response.prompt_version}")

    # --- Test stream() ---
    print("\n[stream] Sending request...")
    chunks = []
    async for token in llm.stream(messages, prompt_version="test-v1"):
        chunks.append(token)
        print(token, end="", flush=True)
    print(f"\n\nStreamed {len(chunks)} chunks total.")


if __name__ == "__main__":
    asyncio.run(main())
