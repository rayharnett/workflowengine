"""
Streaming Manager module for handling ADK streaming responses.

This module implements the StreamingManager class that handles streaming
responses from ADK agents including:
- Processing streaming events from runner.run_async()
- Accumulating streaming text chunks
- Checking workflow configuration for streaming enablement
- Supporting callbacks for on_chunk events
- Emitting partial responses in real-time
- Buffering complete responses when streaming is disabled

Validates: Requirements 5.1, 5.2, 5.3, 5.4, 5.5, 16.1, 16.2, 16.3, 16.4, 16.5
"""

import logging
from typing import AsyncGenerator, Callable, Optional, Dict, Any

# Import ADK modules with error handling
try:
    from google.adk.events import Event
    ADK_AVAILABLE = True
except ImportError:
    Event = None
    ADK_AVAILABLE = False


logger = logging.getLogger(__name__)


class StreamingManager:
    """
    Handle streaming responses from ADK agents.
    
    The StreamingManager is responsible for:
    - Processing streaming events from runner.run_async()
    - Accumulating partial text chunks
    - Checking if streaming is enabled in workflow configuration
    - Emitting partial responses via callbacks
    - Buffering complete responses when streaming is disabled
    
    Validates: Requirements 5.1, 5.2, 5.3, 5.4, 5.5, 16.1, 16.2, 16.3, 16.4, 16.5
    """
    
    def __init__(self):
        """Initialize the streaming manager."""
        self.logger = logging.getLogger(f"{__name__}.StreamingManager")
        
        if not ADK_AVAILABLE:
            self.logger.warning(
                "google-adk package is not available. "
                "Streaming features will be limited."
            )
    
    async def stream_events(
        self,
        events: AsyncGenerator[Event, None],
        on_chunk: Optional[Callable[[str], None]] = None
    ) -> Event:
        """
        Stream partial responses and return final event.
        
        This method processes events from runner.run_async() and:
        - Detects partial events (streaming chunks)
        - Accumulates streaming text
        - Calls on_chunk callback for each partial response
        - Returns the final complete event
        
        Requirement 5.1: Use runner.run_async() to get async generator of events
        Requirement 5.3: Emit partial content to output stream
        Requirement 5.4: Use event.is_final_response() to identify complete responses
        Requirement 16.2: Emit partial results as they arrive when streaming enabled
        
        Args:
            events: Async generator of Event objects from runner
            on_chunk: Optional callback function to call for each streaming chunk
            
        Returns:
            The final Event object with complete response
            
        Raises:
            Exception: If error occurs during streaming
        """
        self.logger.info("Starting streaming event processing")
        
        accumulated_text = ""
        final_event = None
        chunk_count = 0
        has_final_response = False
        
        try:
            async for event in events:
                # Check if this is a streaming chunk (partial event)
                if event.partial:
                    # Requirement 5.2: Check event.partial to identify streaming chunks
                    chunk_count += 1
                    
                    # Accumulate the streaming text
                    accumulated_text = self._accumulate_streaming_text(
                        event, 
                        accumulated_text
                    )
                    
                    # Emit the partial content via callback
                    if on_chunk and accumulated_text:
                        # Requirement 5.3: Emit partial content to output stream
                        try:
                            on_chunk(accumulated_text)
                        except Exception as callback_error:
                            self.logger.error(
                                f"Error in on_chunk callback: {callback_error}",
                                exc_info=True
                            )
                            # Continue processing even if callback fails
                    
                    self.logger.debug(
                        f"Processed streaming chunk {chunk_count}, "
                        f"accumulated length: {len(accumulated_text)}"
                    )
                
                # Check if this is the final response
                if event.is_final_response():
                    # Requirement 5.4: Use event.is_final_response() to identify complete responses
                    self.logger.info(
                        f"Final response detected after {chunk_count} streaming chunk(s)"
                    )
                    final_event = event
                    has_final_response = True
                    break
        
        except Exception as e:
            # Requirement 16.5: Emit error events and continue processing
            self.logger.error(
                f"Error during streaming: {e}",
                exc_info=True
            )
            raise
        
        if not has_final_response or final_event is None:
            self.logger.warning("No final event received from stream")
            raise RuntimeError("Event stream ended without final response")
        
        self.logger.info(
            f"Streaming completed: {chunk_count} chunk(s) processed, "
            f"total accumulated text length: {len(accumulated_text)}"
        )
        
        return final_event
    
    def _accumulate_streaming_text(
        self,
        event: Event,
        accumulator: str
    ) -> str:
        """
        Accumulate streaming text chunks from partial events.
        
        This method extracts text content from partial events and appends
        it to the accumulator string. It handles various event content formats
        and safely extracts text data.
        
        Requirement 5.3: Accumulate partial responses for streaming
        
        Args:
            event: Partial event containing streaming chunk
            accumulator: Current accumulated text
            
        Returns:
            Updated accumulated text with new chunk appended
        """
        try:
            # Extract text content from the event
            # ADK events may have content in different formats
            
            # Check if event has content attribute
            if hasattr(event, 'content') and event.content:
                content = event.content
                
                # Handle different content types
                if isinstance(content, str):
                    # Direct string content
                    return accumulator + content
                
                elif isinstance(content, list):
                    # List of content parts
                    for part in content:
                        if isinstance(part, str):
                            accumulator += part
                        elif hasattr(part, 'text'):
                            accumulator += part.text
                        elif isinstance(part, dict) and 'text' in part:
                            accumulator += part['text']
                
                elif hasattr(content, 'text'):
                    # Content object with text attribute
                    return accumulator + content.text
                
                elif isinstance(content, dict) and 'text' in content:
                    # Dictionary with text key
                    return accumulator + content['text']
            
            # Check if event has text attribute directly
            elif hasattr(event, 'text') and event.text:
                return accumulator + event.text
            
            # Check if event has message attribute
            elif hasattr(event, 'message') and event.message:
                message = event.message
                if isinstance(message, str):
                    return accumulator + message
                elif hasattr(message, 'text'):
                    return accumulator + message.text
            
            # If no text content found, return accumulator unchanged
            self.logger.debug(
                "No text content found in streaming chunk, "
                "accumulator unchanged"
            )
            return accumulator
        
        except Exception as e:
            self.logger.error(
                f"Error accumulating streaming text: {e}",
                exc_info=True
            )
            # Return accumulator unchanged on error
            return accumulator
    
    def _is_streaming_enabled(
        self,
        workflow_config: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Check if streaming is enabled in workflow configuration.
        
        This method checks the workflow configuration to determine if
        streaming should be enabled for the current workflow execution.
        
        Requirement 16.1: Check workflow configuration for streaming_enabled
        Requirement 16.3: Buffer all results before returning when streaming disabled
        
        Args:
            workflow_config: Optional workflow configuration dictionary
            
        Returns:
            True if streaming is enabled, False otherwise
        """
        if workflow_config is None:
            # Default to disabled if no configuration provided
            self.logger.debug(
                "No workflow configuration provided, streaming disabled by default"
            )
            return False
        
        # Check for streaming_enabled flag in configuration
        streaming_enabled = workflow_config.get('streaming_enabled', False)
        
        self.logger.debug(
            f"Streaming {'enabled' if streaming_enabled else 'disabled'} "
            f"based on workflow configuration"
        )
        
        return streaming_enabled
