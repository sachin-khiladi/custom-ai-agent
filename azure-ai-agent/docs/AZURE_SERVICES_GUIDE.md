# Azure Services Guide for AI Agent

This document provides detailed information about each Azure service used in the AI Agent implementation.

## Overview

The AI Agent uses the following Azure services:

| Service | Purpose | Tier | Estimated Cost/Month |
|---------|---------|------|---------------------|
| Azure Cache for Redis | Working Memory | Premium P1 | $200-400 |
| Azure Cosmos DB | Short/Long-term Memory | Serverless/Provisioned | $25-100 |
| Azure AI Search | Semantic Search | Standard S1 | $250 |
| Azure OpenAI | LLM & Embeddings | Pay-per-use | $100-1000 |
| Azure Container Apps | Hosting | Consumption | $50-200 |

**Total Estimated: $625-1950/month** (varies by usage)

## 1. Azure Cache for Redis

### Purpose
Ultra-fast in-memory storage for working memory and session state.

### Why Redis?
- **Sub-millisecond latency**: Critical for real-time chat
- **Data structures**: Supports complex types (hashes, lists, sets)
- **TTL support**: Automatic expiration of old data
- **Pub/Sub**: Real-time messaging capabilities

### Configuration

#### Development
```bash
az redis create \
  --name myagent-redis-dev \
  --resource-group ai-agent-rg \
  --location eastus \
  --sku Basic \
  --vm-size C0  # 250MB
```
**Cost: ~$16/month**

#### Production
```bash
az redis create \
  --name myagent-redis-prod \
  --resource-group ai-agent-rg \
  --location eastus \
  --sku Premium \
  --vm-size P1 \  # 6GB
  --enable-non-ssl-port false \
  --minimum-tls-version 1.2
```
**Cost: ~$200/month**

### Features Used

1. **Working Memory Storage**
   - Current conversation context
   - Session state
   - Temporary calculations

2. **Rate Limiting**
   - Token bucket implementation
   - Per-user rate limits

3. **Caching**
   - Embedding cache
   - API response cache

### Best Practices

- Enable persistence (RDB + AOF) in production
- Use SSL/TLS connections
- Implement connection pooling
- Monitor memory usage
- Set appropriate TTLs

### Monitoring

Key metrics:
- Cache hits/misses ratio
- Memory usage
- Connection count
- Operations per second

## 2. Azure Cosmos DB

### Purpose
Globally distributed, multi-model database for persistent memory storage.

### Why Cosmos DB?
- **Global distribution**: Multi-region replication
- **Low latency**: <10ms at 99th percentile
- **Automatic indexing**: No manual index management
- **Change feed**: Real-time change notifications
- **TTL support**: Automatic data expiration

### Configuration

#### Development (Serverless)
```bash
az cosmosdb create \
  --name myagent-cosmos-dev \
  --resource-group ai-agent-rg \
  --locations regionName=eastus \
  --capabilities EnableServerless
```
**Cost: Pay-per-request (~$25/month light usage)**

#### Production (Provisioned)
```bash
az cosmosdb create \
  --name myagent-cosmos-prod \
  --resource-group ai-agent-rg \
  --locations regionName=eastus regionName=westus \
  --enable-automatic-failover true \
  --default-consistency-level Session

az cosmosdb sql database create \
  --account-name myagent-cosmos-prod \
  --name agent_memory

az cosmosdb sql container create \
  --account-name myagent-cosmos-prod \
  --database-name agent_memory \
  --name memories \
  --partition-key-path "/user_id" \
  --throughput 1000 \
  --ttl -1  # Enable TTL
```
**Cost: 1000 RU/s = ~$58/month**

### Data Models

#### Conversation Messages
```json
{
  "id": "msg_abc123",
  "user_id": "user_123",
  "session_id": "session_456",
  "content": {
    "role": "user",
    "content": "Hello!",
    "metadata": {}
  },
  "timestamp": "2025-12-26T10:00:00Z",
  "memory_type": "conversation",
  "ttl": 2592000  // 30 days
}
```

#### User Profile
```json
{
  "id": "profile_user_123",
  "user_id": "user_123",
  "content": {
    "name": "John Doe",
    "preferences": {
      "language": "en",
      "tone": "professional"
    },
    "interaction_count": 150,
    "first_seen": "2025-01-01T00:00:00Z",
    "last_seen": "2025-12-26T10:00:00Z"
  },
  "memory_type": "user_profile"
}
```

#### Learned Facts
```json
{
  "id": "fact_xyz789",
  "user_id": "user_123",
  "content": {
    "fact": "User prefers concise responses",
    "confidence": 0.95,
    "learned_at": "2025-12-20T15:30:00Z"
  },
  "memory_type": "learned_fact"
}
```

