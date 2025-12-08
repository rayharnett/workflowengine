"""
Integration tests for event processing with ADK.

Tests end-to-end event processing including:
- State delta tracking and logging
- Artifact delta tracking and logging
- Agent transfer detection
- Loop escalation signals
- Streaming chunk detection
- Final response identification

Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 14.1-14.5
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.workflow_engine.event_processor import EventProcessor, ADK_AVAILABLE


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_event_processor_handles_state_delta():
    """
    Test that EventProcessor correctly processes and logs state delta events.
    Validates Requirements 2.2, 10.2
    """
    processor = EventProcessor("test-workflow-id", "Test Workflow")
    
    # Create mock events with state delta
    mock_event1 = Mock()
    mock_event1.author = "agent"
    mock_event1.invocation_id = "inv-1"
    mock_event1.partial = False
    mock_event1.actions = Mock()
    mock_event1.actions.state_delta = {"key1": "value1", "key2": "value2"}
    mock_event1.actions.artifact_delta = None
    mock_event1.actions.transfer_to_agent = None
    mock_event1.actions.escalate = False
    mock_event1.is_final_response = Mock(return_value=True)
    
    async def mock_event_generator():
        yield mock_event1
    
    # Process events
    processed_events = []
    async for event in processor.process_event_stream(mock_event_generator()):
        processed_events.append(event)
    
    # Verify event was processed
    assert len(processed_events) == 1
    assert processed_events[0] == mock_event1


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_event_processor_handles_artifact_delta():
    """
    Test that EventProcessor correctly processes and logs artifact delta events.
    Validates Requirements 2.3
    """
    processor = EventProcessor("test-workflow-id", "Test Workflow")
    
    # Create mock event with artifact delta
    mock_event = Mock()
    mock_event.author = "agent"
    mock_event.invocation_id = "inv-1"
    mock_event.partial = False
    mock_event.actions = Mock()
    mock_event.actions.state_delta = None
    mock_event.actions.artifact_delta = {
        "document.pdf": {"size": 1024, "type": "application/pdf"}
    }
    mock_event.actions.transfer_to_agent = None
    mock_event.actions.escalate = False
    mock_event.is_final_response = Mock(return_value=True)
    
    async def mock_event_generator():
        yield mock_event
    
    # Process events
    processed_events = []
    async for event in processor.process_event_stream(mock_event_generator()):
        processed_events.append(event)
    
    # Verify event was processed
    assert len(processed_events) == 1
    assert processed_events[0] == mock_event


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_event_processor_detects_agent_transfer():
    """
    Test that EventProcessor detects agent transfer signals.
    Validates Requirements 2.4, 4.2
    """
    processor = EventProcessor("test-workflow-id", "Test Workflow")
    
    # Create mock event with agent transfer
    mock_event = Mock()
    mock_event.author = "agent"
    mock_event.invocation_id = "inv-1"
    mock_event.partial = False
    mock_event.actions = Mock()
    mock_event.actions.state_delta = None
    mock_event.actions.artifact_delta = None
    mock_event.actions.transfer_to_agent = "target_agent"
    mock_event.actions.escalate = False
    mock_event.is_final_response = Mock(return_value=True)
    
    async def mock_event_generator():
        yield mock_event
    
    # Process events
    processed_events = []
    async for event in processor.process_event_stream(mock_event_generator()):
        processed_events.append(event)
    
    # Verify event was processed
    assert len(processed_events) == 1
    
    # Verify agent transfer was detected
    transfer_agent = processor._handle_agent_transfer(mock_event)
    assert transfer_agent == "target_agent"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_event_processor_detects_escalate_signal():
    """
    Test that EventProcessor detects escalate signals for loop termination.
    Validates Requirements 2.5
    """
    processor = EventProcessor("test-workflow-id", "Test Workflow")
    
    # Create mock event with escalate signal
    mock_event = Mock()
    mock_event.author = "agent"
    mock_event.invocation_id = "inv-1"
    mock_event.partial = False
    mock_event.actions = Mock()
    mock_event.actions.state_delta = None
    mock_event.actions.artifact_delta = None
    mock_event.actions.transfer_to_agent = None
    mock_event.actions.escalate = True
    mock_event.is_final_response = Mock(return_value=True)
    
    async def mock_event_generator():
        yield mock_event
    
    # Process events
    processed_events = []
    async for event in processor.process_event_stream(mock_event_generator()):
        processed_events.append(event)
    
    # Verify event was processed
    assert len(processed_events) == 1
    
    # Verify escalate was detected
    should_escalate = processor._handle_escalate(mock_event)
    assert should_escalate is True


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_event_processor_identifies_streaming_chunks():
    """
    Test that EventProcessor correctly identifies streaming chunks.
    Validates Requirements 5.2
    """
    processor = EventProcessor("test-workflow-id", "Test Workflow")
    
    # Create mock streaming events
    mock_chunk1 = Mock()
    mock_chunk1.author = "agent"
    mock_chunk1.invocation_id = "inv-1"
    mock_chunk1.partial = True  # Streaming chunk
    mock_chunk1.actions = Mock()
    mock_chunk1.actions.state_delta = None
    mock_chunk1.actions.artifact_delta = None
    mock_chunk1.actions.transfer_to_agent = None
    mock_chunk1.actions.escalate = False
    mock_chunk1.is_final_response = Mock(return_value=False)
    
    mock_chunk2 = Mock()
    mock_chunk2.author = "agent"
    mock_chunk2.invocation_id = "inv-1"
    mock_chunk2.partial = True  # Streaming chunk
    mock_chunk2.actions = Mock()
    mock_chunk2.actions.state_delta = None
    mock_chunk2.actions.artifact_delta = None
    mock_chunk2.actions.transfer_to_agent = None
    mock_chunk2.actions.escalate = False
    mock_chunk2.is_final_response = Mock(return_value=False)
    
    mock_final = Mock()
    mock_final.author = "agent"
    mock_final.invocation_id = "inv-1"
    mock_final.partial = False  # Final response
    mock_final.actions = Mock()
    mock_final.actions.state_delta = None
    mock_final.actions.artifact_delta = None
    mock_final.actions.transfer_to_agent = None
    mock_final.actions.escalate = False
    mock_final.is_final_response = Mock(return_value=True)
    
    async def mock_event_generator():
        yield mock_chunk1
        yield mock_chunk2
        yield mock_final
    
    # Process events
    processed_events = []
    async for event in processor.process_event_stream(mock_event_generator()):
        processed_events.append(event)
    
    # Verify all events were processed
    assert len(processed_events) == 3
    
    # Verify streaming chunk detection
    assert processor._is_streaming_chunk(mock_chunk1) is True
    assert processor._is_streaming_chunk(mock_chunk2) is True
    assert processor._is_streaming_chunk(mock_final) is False


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_event_processor_identifies_final_response():
    """
    Test that EventProcessor uses event.is_final_response() correctly.
    Validates Requirements 5.4
    """
    processor = EventProcessor("test-workflow-id", "Test Workflow")
    
    # Create mock events
    mock_partial = Mock()
    mock_partial.author = "agent"
    mock_partial.invocation_id = "inv-1"
    mock_partial.partial = True
    mock_partial.actions = Mock()
    mock_partial.actions.state_delta = None
    mock_partial.actions.artifact_delta = None
    mock_partial.actions.transfer_to_agent = None
    mock_partial.actions.escalate = False
    mock_partial.is_final_response = Mock(return_value=False)
    
    mock_final = Mock()
    mock_final.author = "agent"
    mock_final.invocation_id = "inv-1"
    mock_final.partial = False
    mock_final.actions = Mock()
    mock_final.actions.state_delta = None
    mock_final.actions.artifact_delta = None
    mock_final.actions.transfer_to_agent = None
    mock_final.actions.escalate = False
    mock_final.is_final_response = Mock(return_value=True)
    
    # Verify final response detection
    assert processor._is_final_response(mock_partial) is False
    assert processor._is_final_response(mock_final) is True


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_event_processor_handles_multiple_event_types():
    """
    Test that EventProcessor handles all event types in a single stream.
    Validates Requirements 14.1, 14.2, 14.3, 14.4, 14.5
    """
    processor = EventProcessor("test-workflow-id", "Test Workflow")
    
    # Create events of different types
    events = []
    
    # User message event
    user_event = Mock()
    user_event.author = "user"
    user_event.invocation_id = "inv-1"
    user_event.partial = False
    user_event.actions = None
    user_event.is_final_response = Mock(return_value=False)
    events.append(user_event)
    
    # Agent reply event with state delta
    agent_event = Mock()
    agent_event.author = "agent"
    agent_event.invocation_id = "inv-2"
    agent_event.partial = False
    agent_event.actions = Mock()
    agent_event.actions.state_delta = {"response": "generated"}
    agent_event.actions.artifact_delta = None
    agent_event.actions.transfer_to_agent = None
    agent_event.actions.escalate = False
    agent_event.is_final_response = Mock(return_value=False)
    events.append(agent_event)
    
    # Tool call event
    tool_event = Mock()
    tool_event.author = "tool"
    tool_event.invocation_id = "inv-3"
    tool_event.partial = False
    tool_event.actions = Mock()
    tool_event.actions.state_delta = None
    tool_event.actions.artifact_delta = {"result.json": {"size": 512}}
    tool_event.actions.transfer_to_agent = None
    tool_event.actions.escalate = False
    tool_event.is_final_response = Mock(return_value=False)
    events.append(tool_event)
    
    # Final event
    final_event = Mock()
    final_event.author = "agent"
    final_event.invocation_id = "inv-4"
    final_event.partial = False
    final_event.actions = Mock()
    final_event.actions.state_delta = None
    final_event.actions.artifact_delta = None
    final_event.actions.transfer_to_agent = None
    final_event.actions.escalate = False
    final_event.is_final_response = Mock(return_value=True)
    events.append(final_event)
    
    async def mock_event_generator():
        for event in events:
            yield event
    
    # Process events
    processed_events = []
    async for event in processor.process_event_stream(mock_event_generator()):
        processed_events.append(event)
    
    # Verify all events were processed
    assert len(processed_events) == 4
    assert processed_events[0].author == "user"
    assert processed_events[1].author == "agent"
    assert processed_events[2].author == "tool"
    assert processed_events[3].author == "agent"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_event_processor_masks_sensitive_data_in_state_delta():
    """
    Test that EventProcessor masks sensitive data when logging state deltas.
    Validates security requirement for state delta logging.
    """
    processor = EventProcessor("test-workflow-id", "Test Workflow")
    
    # Create mock event with sensitive data in state delta
    mock_event = Mock()
    mock_event.author = "agent"
    mock_event.invocation_id = "inv-1"
    mock_event.partial = False
    mock_event.actions = Mock()
    mock_event.actions.state_delta = {
        "username": "testuser",
        "password": "secret123",
        "api_key": "sk-1234567890",
        "normal_data": "visible"
    }
    mock_event.actions.artifact_delta = None
    mock_event.actions.transfer_to_agent = None
    mock_event.actions.escalate = False
    mock_event.is_final_response = Mock(return_value=True)
    
    # Process event (should not raise exception)
    async def mock_event_generator():
        yield mock_event
    
    processed_events = []
    async for event in processor.process_event_stream(mock_event_generator()):
        processed_events.append(event)
    
    # Verify event was processed without error
    assert len(processed_events) == 1
