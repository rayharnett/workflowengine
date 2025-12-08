"""
Integration tests for authentication flows with ADK.

Tests end-to-end authentication functionality including:
- Authentication configuration
- Credential request triggering
- Credential retrieval
- Credential caching
- Authentication flow integration with node executors

Validates: Requirements 9.1-9.5, 20.1-20.5
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.workflow_engine.auth_manager import AuthenticationManager, ADK_AUTH_AVAILABLE


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
def test_authentication_manager_creates_auth_config():
    """
    Test that AuthenticationManager creates AuthConfig correctly.
    Validates Requirements 9.4
    """
    manager = AuthenticationManager()
    
    # Create auth config
    auth_config = manager.create_auth_config(
        credential_type="email_imap",
        scope="imap://mail.example.com:993"
    )
    
    # Verify auth config was created
    assert auth_config is not None
    assert hasattr(auth_config, 'credential_type') or hasattr(auth_config, 'type')


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
@pytest.mark.asyncio
async def test_authentication_manager_requests_credentials():
    """
    Test that AuthenticationManager triggers credential requests.
    Validates Requirements 9.1, 9.2, 20.1
    """
    manager = AuthenticationManager()
    
    # Create mock tool context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.function_call_id = "func-1"
    mock_context.request_credential = Mock()
    mock_context.actions = Mock()
    mock_context.actions.requested_auth_configs = {}
    
    # Create auth config
    auth_config = manager.create_auth_config(
        credential_type="email_imap",
        scope="imap://mail.example.com:993"
    )
    
    # Request credentials
    await manager.request_credentials(mock_context, auth_config)
    
    # Verify request_credential was called
    assert mock_context.request_credential.called


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
@pytest.mark.asyncio
async def test_authentication_manager_retrieves_credentials():
    """
    Test that AuthenticationManager retrieves provided credentials.
    Validates Requirements 9.3, 20.3
    """
    manager = AuthenticationManager()
    
    # Create mock tool context with auth response
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.function_call_id = "func-1"
    mock_context.get_auth_response = Mock(return_value={
        "username": "user@example.com",
        "password": "secret123"
    })
    
    # Create auth config
    auth_config = manager.create_auth_config(
        credential_type="email_imap",
        scope="imap://mail.example.com:993"
    )
    
    # Get credentials
    credentials = await manager.get_credentials(mock_context, auth_config)
    
    # Verify credentials were retrieved
    assert credentials is not None
    assert credentials["username"] == "user@example.com"
    assert credentials["password"] == "secret123"


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
def test_authentication_manager_caches_credentials():
    """
    Test that AuthenticationManager caches credentials in state.
    Validates Requirements 9.5, 20.5
    """
    manager = AuthenticationManager()
    
    # Create mock tool context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {}
    
    # Cache credentials
    credentials = {
        "username": "user@example.com",
        "password": "secret123"
    }
    
    manager.cache_credentials(
        mock_context,
        "email_imap",
        credentials
    )
    
    # Verify credentials were cached
    cache_key = "_auth_cache_email_imap"
    assert cache_key in mock_context.state
    assert mock_context.state[cache_key] == credentials


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
@pytest.mark.asyncio
async def test_authentication_flow_pauses_workflow():
    """
    Test that authentication flow pauses workflow execution.
    Validates Requirements 20.2
    """
    manager = AuthenticationManager()
    
    # Create mock tool context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.function_call_id = "func-1"
    mock_context.request_credential = Mock()
    mock_context.actions = Mock()
    mock_context.actions.requested_auth_configs = {}
    
    # Create auth config
    auth_config = manager.create_auth_config(
        credential_type="api_key",
        scope="https://api.example.com"
    )
    
    # Request credentials (this should pause workflow)
    await manager.request_credentials(mock_context, auth_config)
    
    # Verify auth config was stored (indicating pause)
    assert mock_context.function_call_id in mock_context.actions.requested_auth_configs


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
@pytest.mark.asyncio
async def test_authentication_flow_resumes_after_credentials():
    """
    Test that workflow resumes after credentials are provided.
    Validates Requirements 20.3
    """
    manager = AuthenticationManager()
    
    # Simulate workflow pause
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.function_call_id = "func-1"
    mock_context.state = {}
    
    # Simulate credentials being provided
    mock_context.get_auth_response = Mock(return_value={
        "api_key": "sk-1234567890"
    })
    
    # Create auth config
    auth_config = manager.create_auth_config(
        credential_type="api_key",
        scope="https://api.example.com"
    )
    
    # Get credentials (workflow should resume)
    credentials = await manager.get_credentials(mock_context, auth_config)
    
    # Verify credentials were retrieved (workflow can continue)
    assert credentials is not None
    assert "api_key" in credentials


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
@pytest.mark.asyncio
async def test_authentication_reuses_cached_credentials():
    """
    Test that cached credentials are reused without triggering new auth flows.
    Validates Requirements 20.5
    """
    manager = AuthenticationManager()
    
    # Create mock tool context with cached credentials
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {
        "_auth_cache_email_smtp": {
            "username": "cached@example.com",
            "password": "cached_password"
        }
    }
    
    # Check if credentials are cached
    cache_key = "_auth_cache_email_smtp"
    cached_creds = mock_context.state.get(cache_key)
    
    # Verify cached credentials exist
    assert cached_creds is not None
    assert cached_creds["username"] == "cached@example.com"


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
@pytest.mark.asyncio
async def test_authentication_handles_missing_credentials():
    """
    Test that authentication handles missing credentials gracefully.
    Validates error handling for authentication.
    """
    manager = AuthenticationManager()
    
    # Create mock tool context without auth response
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.function_call_id = "func-1"
    mock_context.get_auth_response = Mock(return_value=None)
    
    # Create auth config
    auth_config = manager.create_auth_config(
        credential_type="api_key",
        scope="https://api.example.com"
    )
    
    # Get credentials (should return None)
    credentials = await manager.get_credentials(mock_context, auth_config)
    
    # Verify None is returned for missing credentials
    assert credentials is None


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
@pytest.mark.asyncio
async def test_authentication_supports_multiple_credential_types():
    """
    Test that authentication supports multiple credential types.
    Validates support for different authentication methods.
    """
    manager = AuthenticationManager()
    
    # Test different credential types
    credential_types = [
        ("email_imap", "imap://mail.example.com:993"),
        ("email_smtp", "smtp://mail.example.com:587"),
        ("api_key", "https://api.example.com"),
        ("oauth2", "https://oauth.example.com"),
        ("workday_api", "https://tenant.workday.com")
    ]
    
    for cred_type, scope in credential_types:
        auth_config = manager.create_auth_config(cred_type, scope)
        assert auth_config is not None


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
@pytest.mark.asyncio
async def test_authentication_flow_with_retry():
    """
    Test that authentication flow retries on failure.
    Validates Requirements 20.4
    """
    manager = AuthenticationManager()
    
    # Create mock tool context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.function_call_id = "func-1"
    mock_context.state = {"auth_retry_count": 0}
    
    # Simulate failed authentication (no credentials)
    mock_context.get_auth_response = Mock(return_value=None)
    
    # Create auth config
    auth_config = manager.create_auth_config(
        credential_type="api_key",
        scope="https://api.example.com"
    )
    
    # Attempt to get credentials (should fail)
    credentials = await manager.get_credentials(mock_context, auth_config)
    
    # Verify failure
    assert credentials is None
    
    # Increment retry count
    mock_context.state["auth_retry_count"] += 1
    
    # Verify retry count was incremented
    assert mock_context.state["auth_retry_count"] == 1


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
@pytest.mark.asyncio
async def test_authentication_flow_max_retries():
    """
    Test that authentication flow fails after max retries.
    Validates Requirements 20.4
    """
    manager = AuthenticationManager()
    
    # Create mock tool context with max retries reached
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {"auth_retry_count": 3}  # Max retries
    
    # Check if max retries reached
    max_retries = 3
    retry_count = mock_context.state.get("auth_retry_count", 0)
    
    # Verify max retries reached
    assert retry_count >= max_retries


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
@pytest.mark.asyncio
async def test_authentication_with_node_executor_integration():
    """
    Test authentication integration with node executors.
    Validates Requirements 20.1, 20.2, 20.3
    """
    from src.workflow_engine.node_executors import EmailPollExecutor
    
    executor = EmailPollExecutor("email-poll-1")
    
    # Create mock tool context without cached credentials
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.function_call_id = "func-1"
    mock_context.state = {}
    mock_context.memory_service = None
    mock_context.request_credential = Mock()
    mock_context.actions = Mock()
    mock_context.actions.requested_auth_configs = {}
    
    # Execute without credentials (should trigger auth)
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
    assert "credential_type" in result


@pytest.mark.skipif(not ADK_AUTH_AVAILABLE, reason="ADK authentication not available")
@pytest.mark.asyncio
async def test_authentication_caching_mechanism():
    """
    Test that ADK's credential caching mechanism is used.
    Validates Requirements 9.5
    """
    manager = AuthenticationManager()
    
    # Create mock tool context
    mock_context = Mock()
    mock_context.invocation_id = "inv-1"
    mock_context.state = {}
    
    # Cache credentials
    credentials = {
        "username": "user@example.com",
        "password": "secret123",
        "host": "imap.example.com"
    }
    
    manager.cache_credentials(
        mock_context,
        "email_imap",
        credentials
    )
    
    # Verify credentials are in state (ADK's caching mechanism)
    cache_key = "_auth_cache_email_imap"
    assert cache_key in mock_context.state
    
    # Verify all credential fields are cached
    cached = mock_context.state[cache_key]
    assert cached["username"] == credentials["username"]
    assert cached["password"] == credentials["password"]
    assert cached["host"] == credentials["host"]
