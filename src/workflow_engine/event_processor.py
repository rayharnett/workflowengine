"""
Event Processor module for processing ADK events.

This module implements the EventProcessor class that processes all events
from the ADK runner and handles event actions including:
- State delta logging
- Artifact delta logging
- Agent transfer detection
- Loop escalation signals
- Streaming chunk detection
- Final response identification

Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 14.1, 14.2, 14.3, 14.4, 14.5
"""

import logging
from typing import AsyncGenerator, Optional, Dict, Any

# Import ADK modules with error handling
try:
    from google.adk.events import Event
    ADK_AVAILABLE = True
except ImportError:
    Event = None
    ADK_AVAILABLE = False


logger = logging.getLogger(__name__)


class EventProcessor:
    """
    Process events from the ADK runner and handle event actions.
    
    The EventProcessor is responsible for:
    - Processing all events yielded by runner.run_async()
    - Logging state changes (state_delta)
    - Logging artifact changes (artifact_delta)
    - Detecting agent transfer signals
    - Detecting loop escalation signals
    - Identifying streaming chunks
    - Identifying final responses
    
    Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 14.1, 14.2, 14.3, 14.4, 14.5
    """
    
    def __init__(self, workflow_id: str, workflow_name: str):
        """
        Initialize the event processor.
        
        Args:
            workflow_id: ID of the workflow being executed
            workflow_name: Name of the workflow being executed
        """
        if not ADK_AVAILABLE:
            raise ImportError(
                "google-adk package is required for event processing. "
                "Install it with: pip install google-adk"
            )
        
        self.workflow_id = workflow_id
        self.workflow_name = workflow_name
        self.logger = logging.getLogger(f"{__name__}.EventProcessor")
    
    async def process_event_stream(
        self,
        events: AsyncGenerator[Event, None],
        error_aggregator: Optional[Any] = None
    ) -> AsyncGenerator[Event, None]:
        """
        Process events from the runner and handle actions.
        
        This method processes all events yielded by runner.run_async() and:
        - Logs state changes from event.actions.state_delta
        - Logs artifact changes from event.actions.artifact_delta
        - Detects agent transfer signals
        - Detects escalate signals
        - Captures and logs errors with full context
        - Yields processed events for further handling
        
        Enhanced with comprehensive error context logging for Requirements 6.1.
        
        Requirement 2.1: Process all events returned by the runner
        
        Args:
            events: Async generator of Event objects from runner
            error_aggregator: Optional error aggregator for tracking errors
            
        Yields:
            Processed Event objects with action handling
        """
        self.logger.info(
            f"Starting event processing for workflow '{self.workflow_name}' "
            f"(ID: {self.workflow_id})"
        )
        
        event_count = 0
        error_count = 0
        
        try:
            async for event in events:
                event_count += 1
                
                try:
                    # Enhanced event logging with full context
                    event_context = {
                        "event_number": event_count,
                        "author": event.author,
                        "invocation_id": event.invocation_id,
                        "partial": event.partial,
                        "has_actions": bool(event.actions),
                        "has_content": bool(hasattr(event, 'content') and event.content),
                        "has_text": bool(hasattr(event, 'text') and event.text)
                    }
                    
                    self.logger.debug(
                        f"Processing event {event_count}",
                        extra=event_context
                    )
                    
                    # Handle state delta with enhanced logging
                    if event.actions and event.actions.state_delta:
                        self._handle_state_delta(event, event_context)
                    
                    # Handle artifact delta with enhanced logging
                    if event.actions and event.actions.artifact_delta:
                        self._handle_artifact_delta(event, event_context)
                    
                    # Handle agent transfer with enhanced logging
                    transfer_agent = self._handle_agent_transfer(event, event_context)
                    if transfer_agent:
                        self.logger.info(
                            f"Agent transfer detected: {transfer_agent}",
                            extra=event_context
                        )
                    
                    # Handle escalate signal with enhanced logging
                    should_escalate = self._handle_escalate(event, event_context)
                    if should_escalate:
                        self.logger.info(
                            "Escalate signal detected - loop should terminate",
                            extra=event_context
                        )
                    
                    # Check if streaming chunk
                    if self._is_streaming_chunk(event):
                        self.logger.debug("Detected streaming chunk", extra=event_context)
                    
                    # Check if final response
                    if self._is_final_response(event):
                        self.logger.debug("Detected final response", extra=event_context)
                    
                    # Yield the processed event
                    yield event
                    
                except Exception as event_error:
                    error_count += 1
                    
                    # Log event processing error with full context
                    error_context = {
                        "event_number": event_count,
                        "error_number": error_count,
                        "event_author": getattr(event, 'author', 'unknown'),
                        "event_invocation_id": getattr(event, 'invocation_id', None),
                        "error_type": type(event_error).__name__,
                        "error_message": str(event_error)
                    }
                    
                    self.logger.error(
                        f"Error processing event {event_count}: {event_error}",
                        extra=error_context,
                        exc_info=event_error
                    )
                    
                    # Add to error aggregator if provided
                    if error_aggregator:
                        error_aggregator.add_error(
                            error=event_error,
                            invocation_id=getattr(event, 'invocation_id', None),
                            context=error_context
                        )
                    
                    # Continue processing other events
                    continue
        
        except Exception as e:
            # Log stream-level error with comprehensive context
            stream_error_context = {
                "events_processed": event_count,
                "errors_encountered": error_count,
                "stream_error_type": type(e).__name__,
                "stream_error_message": str(e)
            }
            
            self.logger.error(
                f"Critical error in event stream processing: {e}",
                extra=stream_error_context,
                exc_info=True
            )
            
            # Add to error aggregator if provided
            if error_aggregator:
                error_aggregator.add_error(
                    error=e,
                    context=stream_error_context
                )
            
            raise
        
        finally:
            # Enhanced completion logging
            completion_context = {
                "events_processed": event_count,
                "errors_encountered": error_count,
                "success_rate": (event_count - error_count) / event_count if event_count > 0 else 1.0
            }
            
            self.logger.info(
                f"Completed event processing for workflow '{self.workflow_name}'. "
                f"Processed {event_count} event(s) with {error_count} error(s)",
                extra=completion_context
            )
    
    def _handle_state_delta(self, event: Event, event_context: Optional[Dict[str, Any]] = None) -> None:
        """
        Log and process state changes from event.actions.state_delta.
        
        Enhanced with comprehensive context logging for Requirements 6.1.
        
        Requirement 2.2: Log state changes when event contains state_delta
        
        Args:
            event: Event containing state_delta
            event_context: Optional event context for enhanced logging
        """
        if not event.actions or not event.actions.state_delta:
            return
        
        state_delta = event.actions.state_delta
        
        # Enhanced state delta logging with context
        log_context = {
            "state_keys_modified": len(state_delta),
            "state_keys": list(state_delta.keys())
        }
        
        if event_context:
            log_context.update(event_context)
        
        self.logger.info(
            f"State change detected in workflow '{self.workflow_name}': "
            f"{len(state_delta)} key(s) modified",
            extra=log_context
        )
        
        # Log each state change (with sensitive data masking)
        for key, value in state_delta.items():
            # Mask sensitive keys
            if any(sensitive in key.lower() for sensitive in [
                'password', 'secret', 'token', 'api_key', 'credential'
            ]):
                masked_value = "***REDACTED***"
            else:
                masked_value = value
            
            state_change_context = {
                "state_key": key,
                "value_type": type(value).__name__,
                "value_length": len(str(value)) if value else 0
            }
            
            if event_context:
                state_change_context.update(event_context)
            
            self.logger.debug(
                f"  State delta: {key} = {masked_value}",
                extra=state_change_context
            )
    
    def _handle_artifact_delta(self, event: Event, event_context: Optional[Dict[str, Any]] = None) -> None:
        """
        Log and process artifact changes from event.actions.artifact_delta.
        
        Enhanced with comprehensive context logging for Requirements 6.1.
        
        Requirement 2.3: Log artifact changes when event contains artifact_delta
        
        Args:
            event: Event containing artifact_delta
            event_context: Optional event context for enhanced logging
        """
        if not event.actions or not event.actions.artifact_delta:
            return
        
        artifact_delta = event.actions.artifact_delta
        
        # Enhanced artifact delta logging with context
        log_context = {
            "artifacts_modified": len(artifact_delta),
            "artifact_filenames": list(artifact_delta.keys())
        }
        
        if event_context:
            log_context.update(event_context)
        
        self.logger.info(
            f"Artifact change detected in workflow '{self.workflow_name}': "
            f"{len(artifact_delta)} artifact(s) modified",
            extra=log_context
        )
        
        # Log each artifact change with enhanced context
        for filename, artifact_info in artifact_delta.items():
            artifact_change_context = {
                "artifact_filename": filename,
                "artifact_info_type": type(artifact_info).__name__,
                "artifact_info": str(artifact_info)
            }
            
            if event_context:
                artifact_change_context.update(event_context)
            
            self.logger.debug(
                f"  Artifact delta: {filename} (info: {artifact_info})",
                extra=artifact_change_context
            )
    
    def _handle_agent_transfer(self, event: Event, event_context: Optional[Dict[str, Any]] = None) -> Optional[str]:
        """
        Detect and return agent transfer signal from event.actions.transfer_to_agent.
        
        Enhanced with comprehensive context logging for Requirements 6.1.
        
        Requirement 2.4: Detect agent transfer signals and transfer control
        
        Args:
            event: Event to check for agent transfer
            event_context: Optional event context for enhanced logging
            
        Returns:
            Target agent name if transfer requested, None otherwise
        """
        if not event.actions:
            return None
        
        transfer_to_agent = event.actions.transfer_to_agent
        
        if transfer_to_agent:
            # Enhanced agent transfer logging with context
            transfer_context = {
                "transfer_target": transfer_to_agent,
                "current_workflow": self.workflow_name,
                "current_workflow_id": self.workflow_id
            }
            
            if event_context:
                transfer_context.update(event_context)
            
            self.logger.info(
                f"Agent transfer signal detected: "
                f"transferring from current agent to '{transfer_to_agent}'",
                extra=transfer_context
            )
            return transfer_to_agent
        
        return None
    
    def _handle_escalate(self, event: Event, event_context: Optional[Dict[str, Any]] = None) -> bool:
        """
        Detect escalate signal from event.actions.escalate.
        
        Enhanced with comprehensive context logging for Requirements 6.1.
        
        Requirement 2.5: Detect escalate signals and terminate loops
        
        Args:
            event: Event to check for escalate signal
            event_context: Optional event context for enhanced logging
            
        Returns:
            True if loop should terminate, False otherwise
        """
        if not event.actions:
            return False
        
        escalate = event.actions.escalate
        
        if escalate:
            # Enhanced escalate logging with context
            escalate_context = {
                "escalate_reason": "loop_termination_requested",
                "workflow_name": self.workflow_name,
                "workflow_id": self.workflow_id
            }
            
            if event_context:
                escalate_context.update(event_context)
            
            self.logger.info(
                "Escalate signal detected - loop termination requested",
                extra=escalate_context
            )
            return True
        
        return False
    
    def _is_streaming_chunk(self, event: Event) -> bool:
        """
        Check if event is a partial streaming response.
        
        Requirement 5.2: Identify streaming chunks using event.partial
        
        Args:
            event: Event to check
            
        Returns:
            True if event is a streaming chunk, False otherwise
        """
        # An event is a streaming chunk if partial is True
        return event.partial is True
    
    def _is_final_response(self, event: Event) -> bool:
        """
        Use event.is_final_response() to identify complete responses.
        
        Requirement 5.4: Use event.is_final_response() to identify complete responses
        
        Args:
            event: Event to check
            
        Returns:
            True if event is a final response, False otherwise
        """
        # Use ADK's built-in method to determine if this is a final response
        # This method handles all the logic for determining if an event is
        # suitable for display as the agent's complete output
        return event.is_final_response()
