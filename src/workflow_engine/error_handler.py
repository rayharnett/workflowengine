"""
Error handling and structured logging for the workflow engine.

This module provides:
- WorkflowExecutionError exception for workflow-level failures
- Structured JSON logging with context tracking
- Credential masking in logs
- Debug logging utilities for callbacks and tools
"""

import logging
import json
import re
import sys
import inspect
from typing import Any, Dict, Optional, Set
from datetime import datetime, timezone
from functools import wraps


# Sensitive terms that should be masked in logs
SENSITIVE_TERMS: Set[str] = {
    "password", "passwd", "pwd",
    "api_key", "apikey", "api-key",
    "secret", "token", "auth", "authorization",
    "credential", "credentials",
    "private_key", "privatekey", "private-key",
    "access_key", "accesskey", "access-key",
    "session_id", "sessionid",
}


class WorkflowExecutionError(Exception):
    """
    Exception raised when workflow execution fails.
    
    This exception includes rich context about the failure including
    workflow ID, node ID, invocation ID, and the underlying cause. It enables 
    proper error tracking and debugging across workflow executions.
    """
    
    def __init__(
        self,
        workflow_id: str,
        message: str,
        node_id: Optional[str] = None,
        invocation_id: Optional[str] = None,
        cause: Optional[Exception] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize the workflow execution error.
        
        Args:
            workflow_id: ID of the workflow that failed
            message: Error message describing the failure
            node_id: Optional ID of the node where failure occurred
            invocation_id: Optional ADK invocation ID for tracing
            cause: Optional underlying exception that caused the failure
            context: Optional additional context (input data, state, etc.)
        """
        self.workflow_id = workflow_id
        self.workflow_name = context.get("workflow_name") if context else None
        self.node_id = node_id
        self.invocation_id = invocation_id
        self.message = message
        self.cause = cause
        self.context = context or {}
        self.timestamp = datetime.now(timezone.utc)
        
        # Build full error message
        full_message = f"Workflow {workflow_id}"
        if self.workflow_name:
            full_message += f" ({self.workflow_name})"
        if node_id:
            full_message += f" - Node {node_id}"
        if invocation_id:
            full_message += f" - Invocation {invocation_id}"
        full_message += f": {message}"
        
        if cause:
            full_message += f" (caused by: {type(cause).__name__}: {cause})"
        
        super().__init__(full_message)
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert the error to a dictionary for structured logging.
        
        Returns:
            Dictionary representation of the error
        """
        error_dict = {
            "error_type": "WorkflowExecutionError",
            "workflow_id": self.workflow_id,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(),
        }
        
        if self.workflow_name:
            error_dict["workflow_name"] = self.workflow_name
        
        if self.node_id:
            error_dict["node_id"] = self.node_id
        
        if self.invocation_id:
            error_dict["invocation_id"] = self.invocation_id
        
        if self.cause:
            error_dict["cause"] = {
                "type": type(self.cause).__name__,
                "message": str(self.cause),
            }
        
        if self.context:
            # Sanitize context before including
            error_dict["context"] = mask_sensitive_data(self.context)
        
        return error_dict


class CallbackErrorHandler:
    """
    Handler for gracefully managing errors in ADK callbacks.
    
    This handler ensures that callback errors don't crash the entire workflow
    execution. Instead, errors are logged with full context and the workflow
    continues when possible.
    """
    
    @staticmethod
    def handle_callback_error(
        callback_name: str,
        error: Exception,
        workflow_id: str,
        workflow_name: str,
        invocation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Handle errors in callbacks gracefully.
        
        This method logs callback errors with full context but doesn't
        re-raise them, allowing the workflow to continue execution.
        
        Args:
            callback_name: Name of the callback that failed
            error: The exception that occurred
            workflow_id: ID of the workflow
            workflow_name: Name of the workflow
            invocation_id: Optional ADK invocation ID for tracing
            context: Optional additional context about the callback
        """
        logger = StructuredLogger(
            "workflow_engine.callbacks",
            workflow_id=workflow_id,
            workflow_name=workflow_name,
            invocation_id=invocation_id
        )
        
        extra = {
            "callback_name": callback_name,
            "error_type": type(error).__name__,
        }
        
        if context:
            extra["context"] = context
        
        logger.error(
            f"Callback {callback_name} failed in invocation {invocation_id or 'unknown'}",
            extra=extra,
            exc_info=error
        )
    
    @staticmethod
    def handle_tool_callback_error(
        callback_name: str,
        tool_name: str,
        error: Exception,
        workflow_id: str,
        workflow_name: str,
        node_id: str,
        invocation_id: Optional[str] = None,
        arguments: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Handle errors in tool callbacks gracefully.
        
        This method logs tool callback errors with full context including
        the tool name and arguments.
        
        Args:
            callback_name: Name of the callback that failed
            tool_name: Name of the tool being executed
            error: The exception that occurred
            workflow_id: ID of the workflow
            workflow_name: Name of the workflow
            node_id: ID of the node executing the tool
            invocation_id: Optional ADK invocation ID for tracing
            arguments: Optional tool arguments
        """
        logger = StructuredLogger(
            "workflow_engine.callbacks",
            workflow_id=workflow_id,
            workflow_name=workflow_name,
            node_id=node_id,
            invocation_id=invocation_id
        )
        
        extra = {
            "callback_name": callback_name,
            "tool_name": tool_name,
            "error_type": type(error).__name__,
        }
        
        if arguments:
            extra["arguments"] = arguments
        
        logger.error(
            f"Tool callback {callback_name} failed for tool {tool_name} in invocation {invocation_id or 'unknown'}",
            extra=extra,
            exc_info=error
        )


class StructuredLogger:
    """
    Structured logger that outputs JSON-formatted logs with context tracking.
    
    This logger automatically includes workflow and node context in all log
    messages, and masks sensitive data like credentials and API keys.
    """
    
    def __init__(
        self,
        name: str,
        workflow_id: Optional[str] = None,
        workflow_name: Optional[str] = None,
        node_id: Optional[str] = None,
        invocation_id: Optional[str] = None
    ):
        """
        Initialize the structured logger.
        
        Args:
            name: Logger name (typically module name)
            workflow_id: Optional workflow ID for context
            workflow_name: Optional workflow name for context
            node_id: Optional node ID for context
            invocation_id: Optional ADK invocation ID for tracing
        """
        self.logger = logging.getLogger(name)
        self.workflow_id = workflow_id
        self.workflow_name = workflow_name
        self.node_id = node_id
        self.invocation_id = invocation_id
    
    def _build_log_record(
        self,
        level: str,
        message: str,
        extra: Optional[Dict[str, Any]] = None,
        exc_info: Optional[Exception] = None
    ) -> Dict[str, Any]:
        """
        Build a structured log record.
        
        Args:
            level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            message: Log message
            extra: Optional extra data to include
            exc_info: Optional exception information
        
        Returns:
            Dictionary representing the log record
        """
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "message": message,
        }
        
        # Add context if available
        if self.workflow_id:
            record["workflow_id"] = self.workflow_id
        if self.workflow_name:
            record["workflow_name"] = self.workflow_name
        if self.node_id:
            record["node_id"] = self.node_id
        if self.invocation_id:
            record["invocation_id"] = self.invocation_id
        
        # Add extra data (masked)
        if extra:
            record["extra"] = mask_sensitive_data(extra)
        
        # Add exception info
        if exc_info:
            record["exception"] = {
                "type": type(exc_info).__name__,
                "message": str(exc_info),
            }
        
        return record
    
    def debug(self, message: str, extra: Optional[Dict[str, Any]] = None) -> None:
        """Log a debug message."""
        if self.logger.isEnabledFor(logging.DEBUG):
            record = self._build_log_record("DEBUG", message, extra)
            self.logger.debug(json.dumps(record))
    
    def info(self, message: str, extra: Optional[Dict[str, Any]] = None) -> None:
        """Log an info message."""
        if self.logger.isEnabledFor(logging.INFO):
            record = self._build_log_record("INFO", message, extra)
            self.logger.info(json.dumps(record))
    
    def warning(self, message: str, extra: Optional[Dict[str, Any]] = None) -> None:
        """Log a warning message."""
        if self.logger.isEnabledFor(logging.WARNING):
            record = self._build_log_record("WARNING", message, extra)
            self.logger.warning(json.dumps(record))
    
    def error(
        self,
        message: str,
        extra: Optional[Dict[str, Any]] = None,
        exc_info: Optional[Exception] = None
    ) -> None:
        """Log an error message."""
        if self.logger.isEnabledFor(logging.ERROR):
            record = self._build_log_record("ERROR", message, extra, exc_info)
            self.logger.error(json.dumps(record))
    
    def critical(
        self,
        message: str,
        extra: Optional[Dict[str, Any]] = None,
        exc_info: Optional[Exception] = None
    ) -> None:
        """Log a critical message."""
        if self.logger.isEnabledFor(logging.CRITICAL):
            record = self._build_log_record("CRITICAL", message, extra, exc_info)
            self.logger.critical(json.dumps(record))
    
    def with_context(
        self,
        workflow_id: Optional[str] = None,
        workflow_name: Optional[str] = None,
        node_id: Optional[str] = None,
        invocation_id: Optional[str] = None
    ) -> "StructuredLogger":
        """
        Create a new logger with updated context.
        
        Args:
            workflow_id: Workflow ID to add/update
            workflow_name: Workflow name to add/update
            node_id: Node ID to add/update
            invocation_id: Invocation ID to add/update
        
        Returns:
            New StructuredLogger with updated context
        """
        return StructuredLogger(
            name=self.logger.name,
            workflow_id=workflow_id or self.workflow_id,
            workflow_name=workflow_name or self.workflow_name,
            node_id=node_id or self.node_id,
            invocation_id=invocation_id or self.invocation_id
        )


def mask_sensitive_data(data: Any) -> Any:
    """
    Recursively mask sensitive data in a data structure.
    
    This function searches for keys containing sensitive terms (like "password",
    "api_key", etc.) and replaces their values with "***REDACTED***".
    
    Args:
        data: Data to mask (can be dict, list, str, or other types)
    
    Returns:
        Masked copy of the data
    """
    if isinstance(data, dict):
        masked = {}
        for key, value in data.items():
            # Check if key contains sensitive terms (case-insensitive)
            key_lower = key.lower()
            if any(sensitive in key_lower for sensitive in SENSITIVE_TERMS):
                masked[key] = "***REDACTED***"
            else:
                # Recursively mask nested structures
                masked[key] = mask_sensitive_data(value)
        return masked
    
    elif isinstance(data, list):
        return [mask_sensitive_data(item) for item in data]
    
    elif isinstance(data, str):
        # Mask patterns that look like credentials in strings
        # e.g., "password=secret123" -> "password=***REDACTED***"
        masked = data
        for term in SENSITIVE_TERMS:
            # Pattern: term followed by =, :, or space, then value
            pattern = rf'({term}\s*[=:]\s*)([^\s,;)}}]+)'
            masked = re.sub(
                pattern,
                r'\1***REDACTED***',
                masked,
                flags=re.IGNORECASE
            )
        return masked
    
    else:
        # Return other types unchanged
        return data


def setup_logging(
    log_level: str = "INFO",
    json_format: bool = False,
    log_file: Optional[str] = None
) -> None:
    """
    Set up logging configuration for the workflow engine.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        json_format: If True, use JSON formatting for all logs
        log_file: Optional file path to write logs to
    """
    # Convert log level string to logging constant
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    # Create formatter
    if json_format:
        # For JSON format, we'll use a simple formatter since StructuredLogger
        # already creates JSON records
        formatter = logging.Formatter('%(message)s')
    else:
        # Standard format with timestamp, level, name, and message
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    
    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Add console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # Add file handler if specified
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    # Set level for workflow engine loggers
    logging.getLogger('workflow_engine').setLevel(numeric_level)


def log_node_execution(
    workflow_id: str,
    workflow_name: str,
    node_id: str,
    node_type: str,
    inputs: Dict[str, Any],
    timestamp: Optional[datetime] = None
) -> None:
    """
    Log the start of node execution with context.
    
    This function logs node execution in a structured format that includes
    all relevant context and masks sensitive data.
    
    Args:
        workflow_id: ID of the workflow
        workflow_name: Name of the workflow
        node_id: ID of the node being executed
        node_type: Type of the node (e.g., "llm-prompt")
        inputs: Input data for the node
        timestamp: Optional timestamp (defaults to now)
    """
    logger = StructuredLogger(
        "workflow_engine.execution",
        workflow_id=workflow_id,
        workflow_name=workflow_name,
        node_id=node_id
    )
    
    logger.info(
        f"Executing node {node_id} (type: {node_type})",
        extra={
            "node_type": node_type,
            "inputs": inputs,
            "timestamp": (timestamp or datetime.now(timezone.utc)).isoformat(),
        }
    )


def log_node_completion(
    workflow_id: str,
    workflow_name: str,
    node_id: str,
    outputs: Dict[str, Any],
    duration_ms: Optional[float] = None
) -> None:
    """
    Log the completion of node execution.
    
    Args:
        workflow_id: ID of the workflow
        workflow_name: Name of the workflow
        node_id: ID of the node that completed
        outputs: Output data from the node
        duration_ms: Optional execution duration in milliseconds
    """
    logger = StructuredLogger(
        "workflow_engine.execution",
        workflow_id=workflow_id,
        workflow_name=workflow_name,
        node_id=node_id
    )
    
    extra = {"outputs": outputs}
    if duration_ms is not None:
        extra["duration_ms"] = duration_ms
    
    logger.info(f"Completed node {node_id}", extra=extra)


def log_node_failure(
    workflow_id: str,
    workflow_name: str,
    node_id: str,
    error: Exception,
    inputs: Optional[Dict[str, Any]] = None,
    invocation_id: Optional[str] = None
) -> None:
    """
    Log a node execution failure with full context.
    
    Args:
        workflow_id: ID of the workflow
        workflow_name: Name of the workflow
        node_id: ID of the node that failed
        error: The exception that occurred
        inputs: Optional input data that caused the failure
        invocation_id: Optional ADK invocation ID for tracing
    """
    logger = StructuredLogger(
        "workflow_engine.execution",
        workflow_id=workflow_id,
        workflow_name=workflow_name,
        node_id=node_id,
        invocation_id=invocation_id
    )
    
    extra = {}
    if inputs:
        extra["inputs"] = inputs
    
    logger.error(
        f"Node {node_id} execution failed: {error}",
        extra=extra,
        exc_info=error
    )


def log_workflow_completion(
    workflow_id: str,
    workflow_name: str,
    final_output: Any,
    duration_ms: float,
    node_count: int
) -> None:
    """
    Log workflow completion with summary information.
    
    Args:
        workflow_id: ID of the workflow
        workflow_name: Name of the workflow
        final_output: Final output from the workflow
        duration_ms: Total execution duration in milliseconds
        node_count: Number of nodes executed
    """
    logger = StructuredLogger(
        "workflow_engine.execution",
        workflow_id=workflow_id,
        workflow_name=workflow_name
    )
    
    # Convert final_output to a JSON-serializable format
    try:
        # Try to convert to string if it's not JSON serializable
        import json
        json.dumps(final_output)
        serializable_output = final_output
    except (TypeError, ValueError):
        # If not serializable, convert to string representation
        serializable_output = str(final_output) if final_output else None
    
    logger.info(
        f"Workflow {workflow_name} completed successfully",
        extra={
            "final_output": serializable_output,
            "duration_ms": duration_ms,
            "node_count": node_count,
        }
    )


def log_callback_execution(
    callback_name: str,
    workflow_id: str,
    workflow_name: str,
    context: Dict[str, Any]
) -> None:
    """
    Log ADK callback execution for debugging.
    
    This is used when debug logging is enabled to trace callback execution.
    
    Args:
        callback_name: Name of the callback being executed
        workflow_id: ID of the workflow
        workflow_name: Name of the workflow
        context: Callback context data
    """
    logger = StructuredLogger(
        "workflow_engine.callbacks",
        workflow_id=workflow_id,
        workflow_name=workflow_name
    )
    
    logger.debug(
        f"Executing callback: {callback_name}",
        extra={"callback_name": callback_name, "context": context}
    )


def log_tool_execution(
    tool_name: str,
    workflow_id: str,
    workflow_name: str,
    node_id: str,
    arguments: Dict[str, Any]
) -> None:
    """
    Log ADK tool execution for debugging.
    
    This is used when debug logging is enabled to trace tool execution.
    
    Args:
        tool_name: Name of the tool being executed
        workflow_id: ID of the workflow
        workflow_name: Name of the workflow
        node_id: ID of the node executing the tool
        arguments: Tool arguments
    """
    logger = StructuredLogger(
        "workflow_engine.tools",
        workflow_id=workflow_id,
        workflow_name=workflow_name,
        node_id=node_id
    )
    
    logger.debug(
        f"Executing tool: {tool_name}",
        extra={"tool_name": tool_name, "arguments": arguments}
    )


def with_error_handling(
    workflow_id: str, 
    workflow_name: str, 
    node_id: Optional[str] = None,
    invocation_id: Optional[str] = None
):
    """
    Decorator to add error handling and logging to functions.
    
    This decorator catches exceptions, logs them with context, and
    re-raises them as WorkflowExecutionError.
    
    Args:
        workflow_id: ID of the workflow
        workflow_name: Name of the workflow
        node_id: Optional ID of the node
        invocation_id: Optional ADK invocation ID for tracing
    
    Returns:
        Decorator function
    """
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except WorkflowExecutionError:
                # Already a WorkflowExecutionError, just re-raise
                raise
            except Exception as e:
                # Log the error
                log_node_failure(
                    workflow_id=workflow_id,
                    workflow_name=workflow_name,
                    node_id=node_id or "unknown",
                    error=e,
                    invocation_id=invocation_id
                )
                
                # Wrap in WorkflowExecutionError
                raise WorkflowExecutionError(
                    workflow_id=workflow_id,
                    node_id=node_id,
                    invocation_id=invocation_id,
                    message=f"Execution failed: {e}",
                    cause=e,
                    context={"workflow_name": workflow_name}
                ) from e
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except WorkflowExecutionError:
                # Already a WorkflowExecutionError, just re-raise
                raise
            except Exception as e:
                # Log the error
                log_node_failure(
                    workflow_id=workflow_id,
                    workflow_name=workflow_name,
                    node_id=node_id or "unknown",
                    error=e,
                    invocation_id=invocation_id
                )
                
                # Wrap in WorkflowExecutionError
                raise WorkflowExecutionError(
                    workflow_id=workflow_id,
                    node_id=node_id,
                    invocation_id=invocation_id,
                    message=f"Execution failed: {e}",
                    cause=e,
                    context={"workflow_name": workflow_name}
                ) from e
        
        # Return appropriate wrapper based on whether function is async
        if inspect.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator
