"""
Integration tests for authentication flows in node executors.

Tests that node executors properly use AuthenticationManager to:
- Check for cached credentials
- Request credentials when missing
- Cache credentials after successful authentication
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.workflow_engine.node_executors import EmailPollExecutor, EmailSendExecutor, WorkdayFetchExecutor
from src.workflow_engine.auth_manager import AuthenticationManager, ADK_AUTH_AVAILABLE


@pytest.mark.asyncio
async def test_email_poll_with_cached_credentials():
    """Test EmailPollExecutor uses cached credentials when available."""
    executor = EmailPollExecutor("email-poll-1")
    
    # Create mock tool context with cached credentials
    mock_context = Mock()
    mock_context.invocation_id = "inv-123"
    mock_context.state = {
        "_auth_cache_email_imap": {
            "username": "cached@example.com",
            "password": "cached_password"
        }
    }
    mock_context.memory_service = None
    
    # Mock IMAP client
    with patch('src.workflow_engine.node_executors.email_poll_executor.aioimaplib') as mock_aioimaplib:
        mock_imap = AsyncMock()
        mock_imap.wait_hello_from_server = AsyncMock()
        mock_imap.login = AsyncMock(return_value=Mock(result='OK'))
        mock_imap.select = AsyncMock(return_value=Mock(result='OK'))
        mock_imap.search = AsyncMock(return_value=Mock(result='OK', lines=[b'']))
        mock_imap.logout = AsyncMock()
        
        mock_aioimaplib.IMAP4_SSL = Mock(return_value=mock_imap)
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "folder": "INBOX"
        }
        
        result = await executor.execute(mock_context, inputs, properties)
        
        # Verify cached credentials were used
        assert result is not None
        assert "emails" in result
        
        # Verify login was called with cached credentials
        mock_imap.login.assert_called_once_with("cached@example.com", "cached_password")


@pytest.mark.asyncio
@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication modules not available")
async def test_email_poll_requests_auth_when_no_credentials():
    """Test EmailPollExecutor requests authentication when credentials are missing."""
    executor = EmailPollExecutor("email-poll-1")
    
    # Create mock tool context without cached credentials
    mock_context = Mock()
    mock_context.invocation_id = "inv-123"
    mock_context.state = {}
    mock_context.memory_service = None
    mock_context.request_credential = Mock()
    mock_context.actions = Mock()
    mock_context.actions.requested_auth_configs = {}
    mock_context.function_call_id = "func-123"
    
    inputs = {}
    properties = {
        "host": "imap.example.com",
        "port": 993,
        "folder": "INBOX"
        # No username or password
    }
    
    result = await executor.execute(mock_context, inputs, properties)
    
    # Verify auth was requested
    assert result["status"] == "auth_required"
    assert result["credential_type"] == "email_imap"
    assert "imap://imap.example.com:993" in result["scope"]
    
    # Verify request_credential was called
    mock_context.request_credential.assert_called_once()


@pytest.mark.asyncio
async def test_email_poll_caches_credentials_from_properties():
    """Test EmailPollExecutor caches credentials when provided in properties."""
    executor = EmailPollExecutor("email-poll-1")
    
    # Create mock tool context without cached credentials
    mock_context = Mock()
    mock_context.invocation_id = "inv-123"
    mock_context.state = {}
    mock_context.memory_service = None
    
    # Mock IMAP client
    with patch('src.workflow_engine.node_executors.email_poll_executor.aioimaplib') as mock_aioimaplib:
        mock_imap = AsyncMock()
        mock_imap.wait_hello_from_server = AsyncMock()
        mock_imap.login = AsyncMock(return_value=Mock(result='OK'))
        mock_imap.select = AsyncMock(return_value=Mock(result='OK'))
        mock_imap.search = AsyncMock(return_value=Mock(result='OK', lines=[b'']))
        mock_imap.logout = AsyncMock()
        
        mock_aioimaplib.IMAP4_SSL = Mock(return_value=mock_imap)
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "password123",
            "folder": "INBOX"
        }
        
        result = await executor.execute(mock_context, inputs, properties)
        
        # Verify credentials were cached
        assert "_auth_cache_email_imap" in mock_context.state
        cached = mock_context.state["_auth_cache_email_imap"]
        assert cached["username"] == "user@example.com"
        assert cached["password"] == "password123"


@pytest.mark.asyncio
async def test_email_send_with_cached_credentials():
    """Test EmailSendExecutor uses cached credentials when available."""
    executor = EmailSendExecutor("email-send-1")
    
    # Create mock tool context with cached credentials
    mock_context = Mock()
    mock_context.invocation_id = "inv-123"
    mock_context.state = {
        "_auth_cache_email_smtp": {
            "username": "cached@example.com",
            "password": "cached_password"
        }
    }
    mock_context.memory_service = None
    
    # Mock SMTP client
    with patch('src.workflow_engine.node_executors.email_send_executor.aiosmtplib') as mock_aiosmtplib:
        mock_smtp = AsyncMock()
        mock_smtp.connect = AsyncMock()
        mock_smtp.starttls = AsyncMock()
        mock_smtp.login = AsyncMock()
        mock_smtp.send_message = AsyncMock(return_value={})
        mock_smtp.quit = AsyncMock()
        
        mock_aiosmtplib.SMTP = Mock(return_value=mock_smtp)
        
        inputs = {}
        properties = {
            "host": "smtp.example.com",
            "port": 587,
            "from": "sender@example.com",
            "to": "recipient@example.com",
            "subject": "Test",
            "body": "Test message"
        }
        
        result = await executor.execute(mock_context, inputs, properties)
        
        # Verify cached credentials were used
        assert result["success"] is True
        
        # Verify login was called with cached credentials
        mock_smtp.login.assert_called_once_with("cached@example.com", "cached_password")


@pytest.mark.asyncio
@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication modules not available")
async def test_workday_fetch_requests_auth_when_no_credentials():
    """Test WorkdayFetchExecutor requests authentication when credentials are missing."""
    executor = WorkdayFetchExecutor("workday-1")
    
    # Create mock tool context without cached credentials
    mock_context = Mock()
    mock_context.invocation_id = "inv-123"
    mock_context.state = {}
    mock_context.memory_service = None
    mock_context.request_credential = Mock()
    mock_context.actions = Mock()
    mock_context.actions.requested_auth_configs = {}
    mock_context.function_call_id = "func-123"
    
    inputs = {}
    properties = {
        "tenantUrl": "https://tenant.workday.com",
        "service": "Human_Resources",
        "operation": "Get_Workers"
        # No username or password
    }
    
    result = await executor.execute(mock_context, inputs, properties)
    
    # Verify auth was requested
    assert result["status"] == "auth_required"
    assert result["credential_type"] == "workday_api"
    assert "tenant.workday.com" in result["scope"]
    
    # Verify request_credential was called
    mock_context.request_credential.assert_called_once()


@pytest.mark.asyncio
async def test_backward_compatibility_with_none_context():
    """Test that executors still work with None context (backward compatibility)."""
    executor = EmailPollExecutor("email-poll-1")
    
    # Mock IMAP client
    with patch('src.workflow_engine.node_executors.email_poll_executor.aioimaplib') as mock_aioimaplib:
        mock_imap = AsyncMock()
        mock_imap.wait_hello_from_server = AsyncMock()
        mock_imap.login = AsyncMock(return_value=Mock(result='OK'))
        mock_imap.select = AsyncMock(return_value=Mock(result='OK'))
        mock_imap.search = AsyncMock(return_value=Mock(result='OK', lines=[b'']))
        mock_imap.logout = AsyncMock()
        
        mock_aioimaplib.IMAP4_SSL = Mock(return_value=mock_imap)
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "password123",
            "folder": "INBOX"
        }
        
        # Should work with None context when credentials are in properties
        result = await executor.execute(None, inputs, properties)
        
        assert result is not None
        assert "emails" in result
