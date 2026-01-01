"""
Configuration settings for Azure AI Agent.
"""
import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class RedisConfig:
    """Redis configuration."""
    host: str
    port: int = 6380
    password: Optional[str] = None
    ssl: bool = True
    db: int = 0
    default_ttl: int = 3600

    @classmethod
    def from_env(cls) -> 'RedisConfig':
        """Load from environment variables."""
        return cls(
            host=os.getenv('REDIS_HOST', 'your-redis.redis.cache.windows.net'),
            port=int(os.getenv('REDIS_PORT', '6380')),
            password=os.getenv('REDIS_PASSWORD'),
            ssl=os.getenv('REDIS_SSL', 'true').lower() == 'true',
            db=int(os.getenv('REDIS_DB', '0')),
            default_ttl=int(os.getenv('REDIS_DEFAULT_TTL', '3600'))
        )


@dataclass
class CosmosDBConfig:
    """Cosmos DB configuration."""
    endpoint: str
    key: str
    database_name: str = 'agent_memory'
    container_name: str = 'memories'
    partition_key: str = '/user_id'

    @classmethod
    def from_env(cls) -> 'CosmosDBConfig':
        """Load from environment variables."""
        return cls(
            endpoint=os.getenv('COSMOS_ENDPOINT', 'https://your-cosmos.documents.azure.com:443/'),
            key=os.getenv('COSMOS_KEY', ''),
            database_name=os.getenv('COSMOS_DATABASE', 'agent_memory'),
            container_name=os.getenv('COSMOS_CONTAINER', 'memories'),
            partition_key=os.getenv('COSMOS_PARTITION_KEY', '/user_id')
        )


@dataclass
class AzureSearchConfig:
    """Azure AI Search configuration."""
    endpoint: str
    key: str
    index_name: str = 'agent-semantic-memory'
    embedding_dimensions: int = 1536

    @classmethod
    def from_env(cls) -> 'AzureSearchConfig':
        """Load from environment variables."""
        return cls(
            endpoint=os.getenv('SEARCH_ENDPOINT', 'https://your-search.search.windows.net'),
            key=os.getenv('SEARCH_KEY', ''),
            index_name=os.getenv('SEARCH_INDEX', 'agent-semantic-memory'),
            embedding_dimensions=int(os.getenv('EMBEDDING_DIMENSIONS', '1536'))
        )


@dataclass
class AzureOpenAIConfig:
    """Azure OpenAI configuration."""
    endpoint: str
    api_key: str
    api_version: str = '2024-02-15-preview'
    deployment_name: str = 'gpt-4'
    embedding_deployment: str = 'text-embedding-ada-002'

    @classmethod
    def from_env(cls) -> 'AzureOpenAIConfig':
        """Load from environment variables."""
        return cls(
            endpoint=os.getenv('OPENAI_ENDPOINT', 'https://your-openai.openai.azure.com/'),
            api_key=os.getenv('OPENAI_API_KEY', ''),
            api_version=os.getenv('OPENAI_API_VERSION', '2024-02-15-preview'),
            deployment_name=os.getenv('OPENAI_DEPLOYMENT', 'gpt-4'),
            embedding_deployment=os.getenv('OPENAI_EMBEDDING_DEPLOYMENT', 'text-embedding-ada-002')
        )


@dataclass
class AgentConfig:
    """Agent configuration."""
    max_context_messages: int = 10
    enable_semantic_retrieval: bool = True
    system_prompt: Optional[str] = None
    session_timeout: int = 3600  # 1 hour
    auto_consolidate: bool = True

    @classmethod
    def from_env(cls) -> 'AgentConfig':
        """Load from environment variables."""
        return cls(
            max_context_messages=int(os.getenv('AGENT_MAX_CONTEXT', '10')),
            enable_semantic_retrieval=os.getenv('AGENT_SEMANTIC_RETRIEVAL', 'true').lower() == 'true',
            system_prompt=os.getenv('AGENT_SYSTEM_PROMPT'),
            session_timeout=int(os.getenv('AGENT_SESSION_TIMEOUT', '3600')),
            auto_consolidate=os.getenv('AGENT_AUTO_CONSOLIDATE', 'true').lower() == 'true'
        )


@dataclass
class AppConfig:
    """Application configuration."""
    redis: RedisConfig
    cosmos: CosmosDBConfig
    search: AzureSearchConfig
    openai: AzureOpenAIConfig
    agent: AgentConfig
    log_level: str = 'INFO'
    environment: str = 'development'

    @classmethod
    def from_env(cls) -> 'AppConfig':
        """Load complete configuration from environment variables."""
        return cls(
            redis=RedisConfig.from_env(),
            cosmos=CosmosDBConfig.from_env(),
            search=AzureSearchConfig.from_env(),
            openai=AzureOpenAIConfig.from_env(),
            agent=AgentConfig.from_env(),
            log_level=os.getenv('LOG_LEVEL', 'INFO'),
            environment=os.getenv('ENVIRONMENT', 'development')
        )


def load_config() -> AppConfig:
    """
    Load application configuration.

    Returns:
        AppConfig instance
    """
    return AppConfig.from_env()
