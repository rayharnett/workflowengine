# Example Workflows

This directory contains sample workflow definitions that demonstrate various capabilities of the ADK Workflow Engine.

## Available Examples

### 1. Simple Email Workflow (`simple-email-workflow.json`)

**Description**: A basic linear workflow that polls an email inbox, transforms the data, generates an LLM response, and sends a reply.

**Flow**:
```
Email Poll → Transform → LLM Prompt → Email Send
```

**Use Case**: Automated customer support responses

**Key Features**:
- Email polling with LLM-based filtering
- Data extraction using JavaScript transformation
- LLM-powered response generation
- Automated email replies
- Content filtering enabled for safe LLM interactions

**Enhanced Configuration**:
```json
"configuration": {
  "streaming_enabled": false,
  "content_filtering_enabled": true,
  "memory_enabled": false,
  "authentication_required": false
}
```

**Configuration Required**:
- `EMAIL_PASSWORD`: IMAP password for receiving emails
- `SMTP_PASSWORD`: SMTP password for sending emails
- LM Studio running locally (or configure alternative LLM provider)

**To Use**:
1. Update email credentials in `.env`
2. Import workflow to MongoDB
3. Start the engine
4. Send a test email to the configured inbox

---

### 2. Conditional Workflow (`conditional-workflow.json`)

**Description**: Demonstrates conditional branching based on email priority detection.

**Flow**:
```
Email Poll → Analyze Priority → Condition Check
                                    ├─ [High Priority] → Urgent Response
                                    └─ [Normal] → Standard Response
```

**Use Case**: Priority-based email routing and response

**Key Features**:
- JavaScript-based priority detection
- Conditional branching using control-condition node
- Different LLM prompts for different priority levels
- Keyword-based urgency detection

**Configuration Required**:
- `EMAIL_PASSWORD`: IMAP password
- LM Studio running locally

**To Use**:
1. Import workflow to MongoDB
2. Send emails with "urgent" or "emergency" keywords for high-priority routing
3. Send normal emails for standard routing
4. Check logs to see which branch was taken

---

### 3. Data Processing Workflow (`data-processing-workflow.json`)

**Description**: A multi-stage data processing pipeline that loads, cleans, enriches, and stores data.

**Flow**:
```
Load Data → Clean Data → Enrich → LLM Summary → Save Results
```

**Use Case**: Batch data processing with LLM-powered insights

**Key Features**:
- Data loading from MongoDB
- JavaScript-based data cleaning and normalization
- Template-based transformation
- LLM-powered data analysis
- Results storage back to MongoDB

**Configuration Required**:
- MongoDB with `raw_data` collection containing sample data
- LM Studio running locally

**To Use**:
1. Create `raw_data` collection in MongoDB with sample documents:
   ```json
   {
     "name": "John Doe",
     "email": "JOHN@EXAMPLE.COM",
     "status": "pending",
     "createdAt": "2024-01-15"
   }
   ```
2. Import workflow to MongoDB
3. Start the engine
4. Check `processed_data` collection for results

---

### 4. Streaming Workflow (`streaming-workflow.json`)

**Description**: Demonstrates real-time streaming of LLM responses for long-form content generation with partial results emitted as they arrive.

**Flow**:
```
Load Request → Prepare Context → Generate Content (Streaming) → Save Results
```

**Use Case**: Real-time content generation with progressive display

**Key Features**:
- **Streaming enabled** for real-time response delivery
- Long-form content generation
- Progressive result display
- Content filtering for safe outputs
- Configurable content style and length

**Enhanced Configuration**:
```json
"configuration": {
  "streaming_enabled": true,
  "content_filtering_enabled": true,
  "memory_enabled": false,
  "authentication_required": false
}
```

**Configuration Required**:
- MongoDB with `user_requests` collection
- LM Studio running locally

