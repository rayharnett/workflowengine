# ADK Workflow Engine Setup Guide

This guide provides detailed setup instructions for the ADK Workflow Engine.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Docker Setup (Recommended)](#docker-setup-recommended)
3. [Local Development Setup](#local-development-setup)
4. [LM Studio Configuration](#lm-studio-configuration)
5. [MongoDB Setup](#mongodb-setup)
6. [Email Configuration](#email-configuration)
7. [Enhanced Features Configuration](#enhanced-features-configuration)
8. [Verification](#verification)

## Prerequisites

### Required Software

- **Python 3.10+**: [Download Python](https://www.python.org/downloads/)
- **MongoDB**: Local instance or cloud (MongoDB Atlas)
- **LLM Provider**: LM Studio (local) or OpenAI/Gemini (cloud)

### Optional Software

- **Docker Desktop**: For containerized deployment
- **MongoDB Compass**: GUI for MongoDB management
- **Git**: For version control

## Docker Setup (Recommended)

Docker provides the easiest setup experience with all dependencies included.

### Step 1: Install Docker

Download and install Docker Desktop:
- **Windows/Mac**: [Docker Desktop](https://www.docker.com/products/docker-desktop)
- **Linux**: Follow [Docker Engine installation](https://docs.docker.com/engine/install/)

Verify installation:
```bash
docker --version
docker-compose --version
```


### Step 2: Configure Environment

Create `.env` file from template:
```bash
cp .env.example .env
```

Edit `.env` with your credentials (see Email Configuration section).

### Step 3: Start Services

Start all services (MongoDB, Mongo Express, Workflow Engine):
```bash
docker-compose up -d
```

View logs:
```bash
docker-compose logs -f workflow-engine
```

### Step 4: Access Services

- **Workflow Engine**: Running in container
- **MongoDB**: localhost:27017
- **Mongo Express UI**: http://localhost:8081 (admin/admin)

### Step 5: Stop Services

```bash
docker-compose down
```

To remove volumes (deletes data):
```bash
docker-compose down -v
```

## Local Development Setup

For development without Docker.

### Step 1: Install Python Dependencies

Create virtual environment:
```bash
python -m venv .venv
```

Activate virtual environment:
- **Windows**: `.venv\Scripts\activate`
- **Linux/Mac**: `source .venv/bin/activate`

Install dependencies:
```bash
pip install -r requirements.txt
```

### Step 2: Install MongoDB

**Option A: Local MongoDB**

- **Windows**: [MongoDB Community Server](https://www.mongodb.com/try/download/community)
- **Mac**: `brew install mongodb-community`
- **Linux**: Follow [official guide](https://docs.mongodb.com/manual/administration/install-on-linux/)

Start MongoDB:
```bash
mongod --dbpath /path/to/data
```

**Option B: MongoDB Atlas (Cloud)**

1. Create free account at [MongoDB Atlas](https://www.mongodb.com/cloud/atlas)
2. Create a cluster
3. Get connection string
4. Update `MONGO_URI` in `.env`


### Step 3: Configure Environment

```bash
cp .env.example .env
```

Edit `.env` with your settings.

### Step 4: Run the Engine

```bash
python -m src.workflow_engine
```

## LM Studio Configuration

LM Studio provides a local LLM server compatible with OpenAI API.

### Step 1: Install LM Studio

Download from [lmstudio.ai](https://lmstudio.ai/)

### Step 2: Download a Model

1. Open LM Studio
2. Go to "Discover" tab
3. Search for "mistralai/ministral-3-3b" (or any model)
4. Click "Download"

### Step 3: Start Local Server

1. Go to "Local Server" tab
2. Select your downloaded model
3. Click "Start Server"
4. Default URL: http://localhost:1234

### Step 4: Verify Connection

Test the endpoint:
```bash
curl http://localhost:1234/v1/models
```

Should return list of available models.

### Step 5: Configure Engine

In `.env`:
```bash
LLM_PROVIDER=openai-compatible
LLM_BASE_URL=http://localhost:1234/v1
LLM_MODEL=mistralai/ministral-3-3b
LLM_API_KEY=
```

## MongoDB Setup

### Creating the Database

Connect to MongoDB:
```bash
mongosh
```

Create database and collection:
```javascript
use hrassist
db.createCollection('workflows')
db.workflows.createIndex({ "status": 1 })
db.workflows.createIndex({ "name": 1 })
```


### Loading Example Workflows

**Method 1: mongoimport**
```bash
mongoimport --db hrassist --collection workflows --file examples/simple-email-workflow.json
```

**Method 2: Python Script**
```python
from pymongo import MongoClient
import json

client = MongoClient('mongodb://localhost:27017')
db = client['hrassist']

with open('examples/simple-email-workflow.json') as f:
    workflow = json.load(f)
    db.workflows.insert_one(workflow)
```

**Method 3: MongoDB Compass**
1. Open MongoDB Compass
2. Connect to localhost:27017
3. Navigate to hrassist → workflows
4. Click "Add Data" → "Import File"
5. Select JSON file

## Email Configuration

### Gmail Setup

1. **Enable 2-Factor Authentication**
   - Go to Google Account settings
   - Security → 2-Step Verification

2. **Create App Password**
   - Security → App passwords
   - Select "Mail" and your device
   - Copy the generated password

3. **Enable IMAP/SMTP**
   - Gmail Settings → Forwarding and POP/IMAP
   - Enable IMAP

4. **Update .env**
```bash
EMAIL_PASSWORD=your-16-char-app-password
SMTP_PASSWORD=your-16-char-app-password
```

### Other Email Providers

**Outlook/Office 365:**
```bash
# IMAP
host: outlook.office365.com
port: 993

# SMTP
host: smtp.office365.com
port: 587
```

**Yahoo Mail:**
```bash
# IMAP
host: imap.mail.yahoo.com
port: 993

# SMTP
host: smtp.mail.yahoo.com
port: 587
```


## Enhanced Features Configuration

The ADK Workflow Engine now includes several enhanced features that leverage Google's ADK capabilities. These features are configurable and can be enabled/disabled based on your needs.

### Streaming Support

Enable real-time streaming of LLM responses:

```bash
# In .env
ENABLE_STREAMING=true
```

When enabled, workflows will stream partial responses as they are generated, providing better user experience for long-running LLM operations.

See [STREAMING.md](STREAMING.md) for detailed documentation.

### Content Filtering

Enable content filtering for LLM prompts and responses:

```bash
# In .env
ENABLE_CONTENT_FILTERING=true
```

Content filtering validates prompts against configurable policies and sanitizes responses to ensure appropriate content.

See [CALLBACKS.md](CALLBACKS.md) for callback system documentation.

### Memory Integration

Enable long-term memory across workflow sessions:

```bash
# In .env
ENABLE_MEMORY=true
MEMORY_SERVICE_TYPE=in_memory  # or vertex_ai
```

Memory integration allows workflows to access context from previous sessions, improving continuity and personalization.

See [MEMORY.md](MEMORY.md) for memory integration documentation.

### Authentication Flows

Enable ADK's built-in authentication system:

```bash
# In .env
ENABLE_AUTHENTICATION=true
```

Authentication flows automatically request and manage credentials when needed by workflow nodes.

### Workflow Configuration

Enhanced features can also be configured per-workflow in the workflow definition:

```json
{
  "name": "my-workflow",
  "configuration": {
    "streaming_enabled": true,
    "content_filtering_enabled": true,
    "memory_enabled": false,
    "authentication_required": false
  },
  "nodes": [...]
}
```

Per-workflow configuration overrides global settings.

### ADK Features Overview

For a comprehensive guide to all ADK features and how they're used in the workflow engine, see [ADK_FEATURES.md](ADK_FEATURES.md).

## Verification

### 1. Check MongoDB Connection

```python
from pymongo import MongoClient

client = MongoClient('mongodb://localhost:27017')
print(client.server_info())  # Should print server info
```

### 2. Check LM Studio

```bash
curl http://localhost:1234/v1/models
```

### 3. Test Workflow Engine

Start the engine:
```bash
python -m src.workflow_engine
```

Expected output:
```
INFO - Starting Workflow Engine
INFO - Connecting to MongoDB at mongodb://localhost:27017
INFO - Connected to MongoDB successfully
INFO - Loading active workflows from collection: workflows
INFO - Loaded 3 active workflows
INFO - Creating agents for workflows
INFO - Starting trigger manager
INFO - Workflow Engine started successfully
```

### 4. Run Tests

```bash
pytest tests/ -v
```

All tests should pass.

## Troubleshooting

### MongoDB Connection Failed

**Error**: `ServerSelectionTimeoutError`

**Solutions**:
- Verify MongoDB is running: `mongosh`
- Check connection string in `.env`
- For Docker: ensure containers are running: `docker ps`

### LM Studio Connection Failed

**Error**: `Connection refused to localhost:1234`

**Solutions**:
- Verify LM Studio server is running
- Check server URL in LM Studio (should show green "Running")
- Test endpoint: `curl http://localhost:1234/v1/models`

### Email Authentication Failed

**Error**: `Authentication failed`

**Solutions**:
- Use App Password, not regular password (for Gmail)
- Enable IMAP/SMTP in email settings
- Check username is full email address
- Verify no typos in password

### Import Error: No module named 'google.adk'

**Solution**:
```bash
pip install --upgrade google-adk
```

### Workflow Not Executing

**Solutions**:
- Check workflow status is "active" in MongoDB
- Verify all environment variables are set
- Check logs for specific errors
- Ensure trigger conditions are met (e.g., email received)

## Next Steps

1. Load example workflows into MongoDB
2. Configure email credentials
3. Start the engine
4. Send a test email to trigger a workflow
5. Monitor logs to see execution
6. Create your own custom workflows

## Additional Resources

- [Main README](../README.md)
- [Example Workflows](../examples/README.md)
- [ADK Features Guide](ADK_FEATURES.md)
- [Streaming Documentation](STREAMING.md)
- [Callbacks Documentation](CALLBACKS.md)
- [Memory Integration](MEMORY.md)
- [Environment Variables Reference](ENVIRONMENT_VARIABLES.md)
- [ADK Documentation](https://github.com/google/adk)
- [MongoDB Documentation](https://docs.mongodb.com/)
