"""
Tests for the StreamingManager class.

Tests cover:
- Streaming event processing
- Partial event detection
- Text chunk accumulation
- Callback invocation
- Final response detection
- Streaming configuration checking
- Error handling
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
import sys


# Mock the google.adk module before importing StreamingManager
class MockEvent:
    """Mock Event class for testing."""
    def __init__(self, partial=False, is_final=False, content=None, text=None):
        self.partial = partial
        self._is_final = is_final
        self.content = content
        self.text = text
        self.author = "test_author"
        self.invocation_id = "test_invocation"
    
    def is_final_response(self):
        return self._is_final


class MockADK:
    """Mock google.adk module."""
    class events:
        Event = MockEvent


# Patch the google.adk module
sys.modules['google.adk'] = MockADK()
sys.modules['google.adk.events'] = MockADK.events


from src.workflow_engine.streaming_manager import StreamingManager


class TestStreamingManager:
    """Test suite for StreamingManager class."""
    
    @pytest.fixture
    def streaming_manager(self):
        """Create a StreamingManager instance for testing."""
        with patch('src.workflow_engine.streaming_manager.ADK_AVAILABLE', True):
            return StreamingManager()
    
    @pytest.fixture
    def mock_event(self):
        """Create a mock event for testing."""
        return MockEvent()
    
    @pytest.mark.asyncio
    async def test_stream_events_with_partial_chunks(self, streaming_manager):
        """Test streaming events with partial chunks."""
        # Create mock events: 3 partial chunks + 1 final
        events = [
            MockEvent(partial=True, content="Hello "),
            MockEvent(partial=True, content="world "),
            MockEvent(partial=True, content="!"),
            MockEvent(partial=False, is_final=True, content="Hello world !")
        ]
        
        async def mock_event_generator():
            for event in events:
                yield event
        
        # Track chunks received
        chunks_received = []
        
        def on_chunk(text):
            chunks_received.append(text)
        
        # Process the stream
        final_event = await streaming_manager.stream_events(
            mock_event_generator(),
            on_chunk=on_chunk
        )
        
        # Verify final event is returned
        assert final_event is not None
        assert final_event.is_final_response() is True
        
        # Verify chunks were accumulated and emitted
        assert len(chunks_received) == 3
        assert chunks_received[0] == "Hello "
        assert chunks_received[1] == "Hello world "
        assert chunks_received[2] == "Hello world !"
    
    @pytest.mark.asyncio
    async def test_stream_events_without_callback(self, streaming_manager):
        """Test streaming events without on_chunk callback."""
        events = [
            MockEvent(partial=True, content="Test"),
            MockEvent(partial=False, is_final=True, content="Test")
        ]
        
        async def mock_event_generator():
            for event in events:
                yield event
        
        # Process without callback (should not raise error)
        final_event = await streaming_manager.stream_events(
            mock_event_generator(),
            on_chunk=None
        )
        
        assert final_event is not None
        assert final_event.is_final_response() is True
    
    @pytest.mark.asyncio
    async def test_stream_events_callback_error(self, streaming_manager):
        """Test that callback errors don't stop streaming."""
        events = [
            MockEvent(partial=True, content="Test1"),
            MockEvent(partial=True, content="Test2"),
            MockEvent(partial=False, is_final=True, content="Test2")
        ]
        
        async def mock_event_generator():
            for event in events:
                yield event
        
        call_count = [0]
        
        def failing_callback(text):
            call_count[0] += 1
            if call_count[0] == 1:
                raise ValueError("Callback error")
            # Second call should succeed
        
        # Process with failing callback
        final_event = await streaming_manager.stream_events(
            mock_event_generator(),
            on_chunk=failing_callback
        )
        
        # Should complete despite callback error
        assert final_event is not None
        assert call_count[0] == 2  # Both chunks processed
    
    @pytest.mark.asyncio
    async def test_stream_events_no_final_response(self, streaming_manager):
        """Test error when no final response is received."""
        events = [
            MockEvent(partial=True, content="Test")
        ]
        
        async def mock_event_generator():
            for event in events:
                yield event
        
        # Should raise error when stream ends without final response
        with pytest.raises(RuntimeError, match="Event stream ended without final response"):
            await streaming_manager.stream_events(
                mock_event_generator(),
                on_chunk=None
            )
    
    @pytest.mark.asyncio
    async def test_stream_events_empty_stream(self, streaming_manager):
        """Test error with empty event stream."""
        async def empty_generator():
            return
            yield  # Make it a generator
        
        # Should raise error for empty stream
        with pytest.raises(RuntimeError, match="Event stream ended without final response"):
            await streaming_manager.stream_events(
                empty_generator(),
                on_chunk=None
            )
    
    def test_accumulate_streaming_text_string_content(self, streaming_manager):
        """Test accumulating text from string content."""
        event = MockEvent(content="Hello")
        result = streaming_manager._accumulate_streaming_text(event, "")
        assert result == "Hello"
        
        result = streaming_manager._accumulate_streaming_text(event, "World ")
        assert result == "World Hello"
    
    def test_accumulate_streaming_text_list_content(self, streaming_manager):
        """Test accumulating text from list content."""
        # List of strings
        event = MockEvent(content=["Hello", " ", "World"])
        result = streaming_manager._accumulate_streaming_text(event, "")
        assert result == "Hello World"
        
        # List of objects with text attribute
        class TextPart:
            def __init__(self, text):
                self.text = text
        
        event = MockEvent(content=[TextPart("Hello"), TextPart(" World")])
        result = streaming_manager._accumulate_streaming_text(event, "")
        assert result == "Hello World"
        
        # List of dicts with text key
        event = MockEvent(content=[{"text": "Hello"}, {"text": " World"}])
        result = streaming_manager._accumulate_streaming_text(event, "")
        assert result == "Hello World"
    
    def test_accumulate_streaming_text_object_content(self, streaming_manager):
        """Test accumulating text from object content."""
        class ContentObject:
            def __init__(self, text):
                self.text = text
        
        event = MockEvent(content=ContentObject("Hello"))
        result = streaming_manager._accumulate_streaming_text(event, "")
        assert result == "Hello"
    
    def test_accumulate_streaming_text_dict_content(self, streaming_manager):
        """Test accumulating text from dict content."""
        event = MockEvent(content={"text": "Hello"})
        result = streaming_manager._accumulate_streaming_text(event, "")
        assert result == "Hello"
    
    def test_accumulate_streaming_text_direct_text(self, streaming_manager):
        """Test accumulating text from direct text attribute."""
        event = MockEvent(text="Hello")
        result = streaming_manager._accumulate_streaming_text(event, "")
        assert result == "Hello"
    
    def test_accumulate_streaming_text_message_attribute(self, streaming_manager):
        """Test accumulating text from message attribute."""
        event = MockEvent()
        event.message = "Hello"
        result = streaming_manager._accumulate_streaming_text(event, "")
        assert result == "Hello"
        
        # Message with text attribute
        class Message:
            def __init__(self, text):
                self.text = text
        
        event = MockEvent()
        event.message = Message("Hello")
        result = streaming_manager._accumulate_streaming_text(event, "")
        assert result == "Hello"
    
    def test_accumulate_streaming_text_no_content(self, streaming_manager):
        """Test accumulating text when no content is found."""
        event = MockEvent()
        result = streaming_manager._accumulate_streaming_text(event, "Existing")
        assert result == "Existing"  # Unchanged
    
    def test_accumulate_streaming_text_error_handling(self, streaming_manager):
        """Test error handling in text accumulation."""
        # Create event that will cause error during processing
        event = MockEvent()
        event.content = Mock(side_effect=Exception("Test error"))
        
        result = streaming_manager._accumulate_streaming_text(event, "Existing")
        assert result == "Existing"  # Should return unchanged on error
    
    def test_is_streaming_enabled_true(self, streaming_manager):
        """Test checking streaming enabled configuration."""
        config = {"streaming_enabled": True}
        assert streaming_manager._is_streaming_enabled(config) is True
    
    def test_is_streaming_enabled_false(self, streaming_manager):
        """Test checking streaming disabled configuration."""
        config = {"streaming_enabled": False}
        assert streaming_manager._is_streaming_enabled(config) is False
    
    def test_is_streaming_enabled_missing_key(self, streaming_manager):
        """Test checking streaming with missing configuration key."""
        config = {"other_setting": "value"}
        assert streaming_manager._is_streaming_enabled(config) is False
    
    def test_is_streaming_enabled_no_config(self, streaming_manager):
        """Test checking streaming with no configuration."""
        assert streaming_manager._is_streaming_enabled(None) is False
    
    def test_is_streaming_enabled_empty_config(self, streaming_manager):
        """Test checking streaming with empty configuration."""
        assert streaming_manager._is_streaming_enabled({}) is False
    
    @pytest.mark.asyncio
    async def test_stream_events_multiple_final_responses(self, streaming_manager):
        """Test that streaming stops at first final response."""
        events = [
            MockEvent(partial=True, content="First"),
            MockEvent(partial=False, is_final=True, content="First"),
            MockEvent(partial=True, content="Second"),  # Should not be processed
        ]
        
        async def mock_event_generator():
            for event in events:
                yield event
        
        chunks_received = []
        
        def on_chunk(text):
            chunks_received.append(text)
        
        final_event = await streaming_manager.stream_events(
            mock_event_generator(),
            on_chunk=on_chunk
        )
        
        # Should stop at first final response
        assert final_event.content == "First"
        assert len(chunks_received) == 1  # Only first chunk
    
    @pytest.mark.asyncio
    async def test_stream_events_non_partial_before_final(self, streaming_manager):
        """Test handling non-partial events before final response."""
        events = [
            MockEvent(partial=True, content="Partial"),
            MockEvent(partial=False, is_final=False, content="Non-partial"),
            MockEvent(partial=False, is_final=True, content="Final")
        ]
        
        async def mock_event_generator():
            for event in events:
                yield event
        
        chunks_received = []
        
        def on_chunk(text):
            chunks_received.append(text)
        
        final_event = await streaming_manager.stream_events(
            mock_event_generator(),
            on_chunk=on_chunk
        )
        
        # Should process partial chunk but not non-partial non-final
        assert len(chunks_received) == 1
        assert chunks_received[0] == "Partial"
        assert final_event.is_final_response() is True


class TestStreamingManagerImportError:
    """Test StreamingManager behavior when ADK is not available."""
    
    def test_warning_when_adk_not_available(self):
        """Test that a warning is logged when ADK is not available."""
        with patch('src.workflow_engine.streaming_manager.ADK_AVAILABLE', False):
            # Should not raise an error, but should log a warning
            manager = StreamingManager()
            assert manager is not None
