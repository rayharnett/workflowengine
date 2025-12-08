# Streaming Support

This guide documents streaming support in the ADK Workflow Engine, enabling real-time response delivery from LLM agents.

## Table of Contents

1. [Overview](#overview)
2. [Configuration](#configuration)
3. [How Streaming Works](#how-streaming-works)
4. [Implementation](#implementation)
5. [Examples](#examples)
6. [Best Practices](#best-practices)
7. [Troubleshooting](#troubleshooting)

## Overview

Streaming allows workflows to emit partial LLM responses as they are generated, rather than waiting for the complete response. This provides:

- **Better user experience**: Users see progress immediately
- **Lower perceived latency**: Responses appear faster
- **Real-time feedback**: Users can interrupt if needed
- **Progressive rendering**: UI can display content as it arrives

### When to Use Streaming

**Good use cases:**
- Long-form content generation (articles, reports, emails)
- Interactive chat interfaces
- Real-time analysis and commentary
- Progressive data processing

**Not recommended for:**
- Structured data extraction (JSON, CSV)
- Short responses (< 100 tokens)
- Workflows requiring complete response before next step
- Batch processing without user interaction

## Configuration

### Global Configuration

Enable streaming globally in `.env`:

```bash
ENABLE_STREAMING=true
```

This enables streaming for all workflows unless overridden.

### Per-Workflow Configuration

Configure streaming in workflow definitions:

```json
{
  "name": "streaming-workflow",
  "configuration": {
    "streaming_enabled": true
  },
  "nodes": [
    {
      "id": "llm-node",
      "type": "llm-prompt",
      "properties": {
        "prompt": "Write a detailed analysis of..."
      }
    }
  ]
}
```

Per-workflow configuration overrides global settings.

### Disabling Streaming

To disable streaming for specific workflows:

```json
{
  "configuration": {
    "streaming_enabled": false
  }
}
```

## How Streaming Works

### Event Stream

When streaming is enabled, the ADK runner returns an async generator of events:

```python
# Non-streaming (old way)
result = await runner.run(agent, user_message)

# Streaming (new way)
async for event in runner.run_async(agent, user_message):
    # Process each event as it arrives
    process_event(event)
```

### Event Types

Events in the stream can be:

1. **Partial events** (`event.partial == True`): Streaming chunks
2. **Complete events** (`event.is_final_response() == True`): Final response
3. **Action events**: State changes, artifact updates, transfers

### Event Processing Flow

```
User Message
     ↓
Agent Processing
     ↓
Event Stream:
  - Partial Event 1 (chunk: "The")
  - Partial Event 2 (chunk: " analysis")
  - Partial Event 3 (chunk: " shows...")
  - State Delta Event (state updated)
  - Final Event (complete response)
     ↓
Workflow Result
```

## Implementation

### StreamingManager

The `StreamingManager` class handles streaming logic:

```python
from src.workflow_engine.streaming_manager import StreamingManager

streaming_manager = StreamingManager()

# Stream events with callback
async def on_chunk(text: str):
    print(text, end="", flush=True)

final_event = await streaming_manager.stream_events(
    events=runner.run_async(agent, message),
    on_chunk=on_chunk
)
```

### EventProcessor Integration

The `EventProcessor` automatically handles streaming:

```python
from src.workflow_engine.event_processor import EventProcessor

event_processor = EventProcessor(workflow_engine)

# Process event stream (handles both streaming and non-streaming)
async for event in event_processor.process_event_stream(events):
    if event.partial:
        # Emit streaming chunk
        emit_chunk(event.content)
    
    if event.is_final_response():
        # Emit final response
        emit_final(event.content)
```

### Detecting Streaming Chunks

```python
def is_streaming_chunk(event: Event) -> bool:
    """Check if event is a partial streaming response"""
    return event.partial and not event.is_final_response()
```

### Accumulating Text

```python
accumulated_text = ""

async for event in events:
    if event.partial:
        # Extract text from event
        if event.content and event.content.parts:
            chunk = event.content.parts[0].text
            accumulated_text += chunk
            yield chunk
    
    if event.is_final_response():
        # Final response available
        final_text = accumulated_text
```

## Examples

### Example 1: Simple Streaming Workflow

```json
{
  "name": "article-writer",
  "configuration": {
    "streaming_enabled": true
  },
  "nodes": [
    {
      "id": "write-article",
      "type": "llm-prompt",
      "properties": {
        "prompt": "Write a comprehensive article about {{topic}}",
        "temperature": 0.7,
        "max_tokens": 2000
      }
    }
  ],
  "edges": []
}
```

### Example 2: Streaming with State Updates

```json
{
  "name": "progressive-analysis",
  "configuration": {
    "streaming_enabled": true
  },
  "nodes": [
    {
      "id": "analyze",
      "type": "llm-prompt",
      "properties": {
        "prompt": "Analyze the following data and provide insights: {{data}}"
      }
    },
    {
      "id": "store-result",
      "type": "data-store",
      "properties": {
        "key": "analysis_result",
        "value": "{{analyze.output}}"
      }
    }
  ],
  "edges": [
    {"from": "analyze", "to": "store-result"}
  ]
}
```

### Example 3: Python Client with Streaming

```python
import asyncio
from src.workflow_engine import WorkflowEngine

async def run_streaming_workflow():
    engine = WorkflowEngine(config)
    
    # Callback for streaming chunks
    def on_chunk(chunk: str):
        print(chunk, end="", flush=True)
    
    # Execute workflow with streaming
    result = await engine.execute_workflow(
        workflow_id="article-writer",
        inputs={"topic": "AI in Healthcare"},
        streaming_callback=on_chunk
    )
    
    print("\n\nFinal result:", result)

asyncio.run(run_streaming_workflow())
```

### Example 4: Web API with Server-Sent Events

```python
from fastapi import FastAPI
from fastapi.responses import StreamingResponse

app = FastAPI()

@app.post("/workflow/{workflow_id}/stream")
async def stream_workflow(workflow_id: str, inputs: dict):
    async def event_generator():
        async for event in engine.execute_workflow_stream(workflow_id, inputs):
            if event.partial:
                # Send streaming chunk
                yield f"data: {event.content}\n\n"
            
            if event.is_final_response():
                # Send final event
                yield f"data: [DONE]\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream"
    )
```

## Best Practices

### 1. Buffer Management

Don't accumulate unlimited text in memory:

```python
# Bad: Unlimited accumulation
accumulated = ""
async for event in events:
    accumulated += event.content  # Can grow unbounded

# Good: Use a bounded buffer or write to disk
from collections import deque
buffer = deque(maxlen=1000)  # Keep last 1000 chunks

async for event in events:
    if event.partial:
        buffer.append(event.content)
```

### 2. Error Handling

Handle streaming errors gracefully:

```python
try:
    async for event in events:
        if event.partial:
            yield event.content
except Exception as e:
    logger.error(f"Streaming error: {e}")
    yield "[Error: Streaming interrupted]"
```

### 3. Backpressure

Handle slow consumers:

```python
import asyncio

async def stream_with_backpressure(events, max_queue_size=10):
    queue = asyncio.Queue(maxsize=max_queue_size)
    
    async def producer():
        async for event in events:
            await queue.put(event)  # Blocks if queue full
        await queue.put(None)  # Signal completion
    
    async def consumer():
        while True:
            event = await queue.get()
            if event is None:
                break
            yield event
    
    producer_task = asyncio.create_task(producer())
    async for event in consumer():
        yield event
    await producer_task
```

### 4. Timeout Handling

Set timeouts for streaming operations:

```python
import asyncio

async def stream_with_timeout(events, timeout_seconds=30):
    try:
        async with asyncio.timeout(timeout_seconds):
            async for event in events:
                yield event
    except asyncio.TimeoutError:
        logger.error("Streaming timeout exceeded")
        yield "[Error: Timeout]"
```

### 5. Progress Indicators

Provide progress feedback:

```python
chunk_count = 0
start_time = time.time()

async for event in events:
    if event.partial:
        chunk_count += 1
        if chunk_count % 10 == 0:
            elapsed = time.time() - start_time
            logger.info(f"Streamed {chunk_count} chunks in {elapsed:.2f}s")
        yield event.content
```

### 6. Graceful Degradation

Fall back to non-streaming if needed:

```python
async def execute_with_fallback(workflow, inputs):
    if workflow.configuration.streaming_enabled:
        try:
            async for event in stream_workflow(workflow, inputs):
                yield event
        except StreamingNotSupportedError:
            logger.warning("Streaming not supported, falling back to buffered mode")
            result = await execute_buffered(workflow, inputs)
            yield result
    else:
        result = await execute_buffered(workflow, inputs)
        yield result
```

## Troubleshooting

### Streaming Not Working

**Symptom**: No partial events received, only final response

**Possible causes:**
1. Streaming not enabled in configuration
2. LLM provider doesn't support streaming
3. Network buffering preventing chunks from arriving

**Solutions:**
```bash
# Check configuration
ENABLE_STREAMING=true

# Verify workflow configuration
{
  "configuration": {
    "streaming_enabled": true
  }
}

# Check LLM provider supports streaming
# (Most OpenAI-compatible APIs support streaming)
```

### Chunks Arriving in Large Batches

**Symptom**: Chunks arrive in groups rather than individually

**Cause**: Network or proxy buffering

**Solutions:**
- Disable buffering in reverse proxies (nginx, etc.)
- Use HTTP/2 for better streaming support
- Reduce chunk size in LLM configuration

### Memory Issues with Long Responses

**Symptom**: Memory usage grows during streaming

**Cause**: Accumulating all chunks in memory

**Solutions:**
```python
# Don't accumulate everything
# Bad:
all_text = ""
async for event in events:
    all_text += event.content

# Good: Process and discard
async for event in events:
    process_chunk(event.content)  # Process immediately
    # Don't store unless needed
```

### Incomplete Responses

**Symptom**: Streaming stops before completion

**Causes:**
1. Network timeout
2. LLM max_tokens reached
3. Error in event processing

**Solutions:**
```python
# Add timeout handling
async with asyncio.timeout(60):
    async for event in events:
        yield event

# Check for completion
if not event.is_final_response():
    logger.warning("Stream ended without final response")
```

### Client Disconnection

**Symptom**: Client disconnects but streaming continues

**Solution:**
```python
# Check client connection
async def stream_with_disconnect_check(events, client_connected):
    async for event in events:
        if not client_connected():
            logger.info("Client disconnected, stopping stream")
            break
        yield event
```

## Performance Considerations

### Latency

- **First chunk latency**: Time to first partial event (typically 100-500ms)
- **Inter-chunk latency**: Time between chunks (typically 10-50ms)
- **Total latency**: Time to final response (depends on response length)

### Throughput

- **Chunks per second**: Typically 20-100 chunks/second
- **Tokens per second**: Typically 50-200 tokens/second (model dependent)

### Resource Usage

- **Memory**: Minimal if chunks are processed immediately
- **CPU**: Low overhead for event processing
- **Network**: Sustained connection for duration of streaming

## Additional Resources

- [ADK Features Guide](ADK_FEATURES.md)
- [Event Processing Documentation](ADK_FEATURES.md#event-processing)
- [Example Workflows](../examples/streaming-workflow.json)
- [Google ADK Documentation](https://github.com/google/adk)
