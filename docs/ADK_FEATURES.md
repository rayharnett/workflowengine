# ADK Features Guide

This guide documents how the ADK Workflow Engine leverages Google's Agent Development Kit (ADK) capabilities.

## Table of Contents

1. [Overview](#overview)
2. [Context System](#context-system)
3. [Event Processing](#event-processing)
4. [Workflow Agents](#workflow-agents)
5. [Multi-Agent Systems](#multi-agent-systems)
6. [Callbacks](#callbacks)
7. [Memory Integration](#memory-integration)
8. [Authentication Flows](#authentication-flows)
9. [Best Practices](#best-practices)

## Overview

The ADK Workflow Engine is built on Google's Agent Development Kit, which provides a comprehensive framework for building AI agent systems. The engine uses ADK's core features to enable:

- **Context-based state management**: Automatic tracking of state and artifact changes
- **Event-driven architecture**: Processing all agent interactions as events
- **Built-in workflow agents**: Sequential, parallel, and loop orchestration
- **Multi-agent coordination**: Agent transfer and hierarchical agent systems
- **Streaming support**: Real-time response streaming
- **Callback system**: Guardrails and validation at multiple points
- **Memory service**: Cross-session context persistence
- **Authentication flows**: Secure credential management

## Context System

### ToolContext

Every node executor receives a `ToolContext` object that provides access to:

```python
from google.adk.tools import ToolContext

async def execute(self, tool_context: ToolContext, inputs: dict, properties: dict):
    # State management
    value = tool_context.state.get("key")
    tool_context.state["key"] = "new_value"  # Automatically tracked
    
    # Artifact operations
    await tool_context.save_artifact("filename.pdf", binary_data)
    data = await tool_context.load_artifact("filename.pdf")
    artifacts = await tool_context.list_artifacts()
    
    # Memory search
    if tool_context.memory_service:
        results = await tool_context.search_memory("query")
    
    # Authentication
    if not tool_context.state.get("credentials"):
        auth_config = AuthConfig(...)
        tool_context.request_credential(auth_config)
    
    # Tracking information
    logger.info(f"Invocation ID: {tool_context.invocation_id}")
    logger.info(f"Agent name: {tool_context.agent_name}")
```

### State Management

ADK automatically tracks state changes when you use `context.state`:

```python
# This assignment is tracked in event.actions.state_delta
tool_context.state["user_email"] = "user@example.com"
tool_context.state["processed_count"] = 5

# Reading state
email = tool_context.state.get("user_email")
count = tool_context.state.get("processed_count", 0)
```

### Artifact Management

Binary data (PDFs, images, etc.) should be managed through context methods:

```python
# Save artifact
from google.genai.types import Part
part = Part.from_bytes(pdf_bytes, mime_type="application/pdf")
await tool_context.save_artifact("report.pdf", part)

# Load artifact
part = await tool_context.load_artifact("report.pdf")
pdf_bytes = part.inline_data.data

# List artifacts
artifacts = await tool_context.list_artifacts()
for artifact_id in artifacts:
    logger.info(f"Found artifact: {artifact_id}")
```

## Event Processing

### Event Types

ADK generates events for all agent interactions:

- **User message events**: User input to the agent
- **Agent reply events**: Agent responses
- **Tool call events**: Tool execution
- **State change events**: State modifications
- **Error events**: Execution errors

### Event Actions

Events contain actions that signal important occurrences:

```python
from google.adk.events import Event

async def process_event(event: Event):
    # State changes
    if event.actions.state_delta:
        logger.info(f"State changed: {event.actions.state_delta}")
    
    # Artifact changes
    if event.actions.artifact_delta:
        logger.info(f"Artifact changed: {event.actions.artifact_delta}")
    
    # Agent transfer
    if event.actions.transfer_to_agent:
        target_agent = event.actions.transfer_to_agent
        logger.info(f"Transferring to agent: {target_agent}")
    
    # Loop termination
    if event.actions.escalate:
        logger.info("Escalate signal received, terminating loop")
    
    # Summarization control
    if event.actions.skip_summarization:
        logger.info("Skipping summarization for this tool result")
```

### Streaming Events

Events can be partial (streaming) or final:

```python
async for event in runner.run_async(agent, user_message):
    if event.partial:
        # Streaming chunk
        print(event.content, end="", flush=True)
    
    if event.is_final_response():
        # Complete response
        print("\n[Final response received]")
```

## Workflow Agents

ADK provides built-in agents for common orchestration patterns, replacing custom flow control code.

### SequentialAgent

Executes child agents in sequence:

```python
from google.adk.agents import SequentialAgent

# Create child agents
agent1 = create_agent("step1", tools=[tool1])
agent2 = create_agent("step2", tools=[tool2])
agent3 = create_agent("step3", tools=[tool3])

# Create sequential workflow
workflow_agent = SequentialAgent(
    name="sequential_workflow",
    agents=[agent1, agent2, agent3],
    model=model
)

# Execute - agents run in order
result = await runner.run_async(workflow_agent, "Start workflow")
```

### ParallelAgent

Executes child agents concurrently:

```python
from google.adk.agents import ParallelAgent

# Create child agents
agent1 = create_agent("branch1", tools=[tool1])
agent2 = create_agent("branch2", tools=[tool2])
agent3 = create_agent("branch3", tools=[tool3])

# Create parallel workflow
workflow_agent = ParallelAgent(
    name="parallel_workflow",
    agents=[agent1, agent2, agent3],
    model=model
)

# Execute - agents run concurrently
result = await runner.run_async(workflow_agent, "Start parallel execution")
```

### LoopAgent

Repeats execution based on conditions:

```python
from google.adk.agents import LoopAgent

# Create agent to repeat
repeated_agent = create_agent("processor", tools=[process_tool])

# Create loop workflow
workflow_agent = LoopAgent(
    name="loop_workflow",
    agent=repeated_agent,
    model=model,
    max_iterations=10
)

# Execute - agent repeats until condition met or max iterations
result = await runner.run_async(workflow_agent, "Process items")
```

The loop terminates when:
- The agent returns `event.actions.escalate = True`
- Maximum iterations reached
- An error occurs

## Multi-Agent Systems

### AgentTool

Wrap agents as tools to enable multi-agent coordination:

```python
from google.adk.tools import AgentTool

# Create specialized agents
email_agent = create_agent("email_specialist", tools=[email_tools])
data_agent = create_agent("data_specialist", tools=[data_tools])

# Wrap as tools
email_tool = AgentTool(agent=email_agent)
data_tool = AgentTool(agent=data_agent)

# Create coordinator agent
coordinator = create_agent(
    "coordinator",
    tools=[email_tool, data_tool]
)

# Coordinator can call specialized agents as tools
result = await runner.run_async(coordinator, "Process email and analyze data")
```

### Agent Transfer

Agents can transfer control to other agents:

```python
# In a tool or callback
def transfer_to_specialist(tool_context: ToolContext):
    # Signal transfer
    tool_context.actions.transfer_to_agent = "specialist_agent"
    return {"status": "transferring"}

# The EventProcessor handles the transfer
async def process_events(events):
    async for event in events:
        if event.actions.transfer_to_agent:
            target = event.actions.transfer_to_agent
            # Transfer control to target agent
            new_agent = get_agent(target)
            # Continue with new agent
```

## Callbacks

ADK provides callback hooks at multiple points in the execution flow. See [CALLBACKS.md](CALLBACKS.md) for detailed documentation.

### Callback Types

- **before_model_callback**: Before LLM request (content filtering)
- **after_model_callback**: After LLM response (sanitization)
- **before_tool_callback**: Before tool execution (validation)
- **after_tool_callback**: After tool execution (post-processing)
- **before_agent_callback**: Before agent execution
- **after_agent_callback**: After agent execution

### Example: Content Filtering

```python
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse

async def before_model_callback(
    callback_context: CallbackContext,
    llm_request: LlmRequest
) -> Optional[LlmResponse]:
    # Check prompt against policy
    prompt = llm_request.contents[-1].parts[0].text
    
    if contains_forbidden_content(prompt):
        # Reject request
        return LlmResponse(
            contents=[Content(parts=[Part(text="Request blocked by content policy")])]
        )
    
    # Allow request to proceed
    return None
```

## Memory Integration

ADK's MemoryService provides long-term context across sessions. See [MEMORY.md](MEMORY.md) for detailed documentation.

### Memory Search

```python
# In a node executor
async def execute(self, tool_context: ToolContext, inputs: dict, properties: dict):
    # Search memory for relevant context
    if tool_context.memory_service:
        query = f"Previous interactions about {inputs['topic']}"
        results = await tool_context.search_memory(query)
        
        # Include memory results in processing
        context = "\n".join([r["content"] for r in results])
        enhanced_input = f"{context}\n\nCurrent request: {inputs['request']}"
```

### Storing Results

```python
# After workflow completion
await memory_service.store_workflow_result(
    workflow_id="email-processor",
    user_id="user123",
    result={
        "summary": "Processed 5 emails",
        "actions_taken": ["replied", "archived"],
        "timestamp": datetime.now().isoformat()
    },
    metadata={
        "workflow_name": "Email Processing",
        "duration_seconds": 45
    }
)
```

## Authentication Flows

ADK provides built-in credential management. See [ADK Authentication](https://github.com/google/adk) for full documentation.

### Requesting Credentials

```python
from google.adk.auth import AuthConfig

async def execute(self, tool_context: ToolContext, inputs: dict, properties: dict):
    # Check if credentials are cached
    api_key = tool_context.state.get("api_key")
    
    if not api_key:
        # Request credentials
        auth_config = AuthConfig(
            credential_type="api_key",
            scope="email_access",
            description="API key for email service"
        )
        
        tool_context.request_credential(auth_config)
        tool_context.actions.requested_auth_configs[tool_context.function_call_id] = auth_config
        
        return {"status": "awaiting_credentials"}
    
    # Use credentials
    email_service = EmailService(api_key=api_key)
    return await email_service.fetch_emails()
```

### Retrieving Credentials

```python
# After user provides credentials
async def handle_auth_response(tool_context: ToolContext, auth_config: AuthConfig):
    credentials = await tool_context.get_auth_response(auth_config)
    
    if credentials:
        # Cache credentials
        tool_context.state["api_key"] = credentials["api_key"]
        logger.info("Credentials cached successfully")
    else:
        logger.error("Failed to retrieve credentials")
```

## Best Practices

### State Management

1. **Always use context.state**: Don't manage state manually
2. **Use descriptive keys**: `tool_context.state["user_email"]` not `tool_context.state["e"]`
3. **Check before reading**: Use `.get()` with defaults
4. **Track important changes**: Log state modifications for debugging

### Artifact Handling

1. **Use appropriate MIME types**: Specify correct content type when saving
2. **Descriptive names**: Use meaningful artifact IDs
3. **Handle missing artifacts**: Check if artifact exists before loading
4. **Clean up**: Remove artifacts when no longer needed

### Event Processing

1. **Process all events**: Don't skip events in the stream
2. **Check event.partial**: Handle streaming chunks appropriately
3. **Use event.is_final_response()**: Identify complete responses correctly
4. **Log event actions**: Track state_delta, artifact_delta, transfers

### Workflow Agents

1. **Use built-in agents**: Prefer SequentialAgent/ParallelAgent over custom code
2. **Keep agents focused**: Each agent should have a clear purpose
3. **Configure properly**: Set appropriate max_iterations for LoopAgent
4. **Handle errors**: Implement error handling in child agents

### Callbacks

1. **Keep callbacks fast**: Don't perform heavy operations
2. **Handle errors gracefully**: Don't crash the workflow
3. **Log decisions**: Record why content was filtered or modified
4. **Return None to continue**: Only return a value to override behavior

### Memory

1. **Search before execution**: Get relevant context early
2. **Store important results**: Don't store everything
3. **Use meaningful queries**: Specific queries get better results
4. **Include metadata**: Add context to stored results

### Authentication

1. **Cache credentials**: Store in state after first retrieval
2. **Handle failures**: Implement retry logic
3. **Clear descriptions**: Help users understand what's needed
4. **Secure storage**: Use ADK's credential caching, don't log credentials

## Additional Resources

- [Google ADK Documentation](https://github.com/google/adk)
- [Streaming Guide](STREAMING.md)
- [Callbacks Guide](CALLBACKS.md)
- [Memory Integration](MEMORY.md)
- [Example Workflows](../examples/README.md)
