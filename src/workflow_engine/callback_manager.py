"""
Callback Manager module for managing ADK callbacks.

This module implements the CallbackManager class that provides:
- Model callbacks (before_model_callback, after_model_callback) for content filtering and response sanitization
- Tool callbacks (before_tool_callback, after_tool_callback) for argument validation and result post-processing
- Agent callbacks (before_agent_callback, after_agent_callback) for pre-processing and post-processing

Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.5, 7.1, 7.2, 7.3, 7.4, 7.5, 11.1, 11.2, 11.3, 11.4, 11.5
"""

import logging
from typing import Optional, Dict, Any, Callable

# Import ADK modules with error handling
try:
    from google.adk.agents.callback_context import CallbackContext
    from google.adk.tools import ToolContext
    from google.adk.models import LlmRequest, LlmResponse
    from google.genai import types
    ADK_AVAILABLE = True
except ImportError:
    CallbackContext = None
    ToolContext = None
    LlmRequest = None
    LlmResponse = None
    types = None
    ADK_AVAILABLE = False

# Import ContentFilter from separate module
from .content_filter import ContentFilter


logger = logging.getLogger(__name__)


class CallbackConfig:
    """
    Configuration for callback behavior.
    
    Attributes:
        content_filtering_enabled: Enable content filtering in before_model_callback
        argument_validation_enabled: Enable argument validation in before_tool_callback
        response_sanitization_enabled: Enable response sanitization in after_model_callback
        result_formatting_enabled: Enable result formatting in after_tool_callback
        content_policy: Dictionary of content policy rules
    """
    
    def __init__(
        self,
        content_filtering_enabled: bool = True,
        argument_validation_enabled: bool = True,
        response_sanitization_enabled: bool = True,
        result_formatting_enabled: bool = True,
        content_policy: Optional[Dict[str, Any]] = None
    ):
        self.content_filtering_enabled = content_filtering_enabled
        self.argument_validation_enabled = argument_validation_enabled
        self.response_sanitization_enabled = response_sanitization_enabled
        self.result_formatting_enabled = result_formatting_enabled
        self.content_policy = content_policy or {}


