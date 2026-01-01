# Deployment Guide

This guide covers deploying the Azure AI Agent to various Azure hosting options.

## Table of Contents

1. [Azure Container Apps](#azure-container-apps)
2. [Azure App Service](#azure-app-service)
3. [Azure Functions](#azure-functions)
4. [Azure Kubernetes Service](#azure-kubernetes-service)
5. [CI/CD Setup](#cicd-setup)

## Prerequisites

- Azure CLI installed and configured
- Docker installed (for container deployments)
- Azure subscription with appropriate permissions

## Azure Container Apps

Azure Container Apps is the recommended deployment option for serverless container hosting.

### Benefits

- Automatic scaling (0 to N)
- Pay only for what you use
- Built-in load balancing
- HTTPS ingress
- Easy integration with Azure services

### Deployment Steps

1. **Create Azure Container Registry (ACR)**

```bash
# Set variables
RESOURCE_GROUP="ai-agent-rg"
LOCATION="eastus"
ACR_NAME="aiagentacr"
APP_NAME="ai-agent-app"

# Create resource group
az group create --name $RESOURCE_GROUP --location $LOCATION

# Create ACR
az acr create \
  --resource-group $RESOURCE_GROUP \
  --name $ACR_NAME \
  --sku Basic \
  --location $LOCATION
```

2. **Build and Push Docker Image**

```bash
# Login to ACR
az acr login --name $ACR_NAME

# Build and push image
az acr build \
  --registry $ACR_NAME \
  --image ai-agent:latest \
  --file Dockerfile \
  .
```

3. **Create Container Apps Environment**

```bash
ENVIRONMENT_NAME="ai-agent-env"

az containerapp env create \
  --name $ENVIRONMENT_NAME \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION
```

4. **Deploy Container App**

```bash
# Get ACR credentials
ACR_USERNAME=$(az acr credential show --name $ACR_NAME --query username -o tsv)
ACR_PASSWORD=$(az acr credential show --name $ACR_NAME --query passwords[0].value -o tsv)

# Create container app
az containerapp create \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --environment $ENVIRONMENT_NAME \
  --image ${ACR_NAME}.azurecr.io/ai-agent:latest \
  --registry-server ${ACR_NAME}.azurecr.io \
  --registry-username $ACR_USERNAME \
  --registry-password $ACR_PASSWORD \
  --target-port 8000 \
  --ingress external \
  --min-replicas 0 \
  --max-replicas 10 \
  --cpu 1.0 \
  --memory 2.0Gi \
  --env-vars \
    REDIS_HOST=secretref:redis-host \
    REDIS_PASSWORD=secretref:redis-password \
    COSMOS_ENDPOINT=secretref:cosmos-endpoint \
    COSMOS_KEY=secretref:cosmos-key \
    SEARCH_ENDPOINT=secretref:search-endpoint \
    SEARCH_KEY=secretref:search-key \
    OPENAI_ENDPOINT=secretref:openai-endpoint \
    OPENAI_API_KEY=secretref:openai-key
```

5. **Add Secrets**

```bash
# Add secrets for sensitive configuration
az containerapp secret set \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --secrets \
    redis-host="your-redis.redis.cache.windows.net" \
    redis-password="your-redis-key" \
    cosmos-endpoint="https://your-cosmos.documents.azure.com:443/" \
    cosmos-key="your-cosmos-key" \
    search-endpoint="https://your-search.search.windows.net" \
    search-key="your-search-key" \
    openai-endpoint="https://your-openai.openai.azure.com/" \
    openai-key="your-openai-key"
```

6. **Enable Managed Identity** (Recommended)

```bash
# Enable system-assigned managed identity
az containerapp identity assign \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --system-assigned

# Get principal ID
PRINCIPAL_ID=$(az containerapp identity show \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --query principalId -o tsv)

# Grant access to Azure resources
# Cosmos DB
az cosmosdb sql role assignment create \
  --account-name your-cosmos \
  --resource-group $RESOURCE_GROUP \
  --role-definition-name "Cosmos DB Built-in Data Contributor" \
  --principal-id $PRINCIPAL_ID \
  --scope "/subscriptions/{subscription-id}/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.DocumentDB/databaseAccounts/your-cosmos"

# Similar for other Azure resources...
```

## Azure App Service

Traditional PaaS option for web applications.

### Deployment Steps

1. **Create App Service Plan**

```bash
APP_SERVICE_PLAN="ai-agent-plan"

az appservice plan create \
  --name $APP_SERVICE_PLAN \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --sku B1 \
  --is-linux
```

2. **Create Web App**

```bash
WEBAPP_NAME="ai-agent-webapp"

az webapp create \
  --name $WEBAPP_NAME \
  --resource-group $RESOURCE_GROUP \
  --plan $APP_SERVICE_PLAN \
  --runtime "PYTHON:3.10"
```

3. **Configure Application Settings**

```bash
az webapp config appsettings set \
  --name $WEBAPP_NAME \
  --resource-group $RESOURCE_GROUP \
  --settings \
    REDIS_HOST="your-redis.redis.cache.windows.net" \
    REDIS_PASSWORD="your-redis-key" \
    COSMOS_ENDPOINT="https://your-cosmos.documents.azure.com:443/" \
    COSMOS_KEY="your-cosmos-key" \
    SEARCH_ENDPOINT="https://your-search.search.windows.net" \
    SEARCH_KEY="your-search-key" \
    OPENAI_ENDPOINT="https://your-openai.openai.azure.com/" \
    OPENAI_API_KEY="your-openai-key"
```

4. **Deploy Code**

```bash
# Using ZIP deployment
zip -r app.zip src/ requirements.txt

az webapp deployment source config-zip \
  --name $WEBAPP_NAME \
  --resource-group $RESOURCE_GROUP \
  --src app.zip
```

## Azure Functions

For event-driven serverless execution.

### Project Structure

```
azure-functions/
├── function_app.py
├── host.json
├── requirements.txt
└── chat/
    ├── __init__.py
    └── function.json
```

### Example Function

```python
# function_app.py
import azure.functions as func
import logging
import json
from src.agents.ai_agent import AIAgent
from src.config.settings import load_config

app = func.FunctionApp()

@app.route(route="chat", methods=["POST"])
async def chat_endpoint(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('Chat function triggered')

    try:
        req_body = req.get_json()
        user_id = req_body.get('user_id')
        session_id = req_body.get('session_id')
        message = req_body.get('message')

        # Initialize agent (consider caching)
        config = load_config()
        agent = AIAgent(...)  # Initialize with config

        # Process message
        response = await agent.chat(user_id, session_id, message)

        return func.HttpResponse(
            json.dumps({'response': response}),
            mimetype="application/json",
            status_code=200
        )

    except Exception as e:
        logging.error(f"Error: {str(e)}")
        return func.HttpResponse(
            json.dumps({'error': str(e)}),
            mimetype="application/json",
            status_code=500
        )
```

### Deployment

```bash
# Create Function App
FUNCTION_APP_NAME="ai-agent-func"

az functionapp create \
  --name $FUNCTION_APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --consumption-plan-location $LOCATION \
  --runtime python \
  --runtime-version 3.10 \
  --functions-version 4 \
  --storage-account aiagentstorageacct

# Deploy
func azure functionapp publish $FUNCTION_APP_NAME
```

## Azure Kubernetes Service (AKS)

For advanced orchestration needs.

### Kubernetes Manifests

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ai-agent
spec:
  replicas: 3
  selector:
    matchLabels:
      app: ai-agent
  template:
    metadata:
      labels:
        app: ai-agent
    spec:
      containers:
      - name: ai-agent
        image: aiagentacr.azurecr.io/ai-agent:latest
        ports:
        - containerPort: 8000
        env:
        - name: REDIS_HOST
          valueFrom:
            secretKeyRef:
              name: ai-agent-secrets
              key: redis-host
        # ... other env vars
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
---
apiVersion: v1
kind: Service
metadata:
  name: ai-agent-service
spec:
  type: LoadBalancer
  selector:
    app: ai-agent
  ports:
  - port: 80
    targetPort: 8000
```

### Deployment

```bash
# Create AKS cluster
AKS_CLUSTER_NAME="ai-agent-aks"

az aks create \
  --resource-group $RESOURCE_GROUP \
  --name $AKS_CLUSTER_NAME \
  --node-count 3 \
  --node-vm-size Standard_D2s_v3 \
  --enable-managed-identity \
  --attach-acr $ACR_NAME

# Get credentials
az aks get-credentials \
  --resource-group $RESOURCE_GROUP \
  --name $AKS_CLUSTER_NAME

# Create secrets
kubectl create secret generic ai-agent-secrets \
  --from-literal=redis-host=your-redis.redis.cache.windows.net \
  --from-literal=redis-password=your-redis-key \
  # ... other secrets

# Deploy
kubectl apply -f deployment.yaml
```

## CI/CD Setup

### GitHub Actions

```yaml
# .github/workflows/deploy.yml
name: Deploy to Azure

on:
  push:
    branches: [ main ]

env:
  AZURE_CONTAINER_REGISTRY: aiagentacr
  CONTAINER_APP_NAME: ai-agent-app
  RESOURCE_GROUP: ai-agent-rg

jobs:
  build-and-deploy:
    runs-on: ubuntu-latest

    steps:
    - uses: actions/checkout@v2

    - name: Azure Login
      uses: azure/login@v1
      with:
        creds: ${{ secrets.AZURE_CREDENTIALS }}

    - name: Build and push image
      run: |
        az acr build \
          --registry ${{ env.AZURE_CONTAINER_REGISTRY }} \
          --image ai-agent:${{ github.sha }} \
          --image ai-agent:latest \
          .

    - name: Deploy to Container App
      run: |
        az containerapp update \
          --name ${{ env.CONTAINER_APP_NAME }} \
          --resource-group ${{ env.RESOURCE_GROUP }} \
          --image ${{ env.AZURE_CONTAINER_REGISTRY }}.azurecr.io/ai-agent:${{ github.sha }}
```

## Monitoring and Logging

### Application Insights

```bash
# Create Application Insights
APP_INSIGHTS_NAME="ai-agent-insights"

az monitor app-insights component create \
  --app $APP_INSIGHTS_NAME \
  --location $LOCATION \
  --resource-group $RESOURCE_GROUP

# Get connection string
INSTRUMENTATION_KEY=$(az monitor app-insights component show \
  --app $APP_INSIGHTS_NAME \
  --resource-group $RESOURCE_GROUP \
  --query connectionString -o tsv)

# Add to container app
az containerapp update \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --set-env-vars APPLICATIONINSIGHTS_CONNECTION_STRING=$INSTRUMENTATION_KEY
```

## Scaling Configuration

### Auto-scaling Rules

```bash
# Container Apps - HTTP scaling
az containerapp update \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --min-replicas 1 \
  --max-replicas 10 \
  --scale-rule-name http-rule \
  --scale-rule-type http \
  --scale-rule-http-concurrency 100
```

## Security Best Practices

1. **Use Managed Identities**
2. **Enable Private Endpoints**
3. **Implement Network Security Groups**
4. **Use Azure Key Vault for secrets**
5. **Enable Azure DDoS Protection**
6. **Implement Rate Limiting**

## Cost Optimization

1. Use consumption-based pricing
2. Enable auto-scaling with appropriate min/max
3. Use spot instances for non-critical workloads
4. Implement caching strategies
5. Monitor and optimize resource usage

## Troubleshooting

### Common Issues

1. **Connection failures**: Check NSG rules and firewall settings
2. **Slow performance**: Increase CPU/memory or scale out
3. **High costs**: Review auto-scaling settings and optimize resource allocation
4. **Deployment failures**: Check logs in Azure Portal

### Useful Commands

```bash
# View logs
az containerapp logs show \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --tail 100

# Check status
az containerapp show \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP

# Restart
az containerapp revision restart \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP
```