### Partitioning Strategy

**Partition Key: `/user_id`**

Benefits:
- All user data co-located
- Efficient queries per user
- Horizontal scaling

Considerations:
- Max 20GB per partition
- Monitor hot partitions

### Best Practices

1. **Optimize RU/s**
   - Start with auto-scale
   - Monitor and adjust based on usage
   - Use bulk operations for batch writes

2. **Indexing**
   - Exclude unnecessary paths
   - Use composite indexes for common queries
   - Enable automatic indexing

3. **Consistency Levels**
   - Session: Best for most scenarios
   - Strong: For critical data
   - Eventual: For read-heavy workloads

4. **TTL Usage**
   - Set TTL on conversation messages (30 days)
   - No TTL on user profiles (persistent)
   - Custom TTL per document type

## 3. Azure AI Search

### Purpose
Full-text and vector search for semantic memory retrieval.

### Why Azure AI Search?
- **Vector search**: Semantic similarity matching
- **Hybrid search**: Combines keyword + semantic
- **AI-powered ranking**: Machine learning-based relevance
- **Integrated embeddings**: Built-in vectorization
- **Scalable**: Handle millions of documents

### Configuration

#### Development
```bash
az search service create \
  --name myagent-search-dev \
  --resource-group ai-agent-rg \
  --sku basic \
  --location eastus
```
**Cost: ~$75/month**

#### Production
```bash
az search service create \
  --name myagent-search-prod \
  --resource-group ai-agent-rg \
  --sku standard \
  --location eastus \
  --partition-count 1 \
  --replica-count 2
```
**Cost: ~$250/month**

### Index Schema

```json
{
  "name": "agent-semantic-memory",
  "fields": [
    {
      "name": "id",
      "type": "Edm.String",
      "key": true
    },
    {
      "name": "user_id",
      "type": "Edm.String",
      "filterable": true
    },
    {
      "name": "content",
      "type": "Edm.String",
      "searchable": true,
      "analyzer": "en.microsoft"
    },
    {
      "name": "content_vector",
      "type": "Collection(Edm.Single)",
      "searchable": true,
      "dimensions": 1536,
      "vectorSearchProfile": "vector-profile"
    },
    {
      "name": "timestamp",
      "type": "Edm.DateTimeOffset",
      "sortable": true,
      "filterable": true
    }
  ],
  "vectorSearch": {
    "algorithms": [
      {
        "name": "hnsw-algorithm",
        "kind": "hnsw",
        "hnswParameters": {
          "m": 4,
          "efConstruction": 400,
          "efSearch": 500,
          "metric": "cosine"
        }
      }
    ],
    "profiles": [
      {
        "name": "vector-profile",
        "algorithm": "hnsw-algorithm"
      }
    ]
  }
}
```

### Search Capabilities

1. **Vector Search**
   - Semantic similarity matching
   - k-NN search
   - Cosine similarity

2. **Hybrid Search**
   - Combines keyword + vector
   - Best of both worlds
   - Reciprocal Rank Fusion (RRF)

3. **Semantic Ranking**
   - AI-powered re-ranking
   - Caption extraction
   - Answer extraction

### Best Practices

1. **Indexing Strategy**
   - Batch index updates
   - Use merge for updates
   - Monitor indexing latency

2. **Query Optimization**
   - Use filters to reduce search space
   - Appropriate top_k values
   - Cache common queries

3. **Vector Search**
   - Generate embeddings offline when possible
   - Use appropriate vector dimensions
   - Tune HNSW parameters

## 4. Azure OpenAI Service

### Purpose
Large Language Model for reasoning, generation, and embeddings.

### Why Azure OpenAI?
- **Enterprise-grade**: SLA, compliance, security
- **Private deployment**: Data stays in your tenant
- **Multiple models**: GPT-4, GPT-3.5, embeddings
- **Function calling**: Tool integration
- **Content filtering**: Built-in safety

### Configuration

```bash
# Create Azure OpenAI resource
az cognitiveservices account create \
  --name myagent-openai \
  --resource-group ai-agent-rg \
  --kind OpenAI \
  --sku S0 \
  --location eastus

# Deploy GPT-4
az cognitiveservices account deployment create \
  --name myagent-openai \
  --resource-group ai-agent-rg \
  --deployment-name gpt-4 \
  --model-name gpt-4 \
  --model-version "0613" \
  --model-format OpenAI \
  --sku-name "Standard" \
  --capacity 10  # 10K TPM

# Deploy embeddings model
az cognitiveservices account deployment create \
  --name myagent-openai \
  --resource-group ai-agent-rg \
  --deployment-name text-embedding-ada-002 \
  --model-name text-embedding-ada-002 \
  --model-version "2" \
  --model-format OpenAI \
  --sku-name "Standard" \
  --capacity 10
```

