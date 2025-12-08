# Environment Variables Reference

Complete reference for all environment variables used by the ADK Workflow Engine.

## MongoDB Configuration

### MONGO_URI
- **Description**: MongoDB connection string
- **Required**: Yes
- **Default**: None
- **Examples**:
  - Local: `mongodb://localhost:27017`
  - With auth: `mongodb://user:pass@localhost:27017/dbname?authSource=admin`
  - Atlas: `mongodb+srv://user:pass@cluster.mongodb.net/dbname`

### MONGO_DATABASE
- **Description**: Database name for workflow storage
- **Required**: Yes
- **Default**: None
- **Example**: `hrassist`

### MONGO_COLLECTION
- **Description**: Collection name for workflow definitions
- **Required**: Yes
- **Default**: None
- **Example**: `workflows`

## LLM Configuration

### LLM_PROVIDER
- **Description**: Language model provider type
- **Required**: Yes
- **Default**: None
- **Options**:
  - `openai-compatible`: For LM Studio and OpenAI-compatible APIs
  - `openai`: For OpenAI API
  - `gemini`: For Google Gemini API

### LLM_BASE_URL
- **Description**: Base URL for LLM API endpoint
- **Required**: For openai-compatible and openai providers
- **Default**: `http://localhost:1234/v1` (for LM Studio)
- **Examples**:
  - LM Studio: `http://localhost:1234/v1`
  - OpenAI: `https://api.openai.com/v1`
  - Custom: `http://your-server:port/v1`

### LLM_MODEL
- **Description**: Model identifier to use
- **Required**: Yes
- **Default**: None
- **Examples**:
  - LM Studio: `mistralai/ministral-3-3b`
  - OpenAI: `gpt-4`, `gpt-3.5-turbo`
  - Gemini: `gemini-pro`

### LLM_API_KEY
- **Description**: API key for authentication
- **Required**: For cloud providers (OpenAI, Gemini)
- **Default**: Empty string (not required for LM Studio)
- **Example**: `sk-proj-...` (OpenAI format)

### LLM_TEMPERATURE
- **Description**: Sampling temperature for LLM responses
- **Required**: No
- **Default**: `0.7`
- **Range**: 0.0 to 2.0
- **Notes**: Lower = more deterministic, Higher = more creative

### LLM_MAX_TOKENS
- **Description**: Maximum tokens in LLM response
- **Required**: No
- **Default**: `1000`
- **Range**: 1 to model maximum
- **Notes**: Limits response length

## Email Configuration

### EMAIL_PASSWORD
- **Description**: Password for IMAP email polling
- **Required**: For workflows with email-poll nodes
- **Default**: None
- **Notes**: Use App Password for Gmail, not regular password
- **Example**: `abcd efgh ijkl mnop` (Gmail App Password format)

### SMTP_PASSWORD
- **Description**: Password for SMTP email sending
- **Required**: For workflows with email-send nodes
- **Default**: None
- **Notes**: Often same as EMAIL_PASSWORD
- **Example**: `abcd efgh ijkl mnop`

## Workday Configuration

### WORKDAY_USERNAME
- **Description**: Workday integration username
- **Required**: For workflows with workday-fetch nodes
- **Default**: None
- **Example**: `integration_user@company`

### WORKDAY_PASSWORD
- **Description**: Workday integration password
- **Required**: For workflows with workday-fetch nodes
- **Default**: None
- **Example**: `your-workday-password`

## Engine Configuration

### LOG_LEVEL
- **Description**: Logging verbosity level
- **Required**: No
- **Default**: `INFO`
- **Options**:
  - `DEBUG`: Detailed debugging information
  - `INFO`: General informational messages
  - `WARNING`: Warning messages
  - `ERROR`: Error messages only
  - `CRITICAL`: Critical errors only

### MAX_CONCURRENT_WORKFLOWS
- **Description**: Maximum number of workflows to execute concurrently
- **Required**: No
- **Default**: `10`
- **Range**: 1 to 100
- **Notes**: Higher values increase resource usage

## Enhanced Features Configuration

### ENABLE_STREAMING
- **Description**: Enable streaming responses from LLM agents
- **Required**: No
- **Default**: `false`
- **Options**: `true`, `false`
- **Notes**: When enabled, workflows stream partial responses as they are generated
- **See**: [STREAMING.md](STREAMING.md)

