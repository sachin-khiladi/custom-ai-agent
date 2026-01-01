"""
Function calling example with the AI agent.
"""
import asyncio
from datetime import datetime
from dotenv import load_dotenv

from src.memory.redis_memory import RedisMemoryStore
from src.memory.cosmos_memory import CosmosMemoryStore
from src.memory.unified_manager import UnifiedMemoryManager
from src.services.azure_openai import AzureOpenAIService
from src.agents.ai_agent import AIAgent
from src.config.settings import load_config


# Define some example functions
async def get_weather(location: str) -> dict:
    """Get weather for a location (mock function)."""
    return {
        "location": location,
        "temperature": 72,
        "condition": "Sunny",
        "humidity": 65
    }


async def search_database(query: str) -> list:
    """Search database (mock function)."""
    return [
        {"id": 1, "title": f"Result for: {query}", "relevance": 0.95},
        {"id": 2, "title": f"Another result for: {query}", "relevance": 0.87}
    ]


async def schedule_meeting(title: str, date: str, time: str) -> dict:
    """Schedule a meeting (mock function)."""
    return {
        "status": "success",
        "meeting_id": "MTG123",
        "title": title,
        "scheduled_for": f"{date} at {time}"
    }


async def main():
    """Function calling example."""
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

    # Define function schemas
    functions = [
        {
            "name": "get_weather",
            "description": "Get the current weather for a location",
            "parameters": {
                "type": "object",
                "properties": {
                    "location": {
                        "type": "string",
                        "description": "The city and state, e.g. San Francisco, CA"
                    }
                },
                "required": ["location"]
            }
        },
        {
            "name": "search_database",
            "description": "Search the database for relevant information",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query"
                    }
                },
                "required": ["query"]
            }
        },
        {
            "name": "schedule_meeting",
            "description": "Schedule a meeting",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "Meeting title"
                    },
                    "date": {
                        "type": "string",
                        "description": "Meeting date (YYYY-MM-DD)"
                    },
                    "time": {
                        "type": "string",
                        "description": "Meeting time (HH:MM)"
                    }
                },
                "required": ["title", "date", "time"]
            }
        }
    ]

    # Map function names to implementations
    function_implementations = {
        "get_weather": get_weather,
        "search_database": search_database,
        "schedule_meeting": schedule_meeting
    }

    try:
        await agent.initialize()

        user_id = "user_functions"
        session_id = "session_functions"

        print("=== Function Calling Example ===\n")

        # Example 1: Weather query
        user_msg_1 = "What's the weather like in Seattle?"
        print(f"User: {user_msg_1}")
        response_1 = await agent.execute_function_call(
            user_id, session_id, user_msg_1, functions, function_implementations
        )
        print(f"Assistant: {response_1}\n")

        # Example 2: Database search
        user_msg_2 = "Search for information about AI agents"
        print(f"User: {user_msg_2}")
        response_2 = await agent.execute_function_call(
            user_id, session_id, user_msg_2, functions, function_implementations
        )
        print(f"Assistant: {response_2}\n")

        # Example 3: Schedule meeting
        user_msg_3 = "Schedule a meeting titled 'AI Review' for tomorrow at 2pm"
        print(f"User: {user_msg_3}")
        response_3 = await agent.execute_function_call(
            user_id, session_id, user_msg_3, functions, function_implementations
        )
        print(f"Assistant: {response_3}\n")

    finally:
        await agent.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