### Pricing

**GPT-4** (Tokens per 1K)
- Input: $0.03
- Output: $0.06

**GPT-3.5-Turbo** (Tokens per 1K)
- Input: $0.0015
- Output: $0.002

**Text-Embedding-Ada-002** (Tokens per 1K)
- $0.0001

**Example Monthly Cost**:
- 1M tokens/day GPT-4: ~$1,500/month
- 1M tokens/day GPT-3.5: ~$75/month
- 10M embeddings/month: ~$10/month

### Usage Optimization

1. **Token Management**
   - Truncate long contexts
   - Remove redundant information
   - Use appropriate max_tokens

2. **Caching**
   - Cache embeddings
   - Semantic cache for similar queries
   - Response caching

3. **Model Selection**
   - GPT-4: Complex reasoning
   - GPT-3.5: Simple tasks, high volume
   - Use function calling efficiently

4. **Rate Limiting**
   - Implement backoff strategies
   - Queue requests
   - Monitor TPM (tokens per minute)

## 5. Azure Container Apps

### Purpose
Serverless container hosting for the AI agent.

### Why Container Apps?
- **Serverless**: Auto-scale to zero
- **Cost-effective**: Pay per use
- **Easy deployment**: Simple container deployment
- **Built-in features**: HTTPS, load balancing, secrets

### Configuration

```bash
# Create environment
az containerapp env create \
  --name ai-agent-env \
  --resource-group ai-agent-rg \
  --location eastus

# Deploy app
az containerapp create \
  --name ai-agent-app \
  --resource-group ai-agent-rg \
  --environment ai-agent-env \
  --image myacr.azurecr.io/ai-agent:latest \
  --target-port 8000 \
  --ingress external \
  --min-replicas 0 \
  --max-replicas 10 \
  --cpu 1.0 \
  --memory 2.0Gi \
  --scale-rule-name http-rule \
  --scale-rule-type http \
  --scale-rule-http-concurrency 100
```

### Pricing

- **Consumption**: $0.000012/vCPU-second + $0.000001/GiB-second
- **Reserved**: Fixed monthly cost for reserved capacity

**Example**:
- 1 vCPU, 2 GiB, 10% utilization, 730 hours/month
- ~$50-100/month

### Best Practices

1. **Scaling**
   - Set appropriate min/max replicas
   - Use HTTP concurrency rules
   - Monitor cold start times

2. **Resources**
   - Right-size CPU/memory
   - Use spot instances for non-critical
   - Enable request buffering

3. **Networking**
   - Use private endpoints
   - VNet integration
   - Custom domains

## Cost Summary

### Development Environment
| Service | Tier | Monthly Cost |
|---------|------|-------------|
| Redis | Basic C0 | $16 |
| Cosmos DB | Serverless | $25 |
| AI Search | Basic | $75 |
| OpenAI | Pay-per-use | $50 |
| Container Apps | Consumption | $30 |
| **Total** | | **~$196** |

### Production Environment
| Service | Tier | Monthly Cost |
|---------|------|-------------|
| Redis | Premium P1 | $200 |
| Cosmos DB | 1000 RU/s | $58 |
| AI Search | Standard | $250 |
| OpenAI | Pay-per-use | $500 |
| Container Apps | Consumption | $100 |
| **Total** | | **~$1,108** |

## Monitoring All Services

### Azure Monitor

```bash
# Create Log Analytics workspace
az monitor log-analytics workspace create \
  --resource-group ai-agent-rg \
  --workspace-name ai-agent-logs

# Create Application Insights
az monitor app-insights component create \
  --app ai-agent-insights \
  --location eastus \
  --resource-group ai-agent-rg \
  --workspace ai-agent-logs
```

### Key Metrics to Monitor

1. **Redis**
   - Cache hit rate
   - Memory usage
   - Connected clients

2. **Cosmos DB**
   - RU/s consumption
   - Throttling events
   - Latency

3. **AI Search**
   - Query latency
   - Index size
   - QPS (queries per second)

4. **OpenAI**
   - Token usage
   - Latency
   - Error rate

5. **Container Apps**
   - Request count
   - Response time
   - Replica count

## Support and Resources

- Azure Documentation: https://docs.microsoft.com/azure/
- Azure Architecture Center: https://docs.microsoft.com/azure/architecture/
- Azure Pricing Calculator: https://azure.microsoft.com/pricing/calculator/
- Azure Status: https://status.azure.com/