### ENABLE_CONTENT_FILTERING
- **Description**: Enable content filtering for LLM prompts and responses
- **Required**: No
- **Default**: `true`
- **Options**: `true`, `false`
- **Notes**: Validates prompts against content policies and sanitizes responses
- **See**: [CALLBACKS.md](CALLBACKS.md)

### ENABLE_MEMORY
- **Description**: Enable long-term memory across workflow sessions
- **Required**: No
- **Default**: `false`
- **Options**: `true`, `false`
- **Notes**: Allows workflows to access context from previous sessions
- **See**: [MEMORY.md](MEMORY.md)

### MEMORY_SERVICE_TYPE
- **Description**: Type of memory service to use
- **Required**: Only if ENABLE_MEMORY is true
- **Default**: `in_memory`
- **Options**:
  - `in_memory`: Local in-memory storage (not persistent)
  - `vertex_ai`: Google Vertex AI memory service (persistent)
- **Notes**: in_memory is suitable for development, vertex_ai for production

### ENABLE_AUTHENTICATION
- **Description**: Enable ADK's built-in authentication system
- **Required**: No
- **Default**: `false`
- **Options**: `true`, `false`
- **Notes**: Automatically requests and manages credentials when needed by nodes
- **See**: [ADK_FEATURES.md](ADK_FEATURES.md#authentication-flows)

### CONTENT_FILTER_POLICY
- **Description**: Path to content filtering policy configuration file
- **Required**: Only if ENABLE_CONTENT_FILTERING is true
- **Default**: None (uses built-in default policy)
- **Example**: `config/content_policy.json`
- **Notes**: JSON file defining forbidden keywords and patterns

### CALLBACK_CONFIG
- **Description**: Path to callback configuration file
- **Required**: No
- **Default**: None (uses default callbacks)
- **Example**: `config/callbacks.json`
- **Notes**: JSON file defining custom callback behavior
- **See**: [CALLBACKS.md](CALLBACKS.md)

## Example .env File

```bash
# MongoDB Configuration
MONGO_URI=mongodb://localhost:27017
MONGO_DATABASE=hrassist
MONGO_COLLECTION=workflows

# LLM Configuration (LM Studio)
LLM_PROVIDER=openai-compatible
LLM_BASE_URL=http://localhost:1234/v1
LLM_MODEL=mistralai/ministral-3-3b
LLM_API_KEY=
LLM_TEMPERATURE=0.7
LLM_MAX_TOKENS=1000

# Email Configuration
EMAIL_PASSWORD=your-app-password-here
SMTP_PASSWORD=your-smtp-password-here

# Workday Configuration
WORKDAY_USERNAME=integration_user
WORKDAY_PASSWORD=integration_password

# Engine Configuration
LOG_LEVEL=INFO
MAX_CONCURRENT_WORKFLOWS=10

# Enhanced Features Configuration
ENABLE_STREAMING=true
ENABLE_CONTENT_FILTERING=true
ENABLE_MEMORY=false
MEMORY_SERVICE_TYPE=in_memory
ENABLE_AUTHENTICATION=false
```

## Docker-Specific Variables

When using Docker Compose, some variables are pre-configured:

```yaml
# In docker-compose.yml
MONGO_URI: mongodb://admin:password@mongodb:27017/hrassist?authSource=admin
LLM_BASE_URL: http://host.docker.internal:1234/v1
```

**Note**: `host.docker.internal` allows Docker containers to access services on the host machine (like LM Studio).

## Security Best Practices

1. **Never commit .env files**: Add `.env` to `.gitignore`
2. **Use App Passwords**: For Gmail, use App Passwords instead of account password
3. **Rotate credentials**: Regularly update passwords and API keys
4. **Limit permissions**: Use read-only credentials where possible
5. **Use secrets management**: For production, use Docker secrets or cloud secret managers

## Validation

The engine validates configuration on startup:

- **Missing required variables**: Engine will fail to start
- **Invalid values**: Engine will log warnings or errors
- **Connection failures**: Engine will retry with exponential backoff

Check logs for validation messages:
```bash
# Docker
docker-compose logs workflow-engine

# Local
python -m src.workflow_engine
```

## Environment Variable Substitution in Workflows

Workflow definitions can reference environment variables using `${VARIABLE_NAME}` syntax:

```json
{
  "properties": {
    "username": "user@company.com",
    "password": "${EMAIL_PASSWORD}",
    "apiKey": "${CUSTOM_API_KEY}"
  }
}
```

The engine substitutes these at runtime, keeping credentials secure.