**To Use**:
1. Create a sample request in MongoDB:
   ```json
   {
     "status": "pending",
     "type": "content_generation",
     "topic": "artificial intelligence",
     "style": "professional",
     "length": "medium",
     "audience": "technical",
     "userId": "user123"
   }
   ```
2. Import workflow to MongoDB
3. Start the engine
4. Watch as content streams in real-time to the output
5. Check `generated_content` collection for final results

**Streaming Benefits**:
- Users see partial results immediately
- Better user experience for long-running LLM tasks
- Ability to cancel or adjust mid-generation
- Lower perceived latency

---

### 5. Multi-Agent Document Processing (`multi-agent-workflow.json`)

**Description**: Demonstrates multi-agent orchestration with specialized agents handling different document types, showcasing ADK's workflow agent capabilities.

**Flow**:
```
Poll Documents → Extract Info → Check Type
                                    ├─ [PDF] → PDF Agent → Analysis Agent
                                    └─ [Text] → Text Agent
                                                    ↓
                                            Consolidate → Store → Send Report
```

**Use Case**: Intelligent document processing with specialized agents

**Key Features**:
- **Multi-agent orchestration** with specialized processing agents
- **Memory enabled** for cross-session context
- Conditional routing based on document type
- PDF extraction and analysis agent
- Text analysis agent with sentiment detection
- Result consolidation from multiple agents
- Automated analysis report delivery

**Enhanced Configuration**:
```json
"configuration": {
  "streaming_enabled": false,
  "content_filtering_enabled": true,
  "memory_enabled": true,
  "authentication_required": false
}
```

**Configuration Required**:
- `EMAIL_PASSWORD`: IMAP password for document inbox
- `SMTP_PASSWORD`: SMTP password for sending reports
- MongoDB for storing analysis results
- LM Studio running locally

**To Use**:
1. Update email credentials in `.env`
2. Import workflow to MongoDB
3. Start the engine
4. Send an email with PDF or text attachments to the configured inbox
5. The appropriate specialized agent will process the document
6. Receive analysis report via email
7. Check `document_analysis` collection for stored results

**Multi-Agent Benefits**:
- Specialized agents for different document types
- Better accuracy with domain-specific processing
- Parallel processing capabilities
- Memory retention across document processing sessions
- Scalable architecture for adding new agent types

---

## Enhanced ADK Features

The example workflows now demonstrate the following enhanced ADK capabilities:

### Workflow Configuration

All workflows now support a `configuration` section with the following options:

```json
"configuration": {
  "streaming_enabled": false,        // Enable real-time streaming responses
  "content_filtering_enabled": true, // Enable content policy validation
  "memory_enabled": false,           // Enable cross-session memory
  "authentication_required": false   // Require authentication flows
}
```

### Streaming Support

When `streaming_enabled: true`:
- LLM responses are delivered progressively as they're generated
- Partial events are emitted in real-time
- Better user experience for long-running tasks
- Lower perceived latency

**Example**: See `streaming-workflow.json`

### Content Filtering

When `content_filtering_enabled: true`:
- All prompts are validated against content policies before sending to LLM
- Responses are sanitized to remove inappropriate content
- Policy violations are logged and blocked
- Configurable filtering rules

**Default**: Enabled in all example workflows for safety

### Memory Integration

When `memory_enabled: true`:
- Workflows can access context from previous sessions
- Important results are stored for future reference
- User-scoped and session-scoped data support
- Enhanced context for better decision-making

**Example**: See `multi-agent-workflow.json`

### Multi-Agent Orchestration

The engine now supports ADK's workflow agents:
- **SequentialAgent**: Linear execution of child agents
- **ParallelAgent**: Concurrent execution of multiple agents
- **LoopAgent**: Iterative execution with conditions
- **AgentTool**: Wrap sub-workflows as tools for multi-agent systems

**Example**: See `multi-agent-workflow.json` for specialized document processing agents

### Callback System

The enhanced engine includes comprehensive callbacks:
- **before_model_callback**: Content filtering and prompt validation
- **after_model_callback**: Response sanitization and formatting
- **before_tool_callback**: Tool argument validation
- **after_tool_callback**: Result post-processing

