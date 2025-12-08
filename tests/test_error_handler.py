"""Tests for error handling and logging module."""

import json
import logging
import pytest
from datetime import datetime, timezone
from unittest.mock import Mock, patch, MagicMock

from src.workflow_engine.error_handler import (
    WorkflowExecutionError,
    CallbackErrorHandler,
    StructuredLogger,
    mask_sensitive_data,
    setup_logging,
    log_node_execution,
    log_node_completion,
    log_node_failure,
    log_workflow_completion,
    log_callback_execution,
    log_tool_execution,
    with_error_handling,
)


class TestWorkflowExecutionError:
    """Tests for WorkflowExecutionError exception."""
    
    def test_basic_error_creation(self):
        """Test creating a basic WorkflowExecutionError."""
        error = WorkflowExecutionError(
            workflow_id="wf-123",
            message="Test error"
        )
        
        assert error.workflow_id == "wf-123"
        assert error.message == "Test error"
        assert error.node_id is None
        assert error.cause is None
        assert "wf-123" in str(error)
        assert "Test error" in str(error)
    
    def test_error_with_node_id(self):
        """Test error with node ID."""
        error = WorkflowExecutionError(
            workflow_id="wf-123",
            message="Node failed",
            node_id="node-456"
        )
        
        assert error.node_id == "node-456"
        assert "node-456" in str(error)
    
    def test_error_with_cause(self):
        """Test error with underlying cause."""
        cause = ValueError("Invalid input")
        error = WorkflowExecutionError(
            workflow_id="wf-123",
            message="Execution failed",
            cause=cause
        )
        
        assert error.cause is cause
        assert "ValueError" in str(error)
        assert "Invalid input" in str(error)
    
    def test_error_with_context(self):
        """Test error with additional context."""
        context = {
            "workflow_name": "Test Workflow",
            "input_data": {"key": "value"}
        }
        error = WorkflowExecutionError(
            workflow_id="wf-123",
            message="Test error",
            context=context
        )
        
        assert error.workflow_name == "Test Workflow"
        assert error.context == context
        assert "Test Workflow" in str(error)
    
    def test_error_to_dict(self):
        """Test converting error to dictionary."""
        cause = ValueError("Invalid input")
        context = {
            "workflow_name": "Test Workflow",
            "input_data": {"key": "value"}
        }
        error = WorkflowExecutionError(
            workflow_id="wf-123",
            message="Test error",
            node_id="node-456",
            invocation_id="inv-789",
            cause=cause,
            context=context
        )
        
        error_dict = error.to_dict()
        
        assert error_dict["error_type"] == "WorkflowExecutionError"
        assert error_dict["workflow_id"] == "wf-123"
        assert error_dict["workflow_name"] == "Test Workflow"
        assert error_dict["node_id"] == "node-456"
        assert error_dict["invocation_id"] == "inv-789"
        assert error_dict["message"] == "Test error"
        assert error_dict["cause"]["type"] == "ValueError"
        assert error_dict["cause"]["message"] == "Invalid input"
        assert "context" in error_dict
        assert "timestamp" in error_dict
    
    def test_error_with_invocation_id(self):
        """Test error with invocation ID."""
        error = WorkflowExecutionError(
            workflow_id="wf-123",
            message="Execution failed",
            node_id="node-456",
            invocation_id="inv-789"
        )
        
        assert error.invocation_id == "inv-789"
        assert "inv-789" in str(error)


