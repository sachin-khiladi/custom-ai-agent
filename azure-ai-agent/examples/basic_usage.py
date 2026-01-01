"""
Basic usage example of the Azure AI Agent.
"""
import asyncio
import os
from dotenv import load_dotenv

from src.memory.redis_memory import RedisMemoryStore
from src.memory.cosmos_memory import CosmosMemoryStore
from src.memory.search_memory import AzureSearchMemoryStore
from src.memory.unified_manager import UnifiedMemoryManager
from src.services.azure_openai import AzureOpenAIService
from src.agents.ai_agent import AIAgent
from src.config.settings import load_config


async def main():
    """Basic usage example."""
    # Load environment variables
    load_dotenv()

    # Load configuration
    config = load_config()

    print("Initializing Azure AI Agent...")

    # Initialize Azure OpenAI service
    llm_service = AzureOpenAIService(
        endpoint=config.openai.endpoint,
        api_key=config.openai.api_key,
        api_version=config.openai.api_version,
        deployment_name=config.openai.deployment_name,
        embedding_deployment=config.openai.embedding_deployment
    )

    # Create embedding function
    async def get_embedding(text: str):
        return await llm_service.generate_embedding(text)

    # Initialize memory stores
    redis_store = RedisMemoryStore(
        host=config.redis.host,
        port=config.redis.port,
        password=config.redis.password,
        ssl=config.redis.ssl,
        default_ttl=config.redis.default_ttl
    )

    cosmos_store = CosmosMemoryStore(
        endpoint=config.cosmos.endpoint,
        key=config.cosmos.key,
        database_name=config.cosmos.database_name,
        container_name=config.cosmos.container_name
    )

    search_store = AzureSearchMemoryStore(
        endpoint=config.search.endpoint,
        key=config.search.key,
        index_name=config.search.index_name,
        embedding_dimensions=config.search.embedding_dimensions
    )

    # Initialize unified memory manager
    memory_manager = UnifiedMemoryManager(
        redis_store=redis_store,
        cosmos_store=cosmos_store,
        search_store=search_store,
        embedding_function=get_embedding
    )

    # Initialize AI agent
    agent = AIAgent(
        memory_manager=memory_manager,
        llm_service=llm_service,
        max_context_messages=config.agent.max_context_messages,
        enable_semantic_retrieval=config.agent.enable_semantic_retrieval
    )

    try:
        # Initialize agent
        await agent.initialize()
        print("Agent initialized successfully!\n")

        # User and session IDs
        user_id = "user_123"
        session_id = "session_456"

        # Example conversation
        print("=== Starting Conversation ===\n")

        # First message
        user_msg_1 = "Hi! My name is John and I work in healthcare."
        print(f"User: {user_msg_1}")
        response_1 = await agent.chat(user_id, session_id, user_msg_1)
        print(f"Assistant: {response_1}\n")

        # Second message
        user_msg_2 = "I'm interested in learning about AI applications in medical diagnosis."
        print(f"User: {user_msg_2}")
        response_2 = await agent.chat(user_id, session_id, user_msg_2)
        print(f"Assistant: {response_2}\n")

        # Third message - testing memory
        user_msg_3 = "What's my name again?"
        print(f"User: {user_msg_3}")
        response_3 = await agent.chat(user_id, session_id, user_msg_3)
        print(f"Assistant: {response_3}\n")

        # Add knowledge to the agent
        print("=== Adding Knowledge ===\n")
        knowledge = """
        AI in medical diagnosis has shown promising results:
        - Deep learning models can detect certain cancers with 95%+ accuracy
        - AI assists radiologists in identifying anomalies in medical images
        - Natural language processing helps analyze patient records
        - Predictive models can identify at-risk patients early
        """
        await agent.add_knowledge(user_id, knowledge, {"source": "medical_ai_overview"})
        print("Knowledge added successfully!\n")

        # Query knowledge
        user_msg_4 = "Can you tell me about AI accuracy in cancer detection?"
        print(f"User: {user_msg_4}")
        response_4 = await agent.chat(user_id, session_id, user_msg_4)
        print(f"Assistant: {response_4}\n")

        # Get user stats
        print("=== User Statistics ===\n")
        stats = await agent.get_user_stats(user_id)
        print(f"User ID: {stats['user_id']}")
        print(f"Interaction count: {stats['interaction_count']}")
        print(f"Learned facts: {stats['learned_facts_count']}\n")

        # End session (consolidate memory)
        print("=== Ending Session ===\n")
        await agent.end_session(user_id, session_id)
        print("Session ended and memory consolidated.\n")

        # Start new session - test long-term memory
        new_session_id = "session_789"
        print("=== New Session (Testing Long-term Memory) ===\n")

        user_msg_5 = "Hi again! Do you remember me?"
        print(f"User: {user_msg_5}")
        response_5 = await agent.chat(user_id, new_session_id, user_msg_5)
        print(f"Assistant: {response_5}\n")

    finally:
        # Cleanup
        await agent.cleanup()
        print("Agent cleaned up successfully.")


if __name__ == "__main__":
    asyncio.run(main())