All callbacks are automatically registered when workflows are executed.

### Event Processing

The engine now processes all ADK events:
- State changes (state_delta)
- Artifact changes (artifact_delta)
- Agent transfers (transfer_to_agent)
- Loop termination (escalate)
- Streaming chunks (partial events)

Events are logged and handled appropriately for debugging and monitoring.

---

## Loading Workflows into MongoDB

### Method 1: Using mongoimport (Command Line)

```bash
# Load a single workflow
mongoimport --db hrassist --collection workflows --file simple-email-workflow.json

# Load all workflows
for file in examples/*.json; do
  mongoimport --db hrassist --collection workflows --file "$file"
done
```

### Method 2: Using MongoDB Compass (GUI)

1. Open MongoDB Compass
2. Connect to your MongoDB instance
3. Navigate to `hrassist` database → `workflows` collection
4. Click "Add Data" → "Import File"
5. Select the JSON file
6. Click "Import"

### Method 3: Using Mongo Express (Docker)

If using docker-compose:
1. Open http://localhost:8081
2. Login with admin/admin
3. Navigate to `hrassist` → `workflows`
4. Click "New Document"
5. Paste the JSON content
6. Click "Save"

### Method 4: Using Python Script

```python
from pymongo import MongoClient
import json
import os

client = MongoClient('mongodb://localhost:27017')
db = client['hrassist']

# Load all example workflows
examples_dir = 'examples'
for filename in os.listdir(examples_dir):
    if filename.endswith('.json') and filename != 'README.md':
        filepath = os.path.join(examples_dir, filename)
        with open(filepath) as f:
            workflow = json.load(f)
            result = db.workflows.insert_one(workflow)
            print(f"Inserted {filename} with ID: {result.inserted_id}")
```

## Customizing Workflows

### Modifying Node Properties

Each node has a `properties` object that can be customized:

```json
{
  "id": "email-poll-1",
  "data": {
    "componentType": "integration-email-poll",
    "properties": {
      "host": "imap.gmail.com",        // Change email server
      "port": 993,                      // Change port
      "username": "your@email.com",     // Your email
      "password": "${EMAIL_PASSWORD}",  // Environment variable
      "pollInterval": 60,               // Poll every 60 seconds
      "llmFilter": "Your filter text"   // Custom LLM filter
    }
  }
}
```

### Adding New Nodes

To add a new node to a workflow:

1. Add the node definition to the `nodes` array
2. Add edges to connect it to other nodes
3. Ensure the node IDs are unique

Example:
```json
{
  "id": "my-new-node",
  "type": "default",
  "position": { "x": 500, "y": 100 },
  "data": {
    "label": "My Custom Node",
    "componentType": "data-transform",
    "properties": {
      "transformType": "javascript",
      "expression": "return { result: input.value * 2 };"
    }
  }
}
```

### Connecting Nodes with Edges

Edges define data flow between nodes:

```json
{
  "id": "e1",
  "source": "source-node-id",
  "sourceHandle": "output",      // Output handle from source node
  "target": "target-node-id",
  "targetHandle": "input"        // Input handle on target node
}
```

## Environment Variable Substitution

Use `${VARIABLE_NAME}` syntax in any property value to reference environment variables:

```json
{
  "properties": {
    "username": "user@company.com",
    "password": "${EMAIL_PASSWORD}",
    "apiKey": "${WORKDAY_API_KEY}"
  }
}
```

The engine will replace these placeholders with actual values from your `.env` file at runtime.

## Configuring Enhanced Features

### Enabling Streaming

To enable streaming in your workflow:

```json
{
  "name": "My Streaming Workflow",
  "configuration": {
    "streaming_enabled": true
  }
}
```

The engine will emit partial responses as they arrive from the LLM, allowing for real-time display.

### Configuring Content Filtering

