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
    
    Enhanced with comprehensive error aggregation and context tracking
    for Requirements 6.1.
    """
    
    def __init__(
        self,
        workflow_id: str,
        message: str,
        node_id: Optional[str] = None,
        invocation_id: Optional[str] = None,
        cause: Optional[Exception] = None,
        context: Optional[Dict[str, Any]] = None,
        execution_context: Optional[Dict[str, Any]] = None,
        error_chain: Optional[list] = None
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
            execution_context: Optional execution context (node properties, inputs, etc.)
            error_chain: Optional list of previous errors in the workflow execution
        """
        self.workflow_id = workflow_id
        self.workflow_name = context.get("workflow_name") if context else None
        self.node_id = node_id
        self.invocation_id = invocation_id
        self.message = message
        self.cause = cause
        self.context = context or {}
        self.execution_context = execution_context or {}
        self.error_chain = error_chain or []
        self.timestamp = datetime.now(timezone.utc)
        
        # Add current error to chain for aggregation
        current_error_info = {
            "timestamp": self.timestamp.isoformat(),
            "node_id": node_id,
            "message": message,
            "error_type": type(cause).__name__ if cause else "WorkflowExecutionError",
            "invocation_id": invocation_id
        }
        self.error_chain.append(current_error_info)
        
        # Build full error message with enhanced context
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
        
        # Add error chain summary if multiple errors occurred
        if len(self.error_chain) > 1:
            full_message += f" [Error chain: {len(self.error_chain)} errors]"
        
        super().__init__(full_message)
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert the error to a dictionary for structured logging.
        
        Enhanced with comprehensive context and error aggregation
        for Requirements 6.1.
        
        Returns:
            Dictionary representation of the error with full context
        """
        error_dict = {
            "error_type": "WorkflowExecutionError",
            "workflow_id": self.workflow_id,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(),
            "error_chain_length": len(self.error_chain),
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
            
            # Add stack trace if available
            import traceback
            if hasattr(self.cause, '__traceback__') and self.cause.__traceback__:
                error_dict["cause"]["stack_trace"] = traceback.format_exception(
                    type(self.cause), self.cause, self.cause.__traceback__
                )
        
        if self.context:
            # Sanitize context before including
            error_dict["context"] = mask_sensitive_data(self.context)
        
        if self.execution_context:
            # Include execution context with sensitive data masked
            error_dict["execution_context"] = mask_sensitive_data(self.execution_context)
        
        if self.error_chain:
            # Include error aggregation chain
            error_dict["error_chain"] = [
                mask_sensitive_data(error_info) for error_info in self.error_chain
            ]
        
        return error_dict


class ErrorRecoveryStrategy:
    """
    Defines error recovery strategies for different types of errors.
    
    This class implements configurable error handling policies that determine
    whether to retry, skip, or terminate workflow execution based on error type
    and context.
    
    Validates: Requirements 6.2 - Error recovery strategies
    """
    
    # Error recovery actions
    RETRY = "retry"
    SKIP = "skip"
    TERMINATE = "terminate"
    
    # Error categories for classification
    TRANSIENT_ERRORS = {
        "ConnectionError", "TimeoutError", "TemporaryFailure",
        "ServiceUnavailable", "RateLimitExceeded"
    }
    
    CONFIGURATION_ERRORS = {
        "ConfigurationError", "ValidationError", "InvalidInput",
        "MissingConfiguration", "AuthenticationError"
    }
    
    CRITICAL_ERRORS = {
        "OutOfMemoryError", "SystemError", "SecurityError",
        "PermissionError", "DiskSpaceError"
    }
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize error recovery strategy.
        
        Args:
            config: Optional configuration for error handling policies
        """
        self.config = config or {}
        self.logger = logging.getLogger(f"{__name__}.ErrorRecoveryStrategy")
        
        # Default retry configuration
        self.max_retries = self.config.get("max_retries", 3)
        self.retry_delay = self.config.get("retry_delay", 1.0)
        self.exponential_backoff = self.config.get("exponential_backoff", True)
        
        # Error handling policies
        self.error_policies = self.config.get("error_policies", {
            "default": self.TERMINATE,
            "transient": self.RETRY,
            "configuration": self.TERMINATE,
            "critical": self.TERMINATE
        })
    
    def classify_error(self, error: Exception) -> str:
        """
        Classify an error into a category for recovery strategy determination.
        
        Args:
            error: The exception to classify
            
        Returns:
            Error category string
        """
        error_type = type(error).__name__
        
        if error_type in self.TRANSIENT_ERRORS:
            return "transient"
        elif error_type in self.CONFIGURATION_ERRORS:
            return "configuration"
        elif error_type in self.CRITICAL_ERRORS:
            return "critical"
        else:
            return "default"
    
    def determine_recovery_action(
        self,
        error: Exception,
        node_id: Optional[str] = None,
        retry_count: int = 0,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Determine the appropriate recovery action for an error.
        
        Args:
            error: The exception that occurred
            node_id: Optional ID of the node where error occurred
            retry_count: Number of retries already attempted
            context: Optional additional context
            
        Returns:
            Dictionary containing recovery action and parameters
        """
        error_category = self.classify_error(error)
        policy = self.error_policies.get(error_category, self.error_policies["default"])
        
        recovery_info = {
            "action": policy,
            "error_category": error_category,
            "error_type": type(error).__name__,
            "retry_count": retry_count,
            "node_id": node_id,
            "reason": f"Error classified as {error_category}, policy is {policy}"
        }
        
        # Apply retry logic for transient errors
        if policy == self.RETRY:
            if retry_count >= self.max_retries:
                recovery_info["action"] = self.TERMINATE
                recovery_info["reason"] = f"Max retries ({self.max_retries}) exceeded"
            else:
                # Calculate retry delay with exponential backoff
                if self.exponential_backoff:
                    delay = self.retry_delay * (2 ** retry_count)
                else:
                    delay = self.retry_delay
                
                recovery_info["retry_delay"] = delay
                recovery_info["reason"] = f"Transient error, retry {retry_count + 1}/{self.max_retries}"
        
        # Log recovery decision
        self.logger.info(
            f"Error recovery decision: {recovery_info['action']} "
            f"for {error_category} error in node {node_id or 'unknown'}",
            extra={
                "recovery_info": recovery_info,
                "error_message": str(error)
            }
        )
        
        return recovery_info


class WorkflowErrorAggregator:
    """
    Aggregates errors across workflow execution for comprehensive error tracking.
    
    This class maintains a record of all errors that occur during workflow
    execution, enabling comprehensive error reporting and analysis.
    
    Validates: Requirements 6.1 - Error aggregation across workflow execution
    """
    
    def __init__(self, workflow_id: str, workflow_name: str, recovery_strategy: Optional[ErrorRecoveryStrategy] = None):
        """
        Initialize the error aggregator.
        
        Args:
            workflow_id: ID of the workflow
            workflow_name: Name of the workflow
            recovery_strategy: Optional error recovery strategy
        """
        self.workflow_id = workflow_id
        self.workflow_name = workflow_name
        self.errors: list = []
        self.warnings: list = []
        self.recovery_actions: list = []
        self.start_time = datetime.now(timezone.utc)
        self.recovery_strategy = recovery_strategy or ErrorRecoveryStrategy()
        self.logger = StructuredLogger(
            "workflow_engine.error_aggregator",
            workflow_id=workflow_id,
            workflow_name=workflow_name
        )
    
    def add_error(
        self,
        error: Exception,
        node_id: Optional[str] = None,
        invocation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        retry_count: int = 0
    ) -> Dict[str, Any]:
        """
        Add an error to the aggregation and determine recovery action.
        
        Args:
            error: The exception that occurred
            node_id: Optional ID of the node where error occurred
            invocation_id: Optional ADK invocation ID
            context: Optional additional context
            retry_count: Number of retries already attempted
            
        Returns:
            Recovery action information
        """
        # Determine recovery action
        recovery_action = self.recovery_strategy.determine_recovery_action(
            error=error,
            node_id=node_id,
            retry_count=retry_count,
            context=context
        )
        
        error_info = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error_type": type(error).__name__,
            "message": str(error),
            "node_id": node_id,
            "invocation_id": invocation_id,
            "context": mask_sensitive_data(context) if context else None,
            "recovery_action": recovery_action
        }
        
        self.errors.append(error_info)
        self.recovery_actions.append(recovery_action)
        
        self.logger.error(
            f"Error added to aggregation: {error} - Recovery action: {recovery_action['action']}",
            extra={
                "error_count": len(self.errors),
                "node_id": node_id,
                "invocation_id": invocation_id,
                "recovery_action": recovery_action
            }
        )
        
        return recovery_action
    
    def add_warning(
        self,
        message: str,
        node_id: Optional[str] = None,
        invocation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Add a warning to the aggregation.
        
        Args:
            message: Warning message
            node_id: Optional ID of the node where warning occurred
            invocation_id: Optional ADK invocation ID
            context: Optional additional context
        """
        warning_info = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "message": message,
            "node_id": node_id,
            "invocation_id": invocation_id,
            "context": mask_sensitive_data(context) if context else None
        }
        
        self.warnings.append(warning_info)
        
        self.logger.warning(
            f"Warning added to aggregation: {message}",
            extra={
                "warning_count": len(self.warnings),
                "node_id": node_id,
                "invocation_id": invocation_id
            }
        )
    
    def get_summary(self) -> Dict[str, Any]:
        """
        Get a summary of all errors, warnings, and recovery actions.
        
        Returns:
            Dictionary containing comprehensive error and recovery summary
        """
        execution_duration = (datetime.now(timezone.utc) - self.start_time).total_seconds()
        
        # Analyze recovery actions
        recovery_stats = {
            "retry_count": sum(1 for action in self.recovery_actions if action["action"] == "retry"),
            "skip_count": sum(1 for action in self.recovery_actions if action["action"] == "skip"),
            "terminate_count": sum(1 for action in self.recovery_actions if action["action"] == "terminate")
        }
        
        return {
            "workflow_id": self.workflow_id,
            "workflow_name": self.workflow_name,
            "execution_duration_seconds": execution_duration,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "recovery_actions_count": len(self.recovery_actions),
            "recovery_stats": recovery_stats,
            "errors": self.errors,
            "warnings": self.warnings,
            "recovery_actions": self.recovery_actions,
            "has_errors": len(self.errors) > 0,
            "has_warnings": len(self.warnings) > 0,
            "has_recoverable_errors": recovery_stats["retry_count"] > 0 or recovery_stats["skip_count"] > 0
        }
    
    def log_summary(self) -> None:
        """
        Log a summary of all errors and warnings.
        """
        summary = self.get_summary()
        
        if summary["has_errors"] or summary["has_warnings"]:
            self.logger.error(
                f"Workflow execution completed with {summary['error_count']} error(s) "
                f"and {summary['warning_count']} warning(s)",
                extra=summary
            )
        else:
            self.logger.info(
                "Workflow execution completed without errors or warnings",
                extra=summary
            )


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
    Recursively mask sensitive data in a data structure and ensure JSON serializability.
    
    This function searches for keys containing sensitive terms (like "password",
    "api_key", etc.) and replaces their values with "***REDACTED***".
    It also converts non-JSON-serializable objects to string representations.
    
    Args:
        data: Data to mask (can be dict, list, str, or other types)
    
    Returns:
        Masked copy of the data that is JSON-serializable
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
    
    elif isinstance(data, (int, float, bool, type(None))):
        # Primitive types are safe
        return data
    
    else:
        # For non-serializable types (like ADK Content, Part, etc.),
        # convert to string representation to prevent JSON serialization errors
        try:
            # Try to check if it's JSON-serializable
            import json
            json.dumps(data)
            return data
        except (TypeError, ValueError):
            # Not serializable, convert to string
            # Check for Pydantic models that have a model_dump method
            if hasattr(data, 'model_dump'):
                try:
                    return mask_sensitive_data(data.model_dump())
                except Exception:
                    return str(data)
            # Check for objects with a to_dict method
            elif hasattr(data, 'to_dict'):
                try:
                    return mask_sensitive_data(data.to_dict())
                except Exception:
                    return str(data)
            else:
                return str(data)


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


