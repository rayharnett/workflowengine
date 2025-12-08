# Callbacks System

This guide documents the callback system in the ADK Workflow Engine, which provides hooks for validation, filtering, and processing at multiple points in the execution flow.

## Table of Contents

1. [Overview](#overview)
2. [Callback Types](#callback-types)
3. [Configuration](#configuration)
4. [Model Callbacks](#model-callbacks)
5. [Tool Callbacks](#tool-callbacks)
6. [Agent Callbacks](#agent-callbacks)
7. [Content Filtering](#content-filtering)
8. [Custom Callbacks](#custom-callbacks)
9. [Best Practices](#best-practices)
10. [Examples](#examples)

## Overview

Callbacks are functions executed at specific points during workflow execution, enabling:

- **Content filtering**: Block inappropriate prompts before LLM requests
- **Response sanitization**: Clean or modify LLM responses
- **Argument validation**: Verify tool arguments before execution
- **Result post-processing**: Transform tool results
- **Logging and monitoring**: Track execution at multiple points
- **Custom business logic**: Implement organization-specific rules

### Callback Execution Flow

```
User Input
    ↓
before_agent_callback
    ↓
before_model_callback → LLM Request → after_model_callback
    ↓
before_tool_callback → Tool Execution → after_tool_callback
    ↓
after_agent_callback
    ↓
Result
```

## Callback Types

### Model Callbacks

Execute before and after LLM requests:

- **before_model_callback**: Inspect/modify prompts, implement content filtering
- **after_model_callback**: Sanitize/format responses

### Tool Callbacks

Execute before and after tool execution:

- **before_tool_callback**: Validate arguments, check permissions
- **after_tool_callback**: Post-process results, log outcomes

### Agent Callbacks

Execute before and after agent execution:

- **before_agent_callback**: Pre-process agent input
- **after_agent_callback**: Post-process agent output

## Configuration

### Global Configuration

Enable callbacks globally in `.env`:

```bash
ENABLE_CONTENT_FILTERING=true
CALLBACK_CONFIG=config/callbacks.json
```

### Per-Workflow Configuration

Configure callbacks in workflow definitions:

```json
{
  "name": "filtered-workflow",
  "configuration": {
    "content_filtering_enabled": true,
    "callback_config": {
      "enable_model_callbacks": true,
      "enable_tool_callbacks": true,
      "enable_agent_callbacks": false
    }
  }
}
```

### Callback Configuration File

Define callback behavior in `config/callbacks.json`:

```json
{
  "content_filtering": {
    "enabled": true,
    "policy_file": "config/content_policy.json",
    "block_on_violation": true,
    "log_violations": true
  },
  "tool_validation": {
    "enabled": true,
    "strict_mode": false,
    "validate_schemas": true
  },
  "logging": {
    "log_all_callbacks": true,
    "log_level": "INFO"
  }
}
```

## Model Callbacks

### before_model_callback

Executed before every LLM request:

```python
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.genai import types
from typing import Optional

async def before_model_callback(
    callback_context: CallbackContext,
    llm_request: LlmRequest
) -> Optional[LlmResponse]:
    """
    Inspect and potentially modify LLM requests.
    
    Return None to allow request to proceed.
    Return LlmResponse to override and skip LLM call.
    """
    # Extract prompt
    prompt = llm_request.contents[-1].parts[0].text
    
    # Content filtering
    if contains_forbidden_content(prompt):
        logger.warning(f"Blocked prompt: {prompt[:50]}...")
        return LlmResponse(
            contents=[types.Content(
                parts=[types.Part(text="Request blocked by content policy")]
            )]
        )
    
    # Modify prompt (optional)
    if needs_modification(prompt):
        modified_prompt = modify_prompt(prompt)
        llm_request.contents[-1].parts[0].text = modified_prompt
    
    # Log request
    logger.info(f"LLM request: {prompt[:100]}...")
    
    # Allow request to proceed
    return None
```

### after_model_callback

Executed after every LLM response:

```python
async def after_model_callback(
    callback_context: CallbackContext,
    llm_response: LlmResponse
) -> Optional[LlmResponse]:
    """
    Inspect and potentially modify LLM responses.
    
    Return None to use original response.
    Return LlmResponse to override with modified response.
    """
    # Extract response text
    response_text = llm_response.contents[0].parts[0].text
    
    # Sanitize response
    sanitized = sanitize_response(response_text)
    
    if sanitized != response_text:
        logger.info("Response sanitized")
        return LlmResponse(
            contents=[types.Content(
                parts=[types.Part(text=sanitized)]
            )]
        )
    
    # Log response
    logger.info(f"LLM response: {response_text[:100]}...")
    
    # Use original response
    return None
```

## Tool Callbacks

### before_tool_callback

Executed before every tool execution:

```python
from google.adk.tools import ToolContext
from typing import Dict, Any, Optional

async def before_tool_callback(
    tool_context: ToolContext,
    tool_name: str,
    args: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    """
    Validate and potentially modify tool arguments.
    
    Return None to allow execution with original args.
    Return dict to override with modified args.
    Raise exception to prevent execution.
    """
    # Log tool call
    logger.info(f"Tool call: {tool_name} with args: {args}")
    
    # Validate arguments
    if not validate_tool_args(tool_name, args):
        raise ValueError(f"Invalid arguments for {tool_name}")
    
    # Check permissions
    if not has_permission(tool_context, tool_name):
        raise PermissionError(f"No permission to execute {tool_name}")
    
    # Modify arguments (optional)
    if needs_sanitization(args):
        sanitized_args = sanitize_args(args)
        return sanitized_args
    
    # Use original arguments
    return None
```

### after_tool_callback

Executed after every tool execution:

```python
async def after_tool_callback(
    tool_context: ToolContext,
    tool_name: str,
    result: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    """
    Post-process tool results.
    
    Return None to use original result.
    Return dict to override with modified result.
    """
    # Log result
    logger.info(f"Tool {tool_name} result: {result}")
    
    # Post-process result
    if needs_formatting(result):
        formatted = format_result(result)
        return formatted
    
    # Filter sensitive data
    if contains_sensitive_data(result):
        filtered = filter_sensitive_data(result)
        return filtered
    
    # Use original result
    return None
```

## Agent Callbacks

### before_agent_callback

Executed before agent execution:

```python
async def before_agent_callback(
    callback_context: CallbackContext
) -> Optional[types.Content]:
    """
    Pre-process agent input.
    
    Return None to use original input.
    Return Content to override input.
    """
    # Log agent execution
    logger.info(f"Agent {callback_context.agent_name} starting")
    
    # Modify input (optional)
    # Return None to use original
    return None
```

### after_agent_callback

Executed after agent execution:

```python
async def after_agent_callback(
    callback_context: CallbackContext,
    content: types.Content
) -> Optional[types.Content]:
    """
    Post-process agent output.
    
    Return None to use original output.
    Return Content to override output.
    """
    # Log agent completion
    logger.info(f"Agent {callback_context.agent_name} completed")
    
    # Post-process output (optional)
    # Return None to use original
    return None
```

## Content Filtering

### ContentFilter Class

The `ContentFilter` class implements content policy validation:

```python
from src.workflow_engine.content_filter import ContentFilter

# Initialize with policy
content_filter = ContentFilter(policy_config={
    "forbidden_keywords": ["spam", "scam", "phishing"],
    "forbidden_patterns": [r"\b\d{16}\b"],  # Credit card numbers
    "max_prompt_length": 10000,
    "block_on_violation": True
})

# Check prompt
is_valid, error_message = content_filter.check_prompt(prompt)
if not is_valid:
    logger.warning(f"Content policy violation: {error_message}")
    # Block or modify prompt

# Sanitize response
sanitized = content_filter.sanitize_response(response)
```

### Content Policy Configuration

Define policies in `config/content_policy.json`:

```json
{
  "forbidden_keywords": [
    "spam",
    "scam",
    "phishing",
    "malware"
  ],
  "forbidden_patterns": [
    "\\b\\d{16}\\b",
    "\\b\\d{3}-\\d{2}-\\d{4}\\b"
  ],
  "max_prompt_length": 10000,
  "max_response_length": 50000,
  "block_on_violation": true,
  "sanitization_rules": [
    {
      "pattern": "\\b\\d{16}\\b",
      "replacement": "[REDACTED_CARD]"
    },
    {
      "pattern": "\\b\\d{3}-\\d{2}-\\d{4}\\b",
      "replacement": "[REDACTED_SSN]"
    }
  ]
}
```

### Implementing Custom Filters

```python
class CustomContentFilter:
    def __init__(self, config: dict):
        self.config = config
    
    def check_prompt(self, prompt: str) -> tuple[bool, Optional[str]]:
        # Check length
        if len(prompt) > self.config.get("max_prompt_length", 10000):
            return False, "Prompt too long"
        
        # Check forbidden keywords
        for keyword in self.config.get("forbidden_keywords", []):
            if keyword.lower() in prompt.lower():
                return False, f"Forbidden keyword: {keyword}"
        
        # Check patterns
        import re
        for pattern in self.config.get("forbidden_patterns", []):
            if re.search(pattern, prompt):
                return False, f"Forbidden pattern detected"
        
        return True, None
    
    def sanitize_response(self, response: str) -> str:
        import re
        sanitized = response
        
        for rule in self.config.get("sanitization_rules", []):
            pattern = rule["pattern"]
            replacement = rule["replacement"]
            sanitized = re.sub(pattern, replacement, sanitized)
        
        return sanitized
```

## Custom Callbacks

### Registering Custom Callbacks

```python
from src.workflow_engine.callback_manager import CallbackManager

# Create callback manager
callback_manager = CallbackManager(config)

# Register custom callbacks
callback_manager.register_before_model(custom_before_model)
callback_manager.register_after_model(custom_after_model)
callback_manager.register_before_tool(custom_before_tool)
callback_manager.register_after_tool(custom_after_tool)

# Use with agent
agent = create_agent(
    name="my-agent",
    tools=[...],
    callbacks={
        "before_model": callback_manager.before_model_callback,
        "after_model": callback_manager.after_model_callback,
        "before_tool": callback_manager.before_tool_callback,
        "after_tool": callback_manager.after_tool_callback
    }
)
```

### Example: Rate Limiting Callback

```python
from collections import defaultdict
from datetime import datetime, timedelta

class RateLimitCallback:
    def __init__(self, max_requests_per_minute: int = 60):
        self.max_requests = max_requests_per_minute
        self.requests = defaultdict(list)
    
    async def before_model_callback(
        self,
        callback_context: CallbackContext,
        llm_request: LlmRequest
    ) -> Optional[LlmResponse]:
        user_id = callback_context.state.get("user_id", "anonymous")
        now = datetime.now()
        
        # Clean old requests
        cutoff = now - timedelta(minutes=1)
        self.requests[user_id] = [
            ts for ts in self.requests[user_id] if ts > cutoff
        ]
        
        # Check rate limit
        if len(self.requests[user_id]) >= self.max_requests:
            logger.warning(f"Rate limit exceeded for user {user_id}")
            return LlmResponse(
                contents=[types.Content(
                    parts=[types.Part(text="Rate limit exceeded. Please try again later.")]
                )]
            )
        
        # Record request
        self.requests[user_id].append(now)
        return None
```

### Example: Logging Callback

```python
class LoggingCallback:
    async def before_tool_callback(
        self,
        tool_context: ToolContext,
        tool_name: str,
        args: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        logger.info(
            f"Tool execution started",
            extra={
                "tool_name": tool_name,
                "invocation_id": tool_context.invocation_id,
                "agent_name": tool_context.agent_name,
                "args": args
            }
        )
        return None
    
    async def after_tool_callback(
        self,
        tool_context: ToolContext,
        tool_name: str,
        result: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        logger.info(
            f"Tool execution completed",
            extra={
                "tool_name": tool_name,
                "invocation_id": tool_context.invocation_id,
                "result_keys": list(result.keys())
            }
        )
        return None
```

## Best Practices

### 1. Keep Callbacks Fast

Callbacks are in the critical path - keep them lightweight:

```python
# Bad: Slow callback
async def before_model_callback(context, request):
    # Don't do expensive operations
    await slow_database_query()
    await external_api_call()
    return None

# Good: Fast callback
async def before_model_callback(context, request):
    # Quick validation only
    if len(request.contents[-1].parts[0].text) > 10000:
        return error_response("Prompt too long")
    return None
```

### 2. Handle Errors Gracefully

Don't crash the workflow:

```python
async def before_tool_callback(tool_context, tool_name, args):
    try:
        validate_args(args)
        return None
    except Exception as e:
        logger.error(f"Validation error: {e}")
        # Return error result instead of crashing
        return {"error": str(e)}
```

### 3. Log Important Decisions

Record why content was filtered or modified:

```python
async def before_model_callback(context, request):
    prompt = request.contents[-1].parts[0].text
    
    if contains_forbidden_content(prompt):
        logger.warning(
            "Content policy violation",
            extra={
                "prompt_preview": prompt[:100],
                "violation_type": "forbidden_keyword",
                "invocation_id": context.invocation_id
            }
        )
        return blocked_response()
    
    return None
```

### 4. Return None to Continue

Only return a value to override behavior:

```python
# Bad: Always returning something
async def after_model_callback(context, response):
    return response  # Unnecessary

# Good: Return None unless modifying
async def after_model_callback(context, response):
    if needs_modification(response):
        return modified_response
    return None  # Use original
```

### 5. Use Context Information

Leverage context for better decisions:

```python
async def before_tool_callback(tool_context, tool_name, args):
    # Use invocation_id for tracing
    logger.info(f"Tool {tool_name} invocation {tool_context.invocation_id}")
    
    # Use agent_name for permissions
    if tool_context.agent_name not in allowed_agents:
        raise PermissionError(f"Agent {tool_context.agent_name} not allowed")
    
    # Use state for context
    user_role = tool_context.state.get("user_role", "guest")
    if user_role == "guest" and tool_name in restricted_tools:
        raise PermissionError("Guests cannot use this tool")
    
    return None
```

### 6. Test Callbacks Independently

Write unit tests for callback logic:

```python
import pytest

@pytest.mark.asyncio
async def test_content_filter():
    callback = ContentFilterCallback(policy)
    
    # Test forbidden content
    request = create_request("This is spam content")
    response = await callback.before_model_callback(None, request)
    assert response is not None  # Should block
    
    # Test allowed content
    request = create_request("This is normal content")
    response = await callback.before_model_callback(None, request)
    assert response is None  # Should allow
```

## Examples

### Example 1: Complete Callback Setup

```python
from src.workflow_engine.callback_manager import CallbackManager
from src.workflow_engine.content_filter import ContentFilter

# Initialize content filter
content_filter = ContentFilter(policy_config={
    "forbidden_keywords": ["spam", "scam"],
    "max_prompt_length": 10000
})

# Initialize callback manager
callback_manager = CallbackManager(config={
    "content_filtering_enabled": True,
    "tool_validation_enabled": True
})

# Set content filter
callback_manager.content_filter = content_filter

# Create agent with callbacks
agent = create_agent(
    name="filtered-agent",
    tools=[email_tool, data_tool],
    callbacks={
        "before_model": callback_manager.before_model_callback,
        "after_model": callback_manager.after_model_callback,
        "before_tool": callback_manager.before_tool_callback,
        "after_tool": callback_manager.after_tool_callback
    }
)
```

### Example 2: Workflow with Custom Callbacks

See [examples/streaming-workflow.json](../examples/streaming-workflow.json) for a complete example.

## Additional Resources

- [ADK Features Guide](ADK_FEATURES.md)
- [Content Filtering Implementation](../src/workflow_engine/content_filter.py)
- [Callback Manager Implementation](../src/workflow_engine/callback_manager.py)
- [Google ADK Callbacks Documentation](https://github.com/google/adk)