class TestMaskSensitiveData:
    """Tests for mask_sensitive_data function."""
    
    def test_mask_password_in_dict(self):
        """Test masking password in dictionary."""
        data = {
            "username": "user123",
            "password": "secret123",
            "email": "user@example.com"
        }
        
        masked = mask_sensitive_data(data)
        
        assert masked["username"] == "user123"
        assert masked["password"] == "***REDACTED***"
        assert masked["email"] == "user@example.com"
    
    def test_mask_api_key_in_dict(self):
        """Test masking API key in dictionary."""
        data = {
            "api_key": "sk-1234567890",
            "apikey": "key123",
            "api-key": "another-key"
        }
        
        masked = mask_sensitive_data(data)
        
        assert masked["api_key"] == "***REDACTED***"
        assert masked["apikey"] == "***REDACTED***"
        assert masked["api-key"] == "***REDACTED***"
    
    def test_mask_nested_dict(self):
        """Test masking in nested dictionary."""
        data = {
            "config": {
                "username": "user123",
                "password": "secret123"
            },
            "settings": {
                "api_key": "key123"
            }
        }
        
        masked = mask_sensitive_data(data)
        
        assert masked["config"]["username"] == "user123"
        assert masked["config"]["password"] == "***REDACTED***"
        assert masked["settings"]["api_key"] == "***REDACTED***"
    
    def test_mask_in_list(self):
        """Test masking in list of dictionaries."""
        data = [
            {"username": "user1", "password": "pass1"},
            {"username": "user2", "token": "token123"}
        ]
        
        masked = mask_sensitive_data(data)
        
        assert masked[0]["username"] == "user1"
        assert masked[0]["password"] == "***REDACTED***"
        assert masked[1]["username"] == "user2"
        assert masked[1]["token"] == "***REDACTED***"
    
    def test_mask_in_string(self):
        """Test masking patterns in strings."""
        data = "username=user123 password=secret123 api_key=key123"
        
        masked = mask_sensitive_data(data)
        
        assert "user123" in masked
        assert "secret123" not in masked
        assert "***REDACTED***" in masked
    
    def test_mask_case_insensitive(self):
        """Test that masking is case-insensitive."""
        data = {
            "Password": "secret1",
            "API_KEY": "key1",
            "Secret": "secret2"
        }
        
        masked = mask_sensitive_data(data)
        
        assert masked["Password"] == "***REDACTED***"
        assert masked["API_KEY"] == "***REDACTED***"
        assert masked["Secret"] == "***REDACTED***"
    
    def test_mask_various_sensitive_terms(self):
        """Test masking various sensitive terms."""
        data = {
            "password": "pass1",
            "secret": "secret1",
            "token": "token1",
            "credential": "cred1",
            "private_key": "key1",
            "access_key": "access1",
            "normal_field": "value1"
        }
        
        masked = mask_sensitive_data(data)
        
        assert masked["password"] == "***REDACTED***"
        assert masked["secret"] == "***REDACTED***"
        assert masked["token"] == "***REDACTED***"
        assert masked["credential"] == "***REDACTED***"
        assert masked["private_key"] == "***REDACTED***"
        assert masked["access_key"] == "***REDACTED***"
        assert masked["normal_field"] == "value1"
    
    def test_mask_preserves_non_dict_types(self):
        """Test that non-dict types are preserved."""
        assert mask_sensitive_data(123) == 123
        assert mask_sensitive_data(True) is True
        assert mask_sensitive_data(None) is None