Content filtering is enabled by default. To customize or disable:

```json
{
  "configuration": {
    "content_filtering_enabled": true
  }
}
```

You can configure filtering policies in `src/workflow_engine/config.py`.

### Enabling Memory

To enable cross-session memory:

```json
{
  "configuration": {
    "memory_enabled": true
  }
}
```

Also set in your `.env`:
```bash
ENABLE_MEMORY=true
MEMORY_SERVICE_TYPE=in_memory  # or vertex_ai
```

### Requiring Authentication

For workflows that need credential management:

```json
{
  "configuration": {
    "authentication_required": true
  }
}
```

The engine will automatically trigger authentication flows when credentials are needed.

## Testing Workflows

### 1. Validate JSON Structure

Before importing, validate your JSON:
```bash
python -m json.tool your-workflow.json
```

### 2. Check Workflow Status

Ensure the workflow is active:
```json
{
  "status": "active"  // Must be "active" to execute
}
```

### 3. Monitor Logs

Watch the engine logs for execution details:
```bash
# Docker
docker-compose logs -f workflow-engine

# Local
python -m src.workflow_engine
```

### 4. Test Individual Nodes

You can test node executors individually using the test suite:
```bash
pytest tests/test_node_executors.py -v
```

## Common Issues

### Workflow Not Executing
- Check that `status` is set to `"active"`
- Verify all required environment variables are set
- Check logs for error messages
- Ensure the `configuration` section is properly formatted

### Email Polling Not Working
- Verify email credentials are correct
- Ensure IMAP is enabled in your email provider
- Check `pollInterval` is reasonable (minimum 10 seconds)

### LLM Errors
- Verify LM Studio is running (http://localhost:1234)
- Ensure a model is loaded in LM Studio
- Check `LLM_BASE_URL` in `.env`

### Data Not Flowing Between Nodes
- Verify edge connections are correct
- Check that `sourceHandle` and `targetHandle` match node definitions
- Review logs for data flow issues

### Streaming Not Working
- Verify `streaming_enabled: true` in workflow configuration
- Check that the LLM provider supports streaming
- Review logs for streaming event processing
- Ensure callbacks are not blocking streaming

### Content Filtering Blocking Requests
- Review content filtering logs to see what was blocked
- Adjust content policies if needed in `content_filter.py`
- Set `content_filtering_enabled: false` to disable (not recommended for production)

### Memory Not Persisting
- Verify `memory_enabled: true` in workflow configuration
- Check `ENABLE_MEMORY=true` in `.env`
- Ensure MongoDB is running and accessible
- Review memory service logs for errors

### Authentication Flows Not Triggering
- Verify `authentication_required: true` in workflow configuration
- Check that node executors are calling `context.request_credential()`
- Review authentication manager logs
- Ensure credentials are not already cached

## Creating Your Own Workflows

To create a custom workflow:

1. Start with one of the example workflows as a template
2. Modify the `name` and `description`
3. Configure enhanced features in the `configuration` section:
   ```json
   "configuration": {
     "streaming_enabled": false,
     "content_filtering_enabled": true,
     "memory_enabled": false,
     "authentication_required": false
   }
   ```
4. Add/remove/modify nodes as needed
5. Update edges to connect nodes properly
6. Set `status` to `"active"`
7. Import to MongoDB
8. Test and iterate

### Workflow Configuration Best Practices

- **Enable streaming** for long-running LLM tasks to improve user experience
- **Keep content filtering enabled** unless you have specific reasons to disable it
- **Enable memory** for workflows that benefit from historical context
- **Use authentication** for workflows accessing sensitive external services
- **Test with different configurations** to find optimal settings for your use case

## Additional Resources

- [ADK Documentation](https://github.com/google/adk)
- [MongoDB Documentation](https://docs.mongodb.com/)
- [LM Studio Documentation](https://lmstudio.ai/docs)

## Support

For questions or issues with example workflows, please refer to the main README or open an issue on the project repository.
