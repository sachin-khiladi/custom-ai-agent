# Azure AI Agent with Memory Management

A comprehensive AI agent implementation using Azure services for hierarchical memory management. This solution provides working memory, short-term memory, long-term memory, and semantic memory capabilities using Azure Cache for Redis, Azure Cosmos DB, and Azure AI Search.

## Features

- **Multi-layered Memory System**
  - Working Memory (Redis) - Ultra-fast current session context
  - Short-term Memory (Cosmos DB) - Recent conversation history
  - Long-term Memory (Cosmos DB) - Persistent user profiles and facts
  - Semantic Memory (Azure AI Search) - Vector-based knowledge retrieval

- **Azure Services Integration**
  - Azure OpenAI for LLM and embeddings
  - Azure Cache for Redis for working memory
  - Azure Cosmos DB for persistent storage
  - Azure AI Search for semantic search

- **Advanced Capabilities**
  - Multi-turn conversations with context
  - Automatic memory consolidation
  - Function calling support
  - Streaming responses
  - User profile management
  - Knowledge base integration

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         AI Agent Core                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │  Agent       │  │  Memory      │  │  Tool Integration    │  │
│  │  Orchestrator│  │  Manager     │  │  (Function Calling)  │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
└───────────────────────────────┬─────────────────────────────────┘
                                │
┌───────────────────────────────┴─────────────────────────────────┐
│                    Azure Services Layer                          │
│  • Redis (Working Memory)                                        │
│  • Cosmos DB (Short/Long-term Memory)                           │
│  • AI Search (Semantic Memory)                                  │
│  • Azure OpenAI (LLM & Embeddings)                              │
└─────────────────────────────────────────────────────────────────┘
```

See [ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed design.

## Prerequisites

- Python 3.10+
- Azure subscription
- Azure services:
  - Azure Cache for Redis (Premium tier recommended)
  - Azure Cosmos DB (NoSQL API)
  - Azure AI Search (Standard S1+)
  - Azure OpenAI Service

## Installation

1. Clone the repository:
```bash
cd azure-ai-agent
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your Azure credentials
```

## Configuration

### Azure Resources Setup

#### 1. Azure Cache for Redis
```bash
az redis create \
  --name your-redis \
  --resource-group your-rg \
  --location eastus \
  --sku Premium \
  --vm-size P1
```

#### 2. Azure Cosmos DB
```bash
az cosmosdb create \
  --name your-cosmos \
  --resource-group your-rg \
  --locations regionName=eastus

az cosmosdb sql database create \
  --account-name your-cosmos \
  --resource-group your-rg \
  --name agent_memory

az cosmosdb sql container create \
  --account-name your-cosmos \
  --database-name agent_memory \
  --name memories \
  --partition-key-path "/user_id" \
  --throughput 400
```

#### 3. Azure AI Search
```bash
az search service create \
  --name your-search \
  --resource-group your-rg \
  --sku standard \
  --location eastus
```

#### 4. Azure OpenAI
```bash
az cognitiveservices account create \
  --name your-openai \
  --resource-group your-rg \
  --kind OpenAI \
  --sku S0 \
  --location eastus

# Deploy models
az cognitiveservices account deployment create \
  --name your-openai \
  --resource-group your-rg \
  --deployment-name gpt-4 \
  --model-name gpt-4 \
  --model-version "0613" \
  --model-format OpenAI

az cognitiveservices account deployment create \
  --name your-openai \
  --resource-group your-rg \
  --deployment-name text-embedding-ada-002 \
  --model-name text-embedding-ada-002 \
  --model-version "2" \
  --model-format OpenAI
```

### Environment Variables

Edit `.env` file with your Azure resource details:

```env
# Redis
REDIS_HOST=your-redis.redis.cache.windows.net
REDIS_PASSWORD=your-redis-key

# Cosmos DB
COSMOS_ENDPOINT=https://your-cosmos.documents.azure.com:443/
COSMOS_KEY=your-cosmos-key

# Azure AI Search
SEARCH_ENDPOINT=https://your-search.search.windows.net
SEARCH_KEY=your-search-key

# Azure OpenAI
OPENAI_ENDPOINT=https://your-openai.openai.azure.com/
OPENAI_API_KEY=your-openai-key
```

## Usage

### Basic Example

```python
import asyncio
from src.agents.ai_agent import AIAgent
from src.config.settings import load_config

async def main():
    config = load_config()

    # Initialize agent (see examples/basic_usage.py for full code)
    agent = AIAgent(...)
    await agent.initialize()

    # Chat
    response = await agent.chat(
        user_id="user123",
        session_id="session456",
        user_message="Hello! My name is John."
    )
    print(response)

    # Clean up
    await agent.cleanup()

asyncio.run(main())
```

### Examples

Run the included examples:

```bash
# Basic usage
python examples/basic_usage.py

# Streaming responses
python examples/streaming_example.py