class TestStructuredLogger:
    """Tests for StructuredLogger class."""
    
    def test_logger_creation(self):
        """Test creating a structured logger."""
        logger = StructuredLogger(
            name="test.logger",
            workflow_id="wf-123",
            workflow_name="Test Workflow",
            node_id="node-456",
            invocation_id="inv-789"
        )
        
        assert logger.workflow_id == "wf-123"
        assert logger.workflow_name == "Test Workflow"
        assert logger.node_id == "node-456"
        assert logger.invocation_id == "inv-789"
    
    @patch('logging.getLogger')
    def test_info_logging(self, mock_get_logger):
        """Test info level logging."""
        mock_logger = Mock()
        mock_logger.isEnabledFor.return_value = True
        mock_get_logger.return_value = mock_logger
        
        logger = StructuredLogger(
            name="test.logger",
            workflow_id="wf-123"
        )
        
        logger.info("Test message", extra={"key": "value"})
        
        # Verify logger.info was called
        assert mock_logger.info.called
        
        # Get the logged message and parse it as JSON
        logged_message = mock_logger.info.call_args[0][0]
        log_record = json.loads(logged_message)
        
        assert log_record["level"] == "INFO"
        assert log_record["message"] == "Test message"
        assert log_record["workflow_id"] == "wf-123"
        assert log_record["extra"]["key"] == "value"
    
    @patch('logging.getLogger')
    def test_error_logging_with_exception(self, mock_get_logger):
        """Test error logging with exception info."""
        mock_logger = Mock()
        mock_logger.isEnabledFor.return_value = True
        mock_get_logger.return_value = mock_logger
        
        logger = StructuredLogger(name="test.logger")
        
        exc = ValueError("Test error")
        logger.error("Error occurred", exc_info=exc)
        
        # Verify logger.error was called
        assert mock_logger.error.called
        
        # Get the logged message and parse it as JSON
        logged_message = mock_logger.error.call_args[0][0]
        log_record = json.loads(logged_message)
        
        assert log_record["level"] == "ERROR"
        assert log_record["message"] == "Error occurred"
        assert log_record["exception"]["type"] == "ValueError"
        assert log_record["exception"]["message"] == "Test error"
    
    @patch('logging.getLogger')
    def test_logging_masks_sensitive_data(self, mock_get_logger):
        """Test that logging masks sensitive data in extra fields."""
        mock_logger = Mock()
        mock_logger.isEnabledFor.return_value = True
        mock_get_logger.return_value = mock_logger
        
        logger = StructuredLogger(name="test.logger")
        
        logger.info("Test", extra={"password": "secret123", "username": "user"})
        
        # Get the logged message and parse it as JSON
        logged_message = mock_logger.info.call_args[0][0]
        log_record = json.loads(logged_message)
        
        assert log_record["extra"]["password"] == "***REDACTED***"
        assert log_record["extra"]["username"] == "user"
    
    def test_with_context(self):
        """Test creating logger with updated context."""
        logger1 = StructuredLogger(
            name="test.logger",
            workflow_id="wf-123"
        )
        
        logger2 = logger1.with_context(
            workflow_name="Test Workflow",
            node_id="node-456",
            invocation_id="inv-789"
        )
        
        # Original logger unchanged
        assert logger1.workflow_id == "wf-123"
        assert logger1.workflow_name is None
        assert logger1.node_id is None
        assert logger1.invocation_id is None
        
        # New logger has updated context
        assert logger2.workflow_id == "wf-123"
        assert logger2.workflow_name == "Test Workflow"
        assert logger2.node_id == "node-456"
        assert logger2.invocation_id == "inv-789"


class TestSetupLogging:
    """Tests for setup_logging function."""
    
    @patch('logging.getLogger')
    @patch('logging.StreamHandler')
    def test_setup_logging_basic(self, mock_handler_class, mock_get_logger):
        """Test basic logging setup."""
        mock_root_logger = Mock()
        mock_root_logger.handlers = []
        mock_get_logger.return_value = mock_root_logger
        
        setup_logging(log_level="INFO")
        
        # Verify root logger was configured
        mock_root_logger.setLevel.assert_called()
        mock_root_logger.addHandler.assert_called()
    
    @patch('logging.getLogger')
    @patch('logging.StreamHandler')
    @patch('logging.FileHandler')
    def test_setup_logging_with_file(self, mock_file_handler, mock_stream_handler, mock_get_logger):
        """Test logging setup with file output."""
        mock_root_logger = Mock()
        mock_root_logger.handlers = []
        mock_get_logger.return_value = mock_root_logger
        
        setup_logging(log_level="DEBUG", log_file="test.log")
        
        # Verify file handler was created
        mock_file_handler.assert_called_with("test.log")


