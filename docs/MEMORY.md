# Memory Integration

This guide documents memory integration in the ADK Workflow Engine, enabling long-term context persistence across workflow sessions.

## Table of Contents

1. [Overview](#overview)
2. [Configuration](#configuration)
3. [Memory Service Types](#memory-service-types)
4. [Using Memory in Workflows](#using-memory-in-workflows)
5. [Memory Search](#memory-search)
6. [Storing Results](#storing-results)
7. [Memory Scopes](#memory-scopes)
8. [Best Practices](#best-practices)
9. [Examples](#examples)
10. [Troubleshooting](#troubleshooting)

## Overview

Memory integration allows workflows to:

- **Access historical context**: Retrieve information from previous sessions
- **Maintain continuity**: Remember user preferences and past interactions
- **Improve personalization**: Tailor responses based on history
- **Learn from experience**: Build knowledge over time
- **Share context**: Enable cross-workflow information sharing

### When to Use Memory

**Good use cases:**
- Multi-session conversations
- User preference management
- Historical data analysis
- Workflow result tracking
- Cross-workflow coordination

**Not recommended for:**
- Temporary session state (use context.state instead)
- Large binary data (use artifacts instead)
- Real-time data (query directly)
- Sensitive credentials (use authentication flows)

## Configuration

### Global Configuration

Enable memory in `.env`:

```bash
ENABLE_MEMORY=true
MEMORY_SERVICE_TYPE=in_memory  # or vertex_ai
```

### Memory Service Types

#### In-Memory (Development)

```bash
MEMORY_SERVICE_TYPE=in_memory
```

- **Pros**: Fast, no external dependencies
- **Cons**: Not persistent, lost on restart
- **Use for**: Development, testing

#### Vertex AI (Production)

```bash
MEMORY_SERVICE_TYPE=vertex_ai
VERTEX_AI_PROJECT_ID=your-project-id
VERTEX_AI_LOCATION=us-central1
```

- **Pros**: Persistent, scalable, managed
- **Cons**: Requires GCP setup, costs money
- **Use for**: Production deployments

### Per-Workflow Configuration

Configure memory in workflow definitions:

```json
{
  "name": "memory-enabled-workflow",
  "configuration": {
    "memory_enabled": true
  },
  "nodes": [...]
}
```

## Memory Service Types

### In-Memory Service

Simple dictionary-based storage:

```python
from src.workflow_engine.memory_service import InMemoryMemoryService

memory_service = InMemoryMemoryService()

# Store data
await memory_service.store(
    key="user_123_preferences",
    value={"theme": "dark", "language": "en"},
    scope="user"
)

# Retrieve data
preferences = await memory_service.retrieve("user_123_preferences")
```

### Vertex AI Service

Google Cloud-based persistent storage:

```python
from google.adk.memory import VertexAIMemoryService

memory_service = VertexAIMemoryService(
    project_id="your-project-id",
    location="us-central1"
)

# Store with metadata
await memory_service.store(
    key="workflow_results",
    value={"status": "completed", "items_processed": 42},
    metadata={
        "workflow_id": "email-processor",
        "timestamp": "2024-01-15T10:30:00Z"
    }
)

# Search with semantic similarity
results = await memory_service.search(
    query="email processing results from last week",
    limit=10
)
```

## Using Memory in Workflows

### Accessing Memory in Node Executors

```python
from google.adk.tools import ToolContext

async def execute(self, tool_context: ToolContext, inputs: dict, properties: dict):
    # Check if memory is enabled
    if not tool_context.memory_service:
        logger.info("Memory not enabled, proceeding without historical context")
        return await process_without_memory(inputs)
    
    # Search memory for relevant context
    query = f"Previous results for {inputs['topic']}"
    memory_results = await tool_context.search_memory(query)
    
    # Include memory results in processing
    if memory_results:
        logger.info(f"Found {len(memory_results)} relevant memories")
        context = "\n".join([r["content"] for r in memory_results])
        enhanced_input = f"Historical context:\n{context}\n\nCurrent request: {inputs['request']}"
    else:
        enhanced_input = inputs['request']
    
    # Process with enhanced context
    result = await process_with_context(enhanced_input)
    
    # Store result for future reference
    await store_result_in_memory(tool_context, result)
    
    return result
```

### Memory-Enhanced Workflow Example

```json
{
  "name": "personalized-assistant",
  "configuration": {
    "memory_enabled": true
  },
  "nodes": [
    {
      "id": "search-memory",
      "type": "transform",
      "properties": {
        "script": "memory_search(user_id, query)"
      }
    },
    {
      "id": "generate-response",
      "type": "llm-prompt",
      "properties": {
        "prompt": "Based on user history: {{search-memory.output}}\n\nRespond to: {{user_input}}"
      }
    },
    {
      "id": "store-interaction",
      "type": "data-store",
      "properties": {
        "key": "interaction_{{timestamp}}",
        "value": "{{generate-response.output}}"
      }
    }
  ]
}
```

## Memory Search

### Basic Search

```python
# Search by query
results = await tool_context.search_memory("email processing results")

# Results format
[
    {
        "content": "Processed 15 emails on 2024-01-10",
        "metadata": {
            "workflow_id": "email-processor",
            "timestamp": "2024-01-10T14:30:00Z"
        },
        "score": 0.95
    },
    {
        "content": "Processed 8 emails on 2024-01-09",
        "metadata": {
            "workflow_id": "email-processor",
            "timestamp": "2024-01-09T09:15:00Z"
        },
        "score": 0.87
    }
]
```

### Advanced Search

```python
from src.workflow_engine.memory_service import WorkflowMemoryService

memory_service = WorkflowMemoryService(tool_context.memory_service)

# Search with filters
results = await memory_service.search_workflow_memory(
    query="email processing",
    workflow_id="email-processor",
    user_id="user_123",
    limit=5,
    min_score=0.8,
    time_range={
        "start": "2024-01-01T00:00:00Z",
        "end": "2024-01-31T23:59:59Z"
    }
)

# Search by metadata
results = await memory_service.search_by_metadata(
    metadata_filter={
        "workflow_id": "email-processor",
        "status": "completed"
    },
    limit=10
)
```

### Semantic Search

Vertex AI memory service supports semantic search:

```python
# Natural language queries
results = await memory_service.search(
    query="What emails did I process last week?",
    limit=10
)

# Finds semantically similar content even if exact words don't match
```

## Storing Results

### Storing Workflow Results

```python
from src.workflow_engine.memory_service import WorkflowMemoryService

async def store_workflow_result(tool_context: ToolContext, result: dict):
    memory_service = WorkflowMemoryService(tool_context.memory_service)
    
    await memory_service.store_workflow_result(
        workflow_id="email-processor",
        user_id=tool_context.state.get("user_id"),
        result={
            "summary": "Processed 15 emails",
            "actions_taken": ["replied", "archived", "flagged"],
            "emails_processed": 15,
            "timestamp": datetime.now().isoformat()
        },
        metadata={
            "workflow_name": "Email Processing",
            "duration_seconds": 45,
            "status": "completed"
        }
    )
```

### Storing User Preferences

```python
async def store_user_preferences(tool_context: ToolContext, preferences: dict):
    memory_service = WorkflowMemoryService(tool_context.memory_service)
    
    await memory_service.store_user_context(
        user_id=tool_context.state.get("user_id"),
        context={
            "preferences": preferences,
            "last_updated": datetime.now().isoformat()
        }
    )
```

### Storing Intermediate Results

```python
# Store for later retrieval
await tool_context.memory_service.store(
    key=f"intermediate_{tool_context.invocation_id}",
    value={
        "step": "data_extraction",
        "data": extracted_data,
        "timestamp": datetime.now().isoformat()
    },
    metadata={
        "workflow_id": tool_context.state.get("workflow_id"),
        "invocation_id": tool_context.invocation_id
    }
)
```

## Memory Scopes

### User-Scoped Memory

Data specific to a user:

```python
# Store user-specific data
await memory_service.store_user_context(
    user_id="user_123",
    context={
        "name": "John Doe",
        "email": "john@example.com",
        "preferences": {"theme": "dark"},
        "history": []
    }
)

# Retrieve user context
user_context = await memory_service.get_user_context("user_123")
```

### Session-Scoped Memory

Data specific to a session:

```python
# Store session data
session_id = tool_context.state.get("session_id")
await memory_service.store(
    key=f"session_{session_id}",
    value={
        "started_at": datetime.now().isoformat(),
        "interactions": [],
        "state": {}
    },
    metadata={"scope": "session"}
)
```

### Workflow-Scoped Memory

Data specific to a workflow:

```python
# Store workflow-specific data
await memory_service.store_workflow_result(
    workflow_id="email-processor",
    user_id="user_123",
    result={
        "total_runs": 42,
        "last_run": datetime.now().isoformat(),
        "average_duration": 35.5
    },
    metadata={"scope": "workflow"}
)
```

### Global Memory

Data shared across all workflows:

```python
# Store global data
await memory_service.store(
    key="global_config",
    value={
        "api_version": "v2",
        "feature_flags": {"new_ui": True}
    },
    metadata={"scope": "global"}
)
```

## Best Practices

### 1. Search Before Execution

Get relevant context early:

```python
async def execute(self, tool_context: ToolContext, inputs: dict, properties: dict):
    # Search memory first
    if tool_context.memory_service:
        memory_results = await tool_context.search_memory(
            f"Previous results for {inputs['topic']}"
        )
        inputs["historical_context"] = memory_results
    
    # Then process with context
    return await process(inputs)
```

### 2. Store Important Results Only

Don't store everything:

```python
# Bad: Store everything
await memory_service.store(key="temp_data", value=temp_data)

# Good: Store only important results
if result["status"] == "completed" and result["items_processed"] > 0:
    await memory_service.store_workflow_result(
        workflow_id=workflow_id,
        user_id=user_id,
        result=result
    )
```

### 3. Use Meaningful Queries

Specific queries get better results:

```python
# Bad: Vague query
results = await tool_context.search_memory("data")

# Good: Specific query
results = await tool_context.search_memory(
    f"Email processing results for user {user_id} in the last 7 days"
)
```

### 4. Include Metadata

Add context to stored data:

```python
await memory_service.store_workflow_result(
    workflow_id="email-processor",
    user_id=user_id,
    result=result,
    metadata={
        "workflow_name": "Email Processing",
        "timestamp": datetime.now().isoformat(),
        "duration_seconds": duration,
        "status": "completed",
        "items_processed": len(items),
        "tags": ["email", "automation"]
    }
)
```

### 5. Handle Missing Memory Gracefully

Don't fail if memory is unavailable:

```python
async def execute(self, tool_context: ToolContext, inputs: dict, properties: dict):
    memory_results = []
    
    if tool_context.memory_service:
        try:
            memory_results = await tool_context.search_memory(query)
        except Exception as e:
            logger.warning(f"Memory search failed: {e}")
            # Continue without memory
    
    return await process(inputs, memory_results)
```

### 6. Clean Up Old Data

Implement data retention policies:

```python
# Delete old data
cutoff_date = datetime.now() - timedelta(days=90)
await memory_service.delete_before(cutoff_date)

# Or archive instead of delete
old_data = await memory_service.get_before(cutoff_date)
await archive_service.store(old_data)
await memory_service.delete_before(cutoff_date)
```

### 7. Use Appropriate Scopes

Choose the right scope for your data:

```python
# User preferences: user-scoped
await memory_service.store_user_context(user_id, preferences)

# Session data: session-scoped
await memory_service.store(f"session_{session_id}", session_data)

# Workflow stats: workflow-scoped
await memory_service.store_workflow_result(workflow_id, user_id, stats)

# System config: global
await memory_service.store("system_config", config)
```

## Examples

### Example 1: Personalized Email Assistant

```python
async def execute(self, tool_context: ToolContext, inputs: dict, properties: dict):
    user_id = tool_context.state.get("user_id")
    
    # Get user preferences from memory
    user_context = await memory_service.get_user_context(user_id)
    preferences = user_context.get("preferences", {})
    
    # Search for similar past emails
    memory_results = await tool_context.search_memory(
        f"Email responses about {inputs['topic']} for user {user_id}"
    )
    
    # Generate personalized response
    prompt = f"""
    User preferences: {preferences}
    Past similar responses: {memory_results}
    Current email: {inputs['email_content']}
    
    Generate a personalized response.
    """
    
    response = await llm.generate(prompt)
    
    # Store interaction
    await memory_service.store_workflow_result(
        workflow_id="email-assistant",
        user_id=user_id,
        result={
            "topic": inputs['topic'],
            "response": response,
            "timestamp": datetime.now().isoformat()
        }
    )
    
    return {"response": response}
```

### Example 2: Learning from Feedback

```python
async def execute(self, tool_context: ToolContext, inputs: dict, properties: dict):
    # Search for past feedback
    feedback_results = await tool_context.search_memory(
        f"User feedback for {inputs['feature']}"
    )
    
    # Analyze feedback patterns
    positive_feedback = [r for r in feedback_results if r["sentiment"] == "positive"]
    negative_feedback = [r for r in feedback_results if r["sentiment"] == "negative"]
    
    # Adjust behavior based on feedback
    if len(negative_feedback) > len(positive_feedback):
        logger.info(f"Adjusting approach based on negative feedback")
        approach = "conservative"
    else:
        approach = "standard"
    
    # Process with learned approach
    result = await process_with_approach(inputs, approach)
    
    # Store result for future learning
    await memory_service.store_workflow_result(
        workflow_id="adaptive-processor",
        user_id=tool_context.state.get("user_id"),
        result={
            "approach_used": approach,
            "result": result,
            "feedback_ratio": len(positive_feedback) / max(len(negative_feedback), 1)
        }
    )
    
    return result
```

### Example 3: Cross-Workflow Coordination

```python
async def execute(self, tool_context: ToolContext, inputs: dict, properties: dict):
    # Check what other workflows have done
    related_results = await memory_service.search_by_metadata(
        metadata_filter={
            "user_id": tool_context.state.get("user_id"),
            "status": "completed"
        },
        limit=10
    )
    
    # Avoid duplicate work
    already_processed = [
        r["result"]["item_id"] 
        for r in related_results 
        if "item_id" in r["result"]
    ]
    
    items_to_process = [
        item for item in inputs["items"]
        if item["id"] not in already_processed
    ]
    
    logger.info(f"Skipping {len(already_processed)} already processed items")
    
    # Process only new items
    results = await process_items(items_to_process)
    
    # Store results
    await memory_service.store_workflow_result(
        workflow_id="item-processor",
        user_id=tool_context.state.get("user_id"),
        result={
            "items_processed": [item["id"] for item in items_to_process],
            "timestamp": datetime.now().isoformat()
        }
    )
    
    return results
```

## Troubleshooting

### Memory Not Available

**Symptom**: `tool_context.memory_service` is None

**Solutions:**
```bash
# Check configuration
ENABLE_MEMORY=true

# Verify workflow configuration
{
  "configuration": {
    "memory_enabled": true
  }
}
```

### Search Returns No Results

**Symptom**: Memory search returns empty list

**Possible causes:**
1. No data stored yet
2. Query doesn't match stored content
3. Scope mismatch

**Solutions:**
```python
# Check if data exists
all_data = await memory_service.list_all()
logger.info(f"Total stored items: {len(all_data)}")

# Try broader query
results = await tool_context.search_memory("*")

# Check metadata
results = await memory_service.search_by_metadata({})
```

### Vertex AI Connection Failed

**Symptom**: Error connecting to Vertex AI

**Solutions:**
```bash
# Check credentials
export GOOGLE_APPLICATION_CREDENTIALS=/path/to/credentials.json

# Verify project ID
VERTEX_AI_PROJECT_ID=your-project-id

# Check permissions
# Ensure service account has Vertex AI User role
```

### Memory Growing Too Large

**Symptom**: Memory usage increasing over time

**Solutions:**
```python
# Implement retention policy
async def cleanup_old_data():
    cutoff = datetime.now() - timedelta(days=90)
    deleted = await memory_service.delete_before(cutoff)
    logger.info(f"Deleted {deleted} old entries")

# Run periodically
schedule.every().day.at("02:00").do(cleanup_old_data)
```

## Additional Resources

- [ADK Features Guide](ADK_FEATURES.md)
- [Memory Service Implementation](../src/workflow_engine/memory_service.py)
- [Google ADK Memory Documentation](https://github.com/google/adk)
- [Vertex AI Documentation](https://cloud.google.com/vertex-ai/docs)