# Function calling
python examples/function_calling_example.py
```

## Memory Management

### Memory Hierarchy

1. **Working Memory (Redis)**
   - Current turn context
   - TTL: 1 hour
   - Latency: <1ms

2. **Short-term Memory (Cosmos DB)**
   - Recent conversations
   - TTL: 30 days
   - Latency: <10ms

3. **Long-term Memory (Cosmos DB)**
   - User profiles
   - Learned facts
   - No TTL (persistent)

4. **Semantic Memory (Azure AI Search)**
   - Knowledge base
   - Vector search
   - Hybrid search support

### Memory Consolidation

Memory is automatically consolidated when:
- Session ends (via `agent.end_session()`)
- Periodic background tasks
- Manual trigger

## API Reference

### AIAgent

Main agent class with memory capabilities.

**Methods:**

- `chat(user_id, session_id, user_message)` - Send a message
- `chat_stream(user_id, session_id, user_message)` - Stream responses
- `execute_function_call(...)` - Execute function calling workflow
- `add_knowledge(user_id, content, metadata)` - Add to knowledge base
- `search_knowledge(user_id, query, top_k)` - Search knowledge base
- `get_user_stats(user_id)` - Get user statistics
- `end_session(user_id, session_id)` - End session and consolidate memory

### UnifiedMemoryManager

Orchestrates all memory stores.

**Methods:**

- `add_message(user_id, session_id, message)` - Add message to memory
- `get_context(user_id, session_id, ...)` - Get complete context
- `consolidate_memory(user_id, session_id)` - Consolidate memories
- `clear_session(user_id, session_id)` - Clear session memory
- `delete_user_data(user_id)` - Delete all user data (GDPR)

## Testing

Run tests:

```bash
pytest tests/
```

Run with coverage:

```bash
pytest --cov=src tests/
```

## Cost Optimization

### Estimated Monthly Costs (Development)

- Redis Cache (C1): ~$37/month
- Cosmos DB (400 RU/s): ~$24/month
- AI Search (S1): ~$250/month
- Azure OpenAI: Pay-per-use (~$100-500/month depending on usage)

**Total: ~$400-800/month**

### Cost Saving Tips

1. Use Redis C0 (250MB) for development: ~$16/month
2. Enable Cosmos DB auto-scale
3. Use consumption-based pricing for Azure Functions
4. Cache embeddings to reduce OpenAI calls
5. Implement semantic caching for similar queries

## Production Deployment

### Using Azure Container Apps

```bash
# Build container
docker build -t azure-ai-agent .

# Push to Azure Container Registry
az acr create --name youracr --resource-group your-rg --sku Basic
az acr build --registry youracr --image ai-agent:latest .

# Deploy to Container Apps
az containerapp create \
  --name ai-agent \
  --resource-group your-rg \
  --image youracr.azurecr.io/ai-agent:latest \
  --environment your-env \
  --ingress external \
  --target-port 8000
```

### Using Azure App Service

```bash
az webapp create \
  --name your-webapp \
  --resource-group your-rg \
  --plan your-plan \
  --runtime "PYTHON:3.10"

az webapp config appsettings set \
  --name your-webapp \
  --resource-group your-rg \
  --settings @.env
```

## Security Best Practices

1. **Use Managed Identities** - Avoid hardcoded credentials
2. **Enable Private Endpoints** - Restrict network access
3. **Implement RBAC** - Fine-grained access control
4. **Enable Audit Logging** - Track all operations
5. **Data Encryption** - At rest and in transit
6. **Implement Rate Limiting** - Prevent abuse
7. **GDPR Compliance** - Right to be forgotten

## Monitoring

### Application Insights

```python
from azure.monitor.opentelemetry import configure_azure_monitor

configure_azure_monitor(
    connection_string="your-app-insights-connection-string"
)
```

### Key Metrics to Monitor

- Request latency
- Token usage
- Memory store performance
- Error rates
- Cost per conversation

## Troubleshooting

### Common Issues

**Redis Connection Issues**
- Verify SSL is enabled (port 6380)
- Check firewall rules
- Validate access key

**Cosmos DB Throttling**
- Increase RU/s
- Implement retry logic
- Check partition key distribution

**AI Search Indexing Delays**
- Indexing is asynchronous
- Check indexer status
- Verify index schema

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

MIT License - see LICENSE file for details

## Support

For issues and questions:
- GitHub Issues: [Create an issue](https://github.com/yourusername/azure-ai-agent/issues)
- Documentation: [docs/](docs/)
- Azure Support: [Azure Portal](https://portal.azure.com)

## Roadmap

- [ ] Multi-modal support (images, audio)
- [ ] Agent-to-agent communication
- [ ] Advanced RAG strategies
- [ ] Model fine-tuning integration
- [ ] Real-time collaboration features
- [ ] Enhanced analytics dashboard

## Acknowledgments

- Azure SDK teams
- OpenAI for the API
- Community contributors