class TestLoggingFunctions:
    """Tests for logging utility functions."""
    
    @patch('src.workflow_engine.error_handler.StructuredLogger')
    def test_log_node_execution(self, mock_logger_class):
        """Test log_node_execution function."""
        mock_logger = Mock()
        mock_logger_class.return_value = mock_logger
        
        log_node_execution(
            workflow_id="wf-123",
            workflow_name="Test Workflow",
            node_id="node-456",
            node_type="llm-prompt",
            inputs={"key": "value"}
        )
        
        # Verify logger was created with correct context
        mock_logger_class.assert_called_once()
        call_args = mock_logger_class.call_args
        assert call_args[1]["workflow_id"] == "wf-123"
        assert call_args[1]["workflow_name"] == "Test Workflow"
        assert call_args[1]["node_id"] == "node-456"
        
        # Verify info was called
        mock_logger.info.assert_called_once()
    
    @patch('src.workflow_engine.error_handler.StructuredLogger')
    def test_log_node_completion(self, mock_logger_class):
        """Test log_node_completion function."""
        mock_logger = Mock()
        mock_logger_class.return_value = mock_logger
        
        log_node_completion(
            workflow_id="wf-123",
            workflow_name="Test Workflow",
            node_id="node-456",
            outputs={"result": "success"},
            duration_ms=123.45
        )
        
        # Verify logger was created and info was called
        mock_logger_class.assert_called_once()
        mock_logger.info.assert_called_once()
    
    @patch('src.workflow_engine.error_handler.StructuredLogger')
    def test_log_node_failure(self, mock_logger_class):
        """Test log_node_failure function."""
        mock_logger = Mock()
        mock_logger_class.return_value = mock_logger
        
        error = ValueError("Test error")
        log_node_failure(
            workflow_id="wf-123",
            workflow_name="Test Workflow",
            node_id="node-456",
            error=error,
            inputs={"key": "value"}
        )
        
        # Verify logger was created and error was called
        mock_logger_class.assert_called_once()
        mock_logger.error.assert_called_once()
    
    @patch('src.workflow_engine.error_handler.StructuredLogger')
    def test_log_workflow_completion(self, mock_logger_class):
        """Test log_workflow_completion function."""
        mock_logger = Mock()
        mock_logger_class.return_value = mock_logger
        
        log_workflow_completion(
            workflow_id="wf-123",
            workflow_name="Test Workflow",
            final_output={"result": "success"},
            duration_ms=1234.56,
            node_count=5
        )
        
        # Verify logger was created and info was called
        mock_logger_class.assert_called_once()
        mock_logger.info.assert_called_once()
    
    @patch('src.workflow_engine.error_handler.StructuredLogger')
    def test_log_callback_execution(self, mock_logger_class):
        """Test log_callback_execution function."""
        mock_logger = Mock()
        mock_logger_class.return_value = mock_logger
        
        log_callback_execution(
            callback_name="before_agent",
            workflow_id="wf-123",
            workflow_name="Test Workflow",
            context={"key": "value"}
        )
        
        # Verify logger was created and debug was called
        mock_logger_class.assert_called_once()
        mock_logger.debug.assert_called_once()
    
    @patch('src.workflow_engine.error_handler.StructuredLogger')
    def test_log_tool_execution(self, mock_logger_class):
        """Test log_tool_execution function."""
        mock_logger = Mock()
        mock_logger_class.return_value = mock_logger
        
        log_tool_execution(
            tool_name="email_poll",
            workflow_id="wf-123",
            workflow_name="Test Workflow",
            node_id="node-456",
            arguments={"arg": "value"}
        )
        
        # Verify logger was created and debug was called
        mock_logger_class.assert_called_once()
        mock_logger.debug.assert_called_once()


class TestCallbackErrorHandler:
    """Tests for CallbackErrorHandler class."""
    
    @patch('src.workflow_engine.error_handler.StructuredLogger')
    def test_handle_callback_error(self, mock_logger_class):
        """Test handling callback errors gracefully."""
        mock_logger = Mock()
        mock_logger_class.return_value = mock_logger
        
        error = ValueError("Callback failed")
        CallbackErrorHandler.handle_callback_error(
            callback_name="before_model",
            error=error,
            workflow_id="wf-123",
            workflow_name="Test Workflow",
            invocation_id="inv-789",
            context={"key": "value"}
        )
        
        # Verify logger was created with correct context
        mock_logger_class.assert_called_once()
        call_args = mock_logger_class.call_args
        assert call_args[1]["workflow_id"] == "wf-123"
        assert call_args[1]["workflow_name"] == "Test Workflow"
        assert call_args[1]["invocation_id"] == "inv-789"
        
        # Verify error was logged
        mock_logger.error.assert_called_once()
        error_call_args = mock_logger.error.call_args
        assert "before_model" in error_call_args[0][0]
        assert "inv-789" in error_call_args[0][0]
        assert error_call_args[1]["exc_info"] is error
    
    @patch('src.workflow_engine.error_handler.StructuredLogger')
    def test_handle_tool_callback_error(self, mock_logger_class):
        """Test handling tool callback errors gracefully."""
        mock_logger = Mock()
        mock_logger_class.return_value = mock_logger
        
        error = ValueError("Tool callback failed")
        CallbackErrorHandler.handle_tool_callback_error(
            callback_name="before_tool",
            tool_name="email_send",
            error=error,
            workflow_id="wf-123",
            workflow_name="Test Workflow",
            node_id="node-456",
            invocation_id="inv-789",
            arguments={"to": "test@example.com"}
        )
        
        # Verify logger was created with correct context
        mock_logger_class.assert_called_once()
        call_args = mock_logger_class.call_args
        assert call_args[1]["workflow_id"] == "wf-123"
        assert call_args[1]["workflow_name"] == "Test Workflow"
        assert call_args[1]["node_id"] == "node-456"
        assert call_args[1]["invocation_id"] == "inv-789"
        
        # Verify error was logged
        mock_logger.error.assert_called_once()
        error_call_args = mock_logger.error.call_args
        assert "before_tool" in error_call_args[0][0]
        assert "email_send" in error_call_args[0][0]
        assert "inv-789" in error_call_args[0][0]
        assert error_call_args[1]["exc_info"] is error
    
    @patch('src.workflow_engine.error_handler.StructuredLogger')
    def test_callback_error_does_not_raise(self, mock_logger_class):
        """Test that callback error handling doesn't raise exceptions."""
        mock_logger = Mock()
        mock_logger_class.return_value = mock_logger
        
        error = ValueError("Callback failed")
        
        # Should not raise any exception
        try:
            CallbackErrorHandler.handle_callback_error(
                callback_name="test_callback",
                error=error,
                workflow_id="wf-123",
                workflow_name="Test Workflow"
            )
        except Exception as e:
            pytest.fail(f"CallbackErrorHandler raised an exception: {e}")