class WorkflowExecutionReporter:
    """
    Comprehensive reporting for workflow execution completion and failures.
    
    This class provides detailed success confirmation reporting and failure
    diagnostics with specific failure points, tracking all completed steps.
    
    Validates: Requirements 6.3, 6.4 - Completion and failure reporting
    """
    
    def __init__(self, workflow_id: str, workflow_name: str):
        """
        Initialize the execution reporter.
        
        Args:
            workflow_id: ID of the workflow
            workflow_name: Name of the workflow
        """
        self.workflow_id = workflow_id
        self.workflow_name = workflow_name
        self.start_time = datetime.now(timezone.utc)
        self.end_time: Optional[datetime] = None
        self.completed_steps: list = []
        self.failed_steps: list = []
        self.skipped_steps: list = []
        self.final_status: Optional[str] = None
        self.final_output: Optional[Any] = None
        self.logger = StructuredLogger(
            "workflow_engine.execution_reporter",
            workflow_id=workflow_id,
            workflow_name=workflow_name
        )
    
    def add_completed_step(
        self,
        step_id: str,
        step_type: str,
        outputs: Optional[Dict[str, Any]] = None,
        duration_ms: Optional[float] = None,
        node_id: Optional[str] = None
    ) -> None:
        """
        Record a successfully completed step.
        
        Args:
            step_id: Unique identifier for the step
            step_type: Type of step (e.g., "node_execution", "event_processing")
            outputs: Optional outputs from the step
            duration_ms: Optional execution duration in milliseconds
            node_id: Optional node ID if step is node execution
        """
        step_info = {
            "step_id": step_id,
            "step_type": step_type,
            "node_id": node_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "duration_ms": duration_ms,
            "outputs": mask_sensitive_data(outputs) if outputs else None,
            "status": "completed"
        }
        
        self.completed_steps.append(step_info)
        
        self.logger.info(
            f"Step completed: {step_id} ({step_type})",
            extra={
                "step_info": step_info,
                "total_completed": len(self.completed_steps)
            }
        )
    
    def add_failed_step(
        self,
        step_id: str,
        step_type: str,
        error: Exception,
        inputs: Optional[Dict[str, Any]] = None,
        node_id: Optional[str] = None,
        recovery_action: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Record a failed step with failure diagnostics.
        
        Args:
            step_id: Unique identifier for the step
            step_type: Type of step that failed
            error: The exception that caused the failure
            inputs: Optional inputs that caused the failure
            node_id: Optional node ID if step is node execution
            recovery_action: Optional recovery action taken
        """
        step_info = {
            "step_id": step_id,
            "step_type": step_type,
            "node_id": node_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error_type": type(error).__name__,
            "error_message": str(error),
            "inputs": mask_sensitive_data(inputs) if inputs else None,
            "recovery_action": recovery_action,
            "status": "failed"
        }
        
        self.failed_steps.append(step_info)
        
        self.logger.error(
            f"Step failed: {step_id} ({step_type}) - {error}",
            extra={
                "step_info": step_info,
                "total_failed": len(self.failed_steps)
            },
            exc_info=error
        )
    
    def add_skipped_step(
        self,
        step_id: str,
        step_type: str,
        reason: str,
        node_id: Optional[str] = None
    ) -> None:
        """
        Record a skipped step.
        
        Args:
            step_id: Unique identifier for the step
            step_type: Type of step that was skipped
            reason: Reason why the step was skipped
            node_id: Optional node ID if step is node execution
        """
        step_info = {
            "step_id": step_id,
            "step_type": step_type,
            "node_id": node_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "reason": reason,
            "status": "skipped"
        }
        
        self.skipped_steps.append(step_info)
        
        self.logger.warning(
            f"Step skipped: {step_id} ({step_type}) - {reason}",
            extra={
                "step_info": step_info,
                "total_skipped": len(self.skipped_steps)
            }
        )
    
    def set_final_status(
        self,
        status: str,
        final_output: Optional[Any] = None,
        error: Optional[Exception] = None
    ) -> None:
        """
        Set the final execution status.
        
        Args:
            status: Final status ("success", "failed", "terminated")
            final_output: Optional final output from workflow
            error: Optional final error if workflow failed
        """
        self.end_time = datetime.now(timezone.utc)
        self.final_status = status
        self.final_output = final_output
        
        if error:
            self.logger.error(
                f"Workflow execution {status}: {error}",
                extra={
                    "final_status": status,
                    "execution_duration": self.get_execution_duration(),
                    "error_type": type(error).__name__
                },
                exc_info=error
            )
        else:
            self.logger.info(
                f"Workflow execution {status}",
                extra={
                    "final_status": status,
                    "execution_duration": self.get_execution_duration(),
                    "has_output": final_output is not None
                }
            )
    
    def get_execution_duration(self) -> float:
        """
        Get the execution duration in seconds.
        
        Returns:
            Execution duration in seconds
        """
        end_time = self.end_time or datetime.now(timezone.utc)
        return (end_time - self.start_time).total_seconds()
    
    def generate_success_report(self) -> Dict[str, Any]:
        """
        Generate a comprehensive success confirmation report.
        
        Validates: Requirements 6.3 - Success confirmation reporting
        
        Returns:
            Dictionary containing detailed success report
        """
        return {
            "workflow_id": self.workflow_id,
            "workflow_name": self.workflow_name,
            "status": "success",
            "execution_duration_seconds": self.get_execution_duration(),
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "steps_summary": {
                "total_steps": len(self.completed_steps) + len(self.failed_steps) + len(self.skipped_steps),
                "completed_steps": len(self.completed_steps),
                "failed_steps": len(self.failed_steps),
                "skipped_steps": len(self.skipped_steps),
                "success_rate": len(self.completed_steps) / max(1, len(self.completed_steps) + len(self.failed_steps))
            },
            "completed_steps": self.completed_steps,
            "final_output": mask_sensitive_data(self.final_output) if self.final_output else None,
            "report_type": "success_confirmation"
        }
    
    def generate_failure_report(self) -> Dict[str, Any]:
        """
        Generate comprehensive failure diagnostics report.
        
        Validates: Requirements 6.4 - Failure diagnostics with specific failure points
        
        Returns:
            Dictionary containing detailed failure diagnostics
        """
        # Identify failure points
        failure_points = []
        for failed_step in self.failed_steps:
            failure_point = {
                "step_id": failed_step["step_id"],
                "node_id": failed_step.get("node_id"),
                "error_type": failed_step["error_type"],
                "error_message": failed_step["error_message"],
                "timestamp": failed_step["timestamp"],
                "recovery_attempted": failed_step.get("recovery_action") is not None
            }
            failure_points.append(failure_point)
        
        # Determine root cause (first failure)
        root_cause = failure_points[0] if failure_points else None
        
        return {
            "workflow_id": self.workflow_id,
            "workflow_name": self.workflow_name,
            "status": "failed",
            "execution_duration_seconds": self.get_execution_duration(),
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "failure_summary": {
                "total_failures": len(self.failed_steps),
                "failure_points": failure_points,
                "root_cause": root_cause,
                "steps_completed_before_failure": len(self.completed_steps),
                "steps_skipped_due_to_failure": len(self.skipped_steps)
            },
            "completed_steps": self.completed_steps,
            "failed_steps": self.failed_steps,
            "skipped_steps": self.skipped_steps,
            "diagnostic_info": {
                "first_failure_time": failure_points[0]["timestamp"] if failure_points else None,
                "last_failure_time": failure_points[-1]["timestamp"] if failure_points else None,
                "failure_cascade": len(failure_points) > 1,
                "recovery_attempts": sum(1 for fp in failure_points if fp["recovery_attempted"])
            },
            "report_type": "failure_diagnostics"
        }
    
    def generate_comprehensive_report(self) -> Dict[str, Any]:
        """
        Generate a comprehensive execution report regardless of final status.
        
        Returns:
            Dictionary containing complete execution report
        """
        if self.final_status == "success":
            return self.generate_success_report()
        else:
            return self.generate_failure_report()
    
    def log_final_report(self) -> None:
        """
        Log the final comprehensive report.
        """
        report = self.generate_comprehensive_report()
        
        if report["status"] == "success":
            self.logger.info(
                f"SUCCESS: Workflow '{self.workflow_name}' completed successfully",
                extra={"execution_report": report}
            )
        else:
            self.logger.error(
                f"FAILURE: Workflow '{self.workflow_name}' failed",
                extra={"execution_report": report}
            )


def create_error_recovery_config(
    max_retries: int = 3,
    retry_delay: float = 1.0,
    exponential_backoff: bool = True,
    custom_policies: Optional[Dict[str, str]] = None
) -> Dict[str, Any]:
    """
    Create an error recovery configuration.
    
    Args:
        max_retries: Maximum number of retries for transient errors
        retry_delay: Base delay between retries in seconds
        exponential_backoff: Whether to use exponential backoff for retries
        custom_policies: Optional custom error handling policies
        
    Returns:
        Error recovery configuration dictionary
    """
    config = {
        "max_retries": max_retries,
        "retry_delay": retry_delay,
        "exponential_backoff": exponential_backoff,
        "error_policies": {
            "default": ErrorRecoveryStrategy.TERMINATE,
            "transient": ErrorRecoveryStrategy.RETRY,
            "configuration": ErrorRecoveryStrategy.TERMINATE,
            "critical": ErrorRecoveryStrategy.TERMINATE
        }
    }
    
    if custom_policies:
        config["error_policies"].update(custom_policies)
    
    return config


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
