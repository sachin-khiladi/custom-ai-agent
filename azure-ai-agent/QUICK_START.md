# Quick Start Guide

Get your Azure AI Agent up and running in 15 minutes.

## Prerequisites

- Python 3.10+
- Azure subscription
- 15 minutes of setup time

## Step 1: Clone and Install (2 minutes)

```bash
cd azure-ai-agent
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Step 2: Set Up Azure Resources (8 minutes)

### Option A: Automated Setup (Recommended)

```bash
# Login to Azure
az login

# Set variables
RESOURCE_GROUP="ai-agent-rg"
LOCATION="eastus"
UNIQUE_NAME="aiagent$(date +%s)"

# Create resource group
az group create --name $RESOURCE_GROUP --location $LOCATION

# Create all resources (this will take a few minutes)
./scripts/setup_azure.sh $RESOURCE_GROUP $LOCATION $UNIQUE_NAME
```

### Option B: Manual Setup

#### 1. Redis Cache (2 minutes)
```bash
az redis create \
  --name ${UNIQUE_NAME}-redis \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --sku Basic \
  --vm-size C0
```

#### 2. Cosmos DB (2 minutes)
```bash
az cosmosdb create \
  --name ${UNIQUE_NAME}-cosmos \
  --resource-group $RESOURCE_GROUP \
  --locations regionName=$LOCATION \
  --capabilities EnableServerless

az cosmosdb sql database create \
  --account-name ${UNIQUE_NAME}-cosmos \
  --name agent_memory

az cosmosdb sql container create \
  --account-name ${UNIQUE_NAME}-cosmos \
  --database-name agent_memory \
  --name memories \
  --partition-key-path "/user_id"
```

#### 3. AI Search (2 minutes)
```bash
az search service create \
  --name ${UNIQUE_NAME}-search \
  --resource-group $RESOURCE_GROUP \
  --sku basic \
  --location $LOCATION
```

#### 4. OpenAI (2 minutes)
```bash
az cognitiveservices account create \
  --name ${UNIQUE_NAME}-openai \
  --resource-group $RESOURCE_GROUP \
  --kind OpenAI \
  --sku S0 \
  --location eastus

# Deploy models
az cognitiveservices account deployment create \
  --name ${UNIQUE_NAME}-openai \
  --resource-group $RESOURCE_GROUP \
  --deployment-name gpt-4 \
  --model-name gpt-4 \
  --model-version "0613" \
  --model-format OpenAI

az cognitiveservices account deployment create \
  --name ${UNIQUE_NAME}-openai \
  --resource-group $RESOURCE_GROUP \
  --deployment-name text-embedding-ada-002 \
  --model-name text-embedding-ada-002 \
  --model-version "2" \
  --model-format OpenAI
```

## Step 3: Configure Environment (2 minutes)

```bash
# Copy example env file
cp .env.example .env

# Get Redis connection details
REDIS_HOST=$(az redis show --name ${UNIQUE_NAME}-redis --resource-group $RESOURCE_GROUP --query hostName -o tsv)
REDIS_KEY=$(az redis list-keys --name ${UNIQUE_NAME}-redis --resource-group $RESOURCE_GROUP --query primaryKey -o tsv)

# Get Cosmos DB connection details
COSMOS_ENDPOINT=$(az cosmosdb show --name ${UNIQUE_NAME}-cosmos --resource-group $RESOURCE_GROUP --query documentEndpoint -o tsv)
COSMOS_KEY=$(az cosmosdb keys list --name ${UNIQUE_NAME}-cosmos --resource-group $RESOURCE_GROUP --query primaryMasterKey -o tsv)

# Get AI Search connection details
SEARCH_ENDPOINT="https://$(az search service show --name ${UNIQUE_NAME}-search --resource-group $RESOURCE_GROUP --query name -o tsv).search.windows.net"
SEARCH_KEY=$(az search admin-key show --service-name ${UNIQUE_NAME}-search --resource-group $RESOURCE_GROUP --query primaryKey -o tsv)

# Get OpenAI connection details
OPENAI_ENDPOINT=$(az cognitiveservices account show --name ${UNIQUE_NAME}-openai --resource-group $RESOURCE_GROUP --query properties.endpoint -o tsv)
OPENAI_KEY=$(az cognitiveservices account keys list --name ${UNIQUE_NAME}-openai --resource-group $RESOURCE_GROUP --query key1 -o tsv)

# Update .env file
cat > .env << EOF
REDIS_HOST=$REDIS_HOST
REDIS_PASSWORD=$REDIS_KEY
COSMOS_ENDPOINT=$COSMOS_ENDPOINT
COSMOS_KEY=$COSMOS_KEY
SEARCH_ENDPOINT=$SEARCH_ENDPOINT
SEARCH_KEY=$SEARCH_KEY
OPENAI_ENDPOINT=$OPENAI_ENDPOINT
OPENAI_API_KEY=$OPENAI_KEY
EOF
```

## Step 4: Run Your First Agent (3 minutes)

```bash
# Run the basic example
python examples/basic_usage.py
```

Expected output:
```
Initializing Azure AI Agent...
Agent initialized successfully!

=== Starting Conversation ===

User: Hi! My name is John and I work in healthcare.
Assistant: Hello John! It's nice to meet you. I understand you work in healthcare...

User: I'm interested in learning about AI applications in medical diagnosis.
Assistant: That's a fascinating area! AI has been making significant strides...

User: What's my name again?
Assistant: Your name is John...

=== User Statistics ===
User ID: user_123
Interaction count: 6
Learned facts: 2

Session ended and memory consolidated.
```

## Step 5: Test Memory Capabilities

### Test Working Memory
```python
# First session
await agent.chat(user_id, session_id, "My favorite color is blue")
# Agent stores in working memory (Redis)

