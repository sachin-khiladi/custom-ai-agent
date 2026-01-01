"""
Streaming response example.
"""
import asyncio
from dotenv import load_dotenv

from src.memory.redis_memory import RedisMemoryStore
from src.memory.cosmos_memory import CosmosMemoryStore
from src.memory.unified_manager import UnifiedMemoryManager
from src.services.azure_openai import AzureOpenAIService
from src.agents.ai_agent import AIAgent
from src.config.settings import load_config


async def main():
    """Streaming example."""
    load_dotenv()
    config = load_config()

    # Initialize services
    llm_service = AzureOpenAIService(
        endpoint=config.openai.endpoint,
        api_key=config.openai.api_key,
        deployment_name=config.openai.deployment_name
    )

    redis_store = RedisMemoryStore(
        host=config.redis.host,
        port=config.redis.port,
        password=config.redis.password,
        ssl=config.redis.ssl
    )

    cosmos_store = CosmosMemoryStore(
        endpoint=config.cosmos.endpoint,
        key=config.cosmos.key
    )

    memory_manager = UnifiedMemoryManager(
        redis_store=redis_store,
        cosmos_store=cosmos_store
    )

    agent = AIAgent(
        memory_manager=memory_manager,
        llm_service=llm_service
    )

    try:
        await agent.initialize()

        user_id = "user_streaming"
        session_id = "session_streaming"

        user_message = "Tell me a short story about an AI agent."

        print(f"User: {user_message}\n")
        print("Assistant: ", end="", flush=True)

        # Stream the response
        async for chunk in agent.chat_stream(user_id, session_id, user_message):
            print(chunk, end="", flush=True)

        print("\n")

    finally:
        await agent.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