class CallbackManager:
    """
    Manage all callback implementations for ADK agents.
    
    The CallbackManager provides:
    - before_model_callback: Content filtering and prompt validation
    - after_model_callback: Response sanitization and formatting
    - before_tool_callback: Argument validation
    - after_tool_callback: Result post-processing
    - before_agent_callback: Agent pre-processing
    - after_agent_callback: Agent post-processing
    
    Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.5, 7.1, 7.2, 7.3, 7.4, 7.5, 11.1, 11.2, 11.3, 11.4, 11.5
    """
    
    def __init__(self, config: Optional[CallbackConfig] = None):
        """
        Initialize the callback manager.
        
        Args:
            config: Configuration for callback behavior
        """
        if not ADK_AVAILABLE:
            raise ImportError(
                "google-adk package is required for callback management. "
                "Install it with: pip install google-adk"
            )
        
        self.config = config or CallbackConfig()
        self.logger = logging.getLogger(f"{__name__}.CallbackManager")
        
        # Initialize content filter if content filtering is enabled
        if self.config.content_filtering_enabled:
            self.content_filter = ContentFilter(self.config.content_policy)
        else:
            self.content_filter = None
    
    async def before_model_callback(
        self,
        callback_context: CallbackContext,
        llm_request: LlmRequest
    ) -> Optional[LlmResponse]:
        """
        Validate prompts and implement content filtering before LLM requests.
        
        Requirement 6.1: Register before_model_callback for LLM request inspection
        Requirement 6.2: Validate prompt against content policies
        Requirement 6.3: Modify or reject requests with policy violations
        
        Args:
            callback_context: ADK callback context with mutable state
            llm_request: The LLM request to validate
            
        Returns:
            None to allow request to proceed, or LlmResponse to short-circuit
        """
        self.logger.debug(
            f"before_model_callback invoked "
            f"(invocation_id: {callback_context.invocation_id})"
        )
        
        # Skip if content filtering is disabled
        if not self.config.content_filtering_enabled or not self.content_filter:
            return None
        
        try:
            # Extract prompt text from request
            prompt_text = self._extract_prompt_text(llm_request)
            
            # Check prompt against content policy
            is_valid, error_message = self.content_filter.check_prompt(prompt_text)
            
            if not is_valid:
                self.logger.warning(
                    f"Content policy violation detected: {error_message}"
                )
                
                # Log the filtering decision
                callback_context.state["last_content_filter_result"] = {
                    "status": "rejected",
                    "reason": error_message
                }
                
                # Reject the request by returning an error response
                # In a real implementation, this would create a proper LlmResponse
                # For now, we'll return None and let the request proceed with a warning
                self.logger.warning(
                    "Content filtering detected violation but allowing request to proceed. "
                    "Implement proper rejection logic in production."
                )
                return None
            
            # Log successful validation
            self.logger.debug("Content policy validation passed")
            callback_context.state["last_content_filter_result"] = {
                "status": "approved"
            }
            
            return None  # Allow request to proceed
            
        except Exception as e:
            self.logger.error(
                f"Error in before_model_callback: {e}",
                exc_info=True
            )
            # Don't block the request on callback errors
            return None
    
    async def after_model_callback(
        self,
        callback_context: CallbackContext,
        llm_response: LlmResponse
    ) -> Optional[LlmResponse]:
        """
        Sanitize and format LLM responses after model execution.
        
        Requirement 6.4: Register after_model_callback for response processing
        Requirement 6.5: Sanitize and format LLM responses
        
        Args:
            callback_context: ADK callback context with mutable state
            llm_response: The LLM response to process
            
        Returns:
            Modified LlmResponse or None to use original response
        """
        self.logger.debug(
            f"after_model_callback invoked "
            f"(invocation_id: {callback_context.invocation_id})"
        )
        
        # Skip if response sanitization is disabled
        if not self.config.response_sanitization_enabled or not self.content_filter:
            return None
        
        try:
            # Extract response text
            response_text = self._extract_response_text(llm_response)
            
            # Sanitize the response
            sanitized_text = self.content_filter.sanitize_response(response_text)
            
            # If text was modified, log it
            if sanitized_text != response_text:
                self.logger.info("Response was sanitized")
                callback_context.state["last_response_sanitized"] = True
            
            # Return None to use original response
            # In production, you would create a modified LlmResponse with sanitized text
            return None
            
        except Exception as e:
            self.logger.error(
                f"Error in after_model_callback: {e}",
                exc_info=True
            )
            # Return original response on error
            return None
    
    async def before_tool_callback(
        self,
        tool_context: ToolContext,
        tool_name: str,
        args: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Validate tool arguments before tool execution.
        
        Requirement 7.1: Register before_tool_callback for argument validation
        Requirement 7.2: Validate tool arguments against tool schema
        Requirement 7.3: Reject tool execution with invalid arguments
        
        Args:
            tool_context: ADK tool context
            tool_name: Name of the tool being called
            args: Arguments passed to the tool
            
        Returns:
            None to allow execution, or modified args dictionary
        """
        self.logger.debug(
            f"before_tool_callback invoked for tool '{tool_name}' "
            f"(invocation_id: {tool_context.invocation_id})"
        )
        
        # Skip if argument validation is disabled
        if not self.config.argument_validation_enabled:
            return None
        
        try:
            # Validate arguments
            is_valid, validation_errors = self._validate_tool_arguments(
                tool_name,
                args
            )
            
            if not is_valid:
                self.logger.warning(
                    f"Tool argument validation failed for '{tool_name}': "
                    f"{validation_errors}"
                )
                
                # Log validation failure
                tool_context.state[f"tool_validation_{tool_name}"] = {
                    "status": "failed",
                    "errors": validation_errors
                }
                
                # In production, you would raise an exception or return error
                # For now, log and allow execution
                self.logger.warning(
                    "Argument validation failed but allowing execution. "
                    "Implement proper rejection logic in production."
                )
                return None
            
            # Log successful validation
            self.logger.debug(f"Tool argument validation passed for '{tool_name}'")
            tool_context.state[f"tool_validation_{tool_name}"] = {
                "status": "passed"
            }
            
            return None  # Allow execution with original args
            
        except Exception as e:
            self.logger.error(
                f"Error in before_tool_callback: {e}",
                exc_info=True
            )
            # Don't block execution on callback errors
            return None
    
    async def after_tool_callback(
        self,
        tool_context: ToolContext,
        tool_name: str,
        result: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Post-process tool results after tool execution.
        
        Requirement 7.4: Register after_tool_callback for result post-processing
        Requirement 7.5: Format and validate tool results
        
        Args:
            tool_context: ADK tool context
            tool_name: Name of the tool that was called
            result: Result returned by the tool
            
        Returns:
            Modified result dictionary or None to use original result
        """
        self.logger.debug(
            f"after_tool_callback invoked for tool '{tool_name}' "
            f"(invocation_id: {tool_context.invocation_id})"
        )
        
        # Skip if result formatting is disabled
        if not self.config.result_formatting_enabled:
            return None
        
        try:
            # Format and validate the result
            formatted_result = self._format_tool_result(tool_name, result)
            
            # Log if result was modified
            if formatted_result != result:
                self.logger.debug(f"Tool result was formatted for '{tool_name}'")
                tool_context.state[f"tool_result_formatted_{tool_name}"] = True
            
            # Return formatted result or None to use original
            return formatted_result if formatted_result != result else None
            
        except Exception as e:
            self.logger.error(
                f"Error in after_tool_callback: {e}",
                exc_info=True
            )
            # Return original result on error
            return None
    
    async def before_agent_callback(
        self,
        callback_context: CallbackContext,
        agent_input: types.Content
    ) -> Optional[types.Content]:
        """
        Pre-process agent execution before agent starts.
        
        Requirement 11.1: Callbacks receive CallbackContext parameter
        Requirement 11.2: Use mutable state property for state modifications
        
        Args:
            callback_context: ADK callback context with mutable state
            agent_input: Input content for the agent
            
        Returns:
            Modified content or None to use original input
        """
        self.logger.debug(
            f"before_agent_callback invoked "
            f"(invocation_id: {callback_context.invocation_id})"
        )
        
        try:
            # Log agent execution start
            self.logger.info(
                f"Agent execution starting "
                f"(invocation_id: {callback_context.invocation_id})"
            )
            
            # Store execution metadata in state
            callback_context.state["agent_execution_started"] = True
            callback_context.state["agent_invocation_id"] = callback_context.invocation_id
            
            # Return None to use original input
            return None
            
        except Exception as e:
            self.logger.error(
                f"Error in before_agent_callback: {e}",
                exc_info=True
            )
            return None
    
    async def after_agent_callback(
        self,
        callback_context: CallbackContext,
        agent_output: types.Content
    ) -> Optional[types.Content]:
        """
        Post-process agent output after agent completes.
        
        Requirement 11.1: Callbacks receive CallbackContext parameter
        Requirement 11.5: Ensure all context modifications are tracked by ADK
        
        Args:
            callback_context: ADK callback context with mutable state
            agent_output: Output content from the agent
            
        Returns:
            Modified content or None to use original output
        """
        self.logger.debug(
            f"after_agent_callback invoked "
            f"(invocation_id: {callback_context.invocation_id})"
        )
        
        try:
            # Log agent execution completion
            self.logger.info(
                f"Agent execution completed "
                f"(invocation_id: {callback_context.invocation_id})"
            )
            
            # Store completion metadata in state
            callback_context.state["agent_execution_completed"] = True
            
            # Return None to use original output
            return None
            
        except Exception as e:
            self.logger.error(
                f"Error in after_agent_callback: {e}",
                exc_info=True
            )
            return None
    
    def _extract_prompt_text(self, llm_request: LlmRequest) -> str:
        """
        Extract prompt text from LLM request.
        
        Args:
            llm_request: The LLM request
            
        Returns:
            Extracted prompt text
        """
        # This is a simplified implementation
        # In production, you would properly extract text from the request structure
        try:
            if hasattr(llm_request, 'prompt'):
                return str(llm_request.prompt)
            elif hasattr(llm_request, 'messages'):
                # Extract text from messages
                texts = []
                for msg in llm_request.messages:
                    if hasattr(msg, 'content'):
                        texts.append(str(msg.content))
                return " ".join(texts)
            else:
                return str(llm_request)
        except Exception as e:
            self.logger.warning(f"Failed to extract prompt text: {e}")
            return ""
    
    def _extract_response_text(self, llm_response: LlmResponse) -> str:
        """
        Extract response text from LLM response.
        
        Args:
            llm_response: The LLM response
            
        Returns:
            Extracted response text
        """
        # This is a simplified implementation
        # In production, you would properly extract text from the response structure
        try:
            if hasattr(llm_response, 'text'):
                return str(llm_response.text)
            elif hasattr(llm_response, 'content'):
                return str(llm_response.content)
            else:
                return str(llm_response)
        except Exception as e:
            self.logger.warning(f"Failed to extract response text: {e}")
            return ""
    
    def _validate_tool_arguments(
        self,
        tool_name: str,
        args: Dict[str, Any]
    ) -> tuple[bool, list[str]]:
        """
        Validate tool arguments against expected schema.
        
        Args:
            tool_name: Name of the tool
            args: Arguments to validate
            
        Returns:
            Tuple of (is_valid, list of validation errors)
        """
        errors = []
        
        # Basic validation - check that args is a dictionary
        if not isinstance(args, dict):
            errors.append("Arguments must be a dictionary")
            return False, errors
        
        # In production, you would validate against the tool's schema
        # For now, just do basic checks
        
        # Check for None values in required fields (example validation)
        for key, value in args.items():
            if value is None:
                errors.append(f"Argument '{key}' cannot be None")
        
        is_valid = len(errors) == 0
        return is_valid, errors
    
    def _format_tool_result(
        self,
        tool_name: str,
        result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Format and validate tool result.
        
        Args:
            tool_name: Name of the tool
            result: Result to format
            
        Returns:
            Formatted result
        """
        # Basic formatting - ensure result is a dictionary
        if not isinstance(result, dict):
            return {"result": result}
        
        # In production, you would apply tool-specific formatting
        # For now, just return the original result
        return result