# Same session - agent remembers
await agent.chat(user_id, session_id, "What's my favorite color?")
# Returns: "Your favorite color is blue"
```

### Test Long-term Memory
```python
# End session - consolidates to Cosmos DB
await agent.end_session(user_id, session_id)

# New session - different session_id
await agent.chat(user_id, new_session_id, "Do you remember my favorite color?")
# Returns: "Based on our previous conversations, your favorite color is blue"
```

### Test Semantic Search
```python
# Add knowledge
await agent.add_knowledge(
    user_id,
    "Python is a programming language known for its simplicity",
    metadata={"topic": "programming"}
)

# Query with different wording
results = await agent.search_knowledge(user_id, "easy programming languages")
# Returns semantically similar content
```

## Common Use Cases

### 1. Customer Support Agent
```python
agent = AIAgent(
    memory_manager=memory_manager,
    llm_service=llm_service,
    system_prompt="""You are a helpful customer support agent.
    Remember customer preferences and previous issues.
    Be empathetic and solution-oriented."""
)
```

### 2. Personal Assistant
```python
agent = AIAgent(
    memory_manager=memory_manager,
    llm_service=llm_service,
    system_prompt="""You are a personal AI assistant.
    Learn user preferences and habits.
    Proactively suggest helpful actions.""",
    enable_semantic_retrieval=True
)
```

### 3. Educational Tutor
```python
agent = AIAgent(
    memory_manager=memory_manager,
    llm_service=llm_service,
    system_prompt="""You are an educational tutor.
    Track student progress and learning patterns.
    Adapt explanations based on comprehension."""
)
```

## Monitoring Your Agent

### Check Memory Usage
```bash
# Redis
az redis show --name ${UNIQUE_NAME}-redis --resource-group $RESOURCE_GROUP

# Cosmos DB
az cosmosdb show --name ${UNIQUE_NAME}-cosmos --resource-group $RESOURCE_GROUP

# AI Search
az search service show --name ${UNIQUE_NAME}-search --resource-group $RESOURCE_GROUP
```

### View Costs
```bash
# Get cost analysis
az costmanagement query \
  --type Usage \
  --dataset-filter "ResourceGroup eq '$RESOURCE_GROUP'" \
  --timeframe MonthToDate
```

## Next Steps

1. **Customize Your Agent**
   - Modify system prompts in [src/agents/ai_agent.py](src/agents/ai_agent.py)
   - Add custom functions for tool calling
   - Implement domain-specific logic

2. **Add More Features**
   - Multi-modal support (images, audio)
   - Real-time streaming
   - Advanced RAG strategies
   - Function calling

3. **Deploy to Production**
   - Follow [DEPLOYMENT.md](docs/DEPLOYMENT.md)
   - Set up CI/CD pipelines
   - Configure monitoring and alerts

4. **Optimize Costs**
   - Monitor usage patterns
   - Implement caching strategies
   - Right-size resources
   - Use auto-scaling

## Troubleshooting

### Issue: Agent initialization fails
```bash
# Check Azure resources are running
az redis show --name ${UNIQUE_NAME}-redis --resource-group $RESOURCE_GROUP
az cosmosdb show --name ${UNIQUE_NAME}-cosmos --resource-group $RESOURCE_GROUP

# Verify .env file is loaded
python -c "from dotenv import load_dotenv; load_dotenv(); import os; print(os.getenv('REDIS_HOST'))"
```

### Issue: Connection timeout
```bash
# Check firewall rules
az redis firewall-rules list --name ${UNIQUE_NAME}-redis --resource-group $RESOURCE_GROUP

# Test connectivity
python -c "import redis; r = redis.Redis(host='$REDIS_HOST', port=6380, password='$REDIS_KEY', ssl=True); print(r.ping())"
```

### Issue: High costs
```bash
# Check which service is expensive
az costmanagement query \
  --type Usage \
  --dataset-aggregation "{'totalCost': {'name': 'PreTaxCost', 'function': 'Sum'}}" \
  --dataset-grouping name=ResourceId type=Dimension

# Scale down if needed
az redis update --name ${UNIQUE_NAME}-redis --resource-group $RESOURCE_GROUP --sku Basic --vm-size C0
```

## Clean Up Resources

When you're done testing:

```bash
# Delete everything
az group delete --name $RESOURCE_GROUP --yes --no-wait

# Or delete individual resources
az redis delete --name ${UNIQUE_NAME}-redis --resource-group $RESOURCE_GROUP --yes
az cosmosdb delete --name ${UNIQUE_NAME}-cosmos --resource-group $RESOURCE_GROUP --yes
az search service delete --name ${UNIQUE_NAME}-search --resource-group $RESOURCE_GROUP --yes
az cognitiveservices account delete --name ${UNIQUE_NAME}-openai --resource-group $RESOURCE_GROUP
```

## Getting Help

- Check [README.md](README.md) for detailed documentation
- Review [ARCHITECTURE.md](docs/ARCHITECTURE.md) for design details
- See [examples/](examples/) for more code samples
- Open an issue on GitHub for bugs or questions

## Estimated Costs

**Development (with basic tiers):**
- ~$15-30/day if running continuously
- ~$2-5/day if only used for testing (1-2 hours/day)

**Production (with standard tiers):**
- ~$30-60/day depending on usage
- Can scale down during off-hours

**Tips to reduce costs:**
1. Delete resources when not in use
2. Use serverless Cosmos DB for development
3. Start with smaller Redis cache
4. Monitor and optimize OpenAI token usage
5. Implement request caching

Ready to build amazing AI agents! 🚀
