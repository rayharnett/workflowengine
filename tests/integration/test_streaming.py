"""
Integration tests for streaming functionality with ADK.

Tests end-to-end streaming including:
- Processing streaming events from runner.run_async()
- Accumulating streaming text chunks
- Emitting partial responses
- Identifying final responses
- Handling streaming configuration

Validates: Requirements 5.1-5.5, 16.1-16.5
"""

import pytest
from unittest.mock import Mock, AsyncMock
from src.workflow_engine.streaming_manager import StreamingManager, ADK_AVAILABLE


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_streaming_manager_processes_partial_events():
    """
    Test that StreamingManager processes partial events correctly.
    Validates Requirements 5.1, 5.2, 16.2
    """
    manager = StreamingManager()
    
    # Create mock streaming events
    chunk1 = Mock()
    chunk1.partial = True
    chunk1.content = "Hello "
    chunk1.is_final_response = Mock(return_value=False)
    
    chunk2 = Mock()
    chunk2.partial = True
    chunk2.content = "world"
    chunk2.is_final_response = Mock(return_value=False)
    
    final_event = Mock()
    final_event.partial = False
    final_event.content = "Hello world!"
    final_event.is_final_response = Mock(return_value=True)
    
    async def mock_event_generator():
        yield chunk1
        yield chunk2
        yield final_event
    
    # Track chunks received
    chunks_received = []
    
    def on_chunk(text):
        chunks_received.append(text)
    
    # Stream events
    result = await manager.stream_events(mock_event_generator(), on_chunk)
    
    # Verify final event was returned
    assert result == final_event
    
    # Verify chunks were emitted
    assert len(chunks_received) >= 2


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_streaming_manager_accumulates_text():
    """
    Test that StreamingManager accumulates streaming text correctly.
    Validates Requirements 5.3
    """
    manager = StreamingManager()
    
    # Test accumulation with string content
    event1 = Mock()
    event1.content = "Hello "
    
    accumulated = manager._accumulate_streaming_text(event1, "")
    assert accumulated == "Hello "
    
    event2 = Mock()
    event2.content = "world"
    
    accumulated = manager._accumulate_streaming_text(event2, accumulated)
    assert accumulated == "Hello world"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_streaming_manager_handles_text_attribute():
    """
    Test that StreamingManager handles events with text attribute.
    Validates text extraction from different event formats.
    """
    manager = StreamingManager()
    
    # Test with text attribute
    event = Mock()
    event.content = None
    event.text = "Direct text"
    
    accumulated = manager._accumulate_streaming_text(event, "")
    assert accumulated == "Direct text"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_streaming_manager_handles_content_list():
    """
    Test that StreamingManager handles events with list content.
    Validates handling of complex content structures.
    """
    manager = StreamingManager()
    
    # Test with list of content parts
    part1 = Mock()
    part1.text = "Part 1 "
    
    part2 = Mock()
    part2.text = "Part 2"
    
    event = Mock()
    event.content = [part1, part2]
    
    accumulated = manager._accumulate_streaming_text(event, "")
    assert accumulated == "Part 1 Part 2"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_streaming_manager_handles_dict_content():
    """
    Test that StreamingManager handles events with dict content.
    Validates handling of dictionary-based content.
    """
    manager = StreamingManager()
    
    # Test with dict content
    event = Mock()
    event.content = {"text": "Dictionary text"}
    
    accumulated = manager._accumulate_streaming_text(event, "")
    assert accumulated == "Dictionary text"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_streaming_manager_identifies_final_response():
    """
    Test that StreamingManager uses event.is_final_response() correctly.
    Validates Requirements 5.4
    """
    manager = StreamingManager()
    
    # Create events
    partial_event = Mock()
    partial_event.partial = True
    partial_event.content = "Partial"
    partial_event.is_final_response = Mock(return_value=False)
    
    final_event = Mock()
    final_event.partial = False
    final_event.content = "Final"
    final_event.is_final_response = Mock(return_value=True)
    
    async def mock_event_generator():
        yield partial_event
        yield final_event
    
    # Stream events
    result = await manager.stream_events(mock_event_generator())
    
    # Verify final event was returned
    assert result == final_event
    assert result.is_final_response() is True


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_streaming_manager_handles_callback_errors():
    """
    Test that StreamingManager continues processing if callback fails.
    Validates Requirements 16.5
    """
    manager = StreamingManager()
    
    # Create mock events
    chunk = Mock()
    chunk.partial = True
    chunk.content = "Test"
    chunk.is_final_response = Mock(return_value=False)
    
    final_event = Mock()
    final_event.partial = False
    final_event.content = "Final"
    final_event.is_final_response = Mock(return_value=True)
    
    async def mock_event_generator():
        yield chunk
        yield final_event
    
    # Callback that raises error
    def failing_callback(text):
        raise Exception("Callback error")
    
    # Should not raise exception
    result = await manager.stream_events(mock_event_generator(), failing_callback)
    
    # Verify final event was still returned
    assert result == final_event


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_streaming_manager_raises_on_no_final_event():
    """
    Test that StreamingManager raises error if no final event received.
    Validates error handling for incomplete streams.
    """
    manager = StreamingManager()
    
    # Create only partial events (no final)
    chunk = Mock()
    chunk.partial = True
    chunk.content = "Test"
    chunk.is_final_response = Mock(return_value=False)
    
    async def mock_event_generator():
        yield chunk
        # Stream ends without final event
    
    # Should raise RuntimeError
    with pytest.raises(RuntimeError, match="Event stream ended without final response"):
        await manager.stream_events(mock_event_generator())


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
def test_streaming_manager_checks_workflow_config():
    """
    Test that StreamingManager checks workflow configuration for streaming.
    Validates Requirements 16.1, 16.3
    """
    manager = StreamingManager()
    
    # Test with streaming enabled
    config_enabled = {"streaming_enabled": True}
    assert manager._is_streaming_enabled(config_enabled) is True
    
    # Test with streaming disabled
    config_disabled = {"streaming_enabled": False}
    assert manager._is_streaming_enabled(config_disabled) is False
    
    # Test with no configuration
    assert manager._is_streaming_enabled(None) is False
    
    # Test with empty configuration
    assert manager._is_streaming_enabled({}) is False


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_streaming_manager_handles_empty_content():
    """
    Test that StreamingManager handles events with no content gracefully.
    Validates robustness of text accumulation.
    """
    manager = StreamingManager()
    
    # Event with no content
    event = Mock()
    event.content = None
    event.text = None
    event.message = None
    
    # Should not raise exception
    accumulated = manager._accumulate_streaming_text(event, "existing")
    
    # Should return accumulator unchanged
    assert accumulated == "existing"


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_streaming_with_backpressure():
    """
    Test that streaming handles backpressure appropriately.
    Validates Requirements 16.4
    """
    manager = StreamingManager()
    
    # Create many streaming chunks
    chunks = []
    for i in range(100):
        chunk = Mock()
        chunk.partial = True
        chunk.content = f"Chunk {i} "
        chunk.is_final_response = Mock(return_value=False)
        chunks.append(chunk)
    
    final_event = Mock()
    final_event.partial = False
    final_event.content = "Final"
    final_event.is_final_response = Mock(return_value=True)
    chunks.append(final_event)
    
    async def mock_event_generator():
        for chunk in chunks:
            yield chunk
    
    # Track chunks
    chunks_received = []
    
    def on_chunk(text):
        chunks_received.append(text)
    
    # Should handle all chunks without issue
    result = await manager.stream_events(mock_event_generator(), on_chunk)
    
    assert result == final_event
    assert len(chunks_received) == 100


@pytest.mark.skipif(not ADK_AVAILABLE, reason="ADK not available")
@pytest.mark.asyncio
async def test_streaming_manager_with_no_callback():
    """
    Test that StreamingManager works without on_chunk callback.
    Validates optional callback parameter.
    """
    manager = StreamingManager()
    
    # Create mock events
    chunk = Mock()
    chunk.partial = True
    chunk.content = "Test"
    chunk.is_final_response = Mock(return_value=False)
    
    final_event = Mock()
    final_event.partial = False
    final_event.content = "Final"
    final_event.is_final_response = Mock(return_value=True)
    
    async def mock_event_generator():
        yield chunk
        yield final_event
    
    # Call without callback (should not raise)
    result = await manager.stream_events(mock_event_generator(), on_chunk=None)
    
    assert result == final_event