class TestWithErrorHandling:
    """Tests for with_error_handling decorator."""
    
    @pytest.mark.asyncio
    async def test_async_function_success(self):
        """Test decorator with successful async function."""
        @with_error_handling(
            workflow_id="wf-123",
            workflow_name="Test Workflow",
            node_id="node-456"
        )
        async def test_func():
            return "success"
        
        result = await test_func()
        assert result == "success"
    
    @pytest.mark.asyncio
    async def test_async_function_raises_workflow_error(self):
        """Test decorator with async function that raises WorkflowExecutionError."""
        @with_error_handling(
            workflow_id="wf-123",
            workflow_name="Test Workflow",
            node_id="node-456"
        )
        async def test_func():
            raise WorkflowExecutionError(
                workflow_id="wf-123",
                message="Original error"
            )
        
        # Should re-raise the same error
        with pytest.raises(WorkflowExecutionError) as exc_info:
            await test_func()
        
        assert exc_info.value.message == "Original error"
    
    @pytest.mark.asyncio
    @patch('src.workflow_engine.error_handler.log_node_failure')
    async def test_async_function_wraps_exception(self, mock_log_failure):
        """Test decorator wraps other exceptions in WorkflowExecutionError."""
        @with_error_handling(
            workflow_id="wf-123",
            workflow_name="Test Workflow",
            node_id="node-456"
        )
        async def test_func():
            raise ValueError("Original error")
        
        # Should wrap in WorkflowExecutionError
        with pytest.raises(WorkflowExecutionError) as exc_info:
            await test_func()
        
        assert exc_info.value.workflow_id == "wf-123"
        assert exc_info.value.node_id == "node-456"
        assert isinstance(exc_info.value.cause, ValueError)
        
        # Verify logging was called
        mock_log_failure.assert_called_once()
    
    def test_sync_function_success(self):
        """Test decorator with successful sync function."""
        @with_error_handling(
            workflow_id="wf-123",
            workflow_name="Test Workflow"
        )
        def test_func():
            return "success"
        
        result = test_func()
        assert result == "success"
    
    @patch('src.workflow_engine.error_handler.log_node_failure')
    def test_sync_function_wraps_exception(self, mock_log_failure):
        """Test decorator wraps exceptions in sync functions."""
        @with_error_handling(
            workflow_id="wf-123",
            workflow_name="Test Workflow"
        )
        def test_func():
            raise ValueError("Original error")
        
        # Should wrap in WorkflowExecutionError
        with pytest.raises(WorkflowExecutionError) as exc_info:
            test_func()
        
        assert exc_info.value.workflow_id == "wf-123"
        assert isinstance(exc_info.value.cause, ValueError)
        
        # Verify logging was called
        mock_log_failure.assert_called_once()
