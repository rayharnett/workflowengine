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
        events: AsyncGenerator[Event, None]
    ) -> AsyncGenerator[Event, None]:
        """
        Process events from the runner and handle actions.
        
        This method processes all events yielded by runner.run_async() and:
        - Logs state changes from event.actions.state_delta
        - Logs artifact changes from event.actions.artifact_delta
        - Detects agent transfer signals
        - Detects escalate signals
        - Yields processed events for further handling
        
        Requirement 2.1: Process all events returned by the runner
        
        Args:
            events: Async generator of Event objects from runner
            
        Yields:
            Processed Event objects with action handling
        """
        self.logger.info(
            f"Starting event processing for workflow '{self.workflow_name}' "
            f"(ID: {self.workflow_id})"
        )
        
        event_count = 0
        
        try:
            async for event in events:
                event_count += 1
                
                # Log event details for debugging
                self.logger.debug(
                    f"Processing event {event_count}: "
                    f"author={event.author}, "
                    f"invocation_id={event.invocation_id}, "
                    f"partial={event.partial}"
                )
                
                # Handle state delta
                if event.actions and event.actions.state_delta:
                    self._handle_state_delta(event)
                
                # Handle artifact delta
                if event.actions and event.actions.artifact_delta:
                    self._handle_artifact_delta(event)
                
                # Handle agent transfer
                transfer_agent = self._handle_agent_transfer(event)
                if transfer_agent:
                    self.logger.info(
                        f"Agent transfer detected: {transfer_agent}"
                    )
                
                # Handle escalate signal
                should_escalate = self._handle_escalate(event)
                if should_escalate:
                    self.logger.info(
                        "Escalate signal detected - loop should terminate"
                    )
                
                # Check if streaming chunk
                if self._is_streaming_chunk(event):
                    self.logger.debug("Detected streaming chunk")
                
                # Check if final response
                if self._is_final_response(event):
                    self.logger.debug("Detected final response")
                
                # Yield the processed event
                yield event
        
        except Exception as e:
            self.logger.error(
                f"Error processing event stream: {e}",
                exc_info=True
            )
            raise
        
        finally:
            self.logger.info(
                f"Completed event processing for workflow '{self.workflow_name}'. "
                f"Processed {event_count} event(s)"
            )
    
    def _handle_state_delta(self, event: Event) -> None:
        """
        Log and process state changes from event.actions.state_delta.
        
        Requirement 2.2: Log state changes when event contains state_delta
        
        Args:
            event: Event containing state_delta
        """
        if not event.actions or not event.actions.state_delta:
            return
        
        state_delta = event.actions.state_delta
        
        self.logger.info(
            f"State change detected in workflow '{self.workflow_name}': "
            f"{len(state_delta)} key(s) modified"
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
            
            self.logger.debug(
                f"  State delta: {key} = {masked_value}"
            )
    
    def _handle_artifact_delta(self, event: Event) -> None:
        """
        Log and process artifact changes from event.actions.artifact_delta.
        
        Requirement 2.3: Log artifact changes when event contains artifact_delta
        
        Args:
            event: Event containing artifact_delta
        """
        if not event.actions or not event.actions.artifact_delta:
            return
        
        artifact_delta = event.actions.artifact_delta
        
        self.logger.info(
            f"Artifact change detected in workflow '{self.workflow_name}': "
            f"{len(artifact_delta)} artifact(s) modified"
        )
        
        # Log each artifact change
        for filename, artifact_info in artifact_delta.items():
            self.logger.debug(
                f"  Artifact delta: {filename} (info: {artifact_info})"
            )
    
    def _handle_agent_transfer(self, event: Event) -> Optional[str]:
        """
        Detect and return agent transfer signal from event.actions.transfer_to_agent.
        
        Requirement 2.4: Detect agent transfer signals and transfer control
        
        Args:
            event: Event to check for agent transfer
            
        Returns:
            Target agent name if transfer requested, None otherwise
        """
        if not event.actions:
            return None
        
        transfer_to_agent = event.actions.transfer_to_agent
        
        if transfer_to_agent:
            self.logger.info(
                f"Agent transfer signal detected: "
                f"transferring from current agent to '{transfer_to_agent}'"
            )
            return transfer_to_agent
        
        return None
    
    def _handle_escalate(self, event: Event) -> bool:
        """
        Detect escalate signal from event.actions.escalate.
        
        Requirement 2.5: Detect escalate signals and terminate loops
        
        Args:
            event: Event to check for escalate signal
            
        Returns:
            True if loop should terminate, False otherwise
        """
        if not event.actions:
            return False
        
        escalate = event.actions.escalate
        
        if escalate:
            self.logger.info(
                "Escalate signal detected - loop termination requested"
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
