"""
Authentication Manager for ADK Workflow Engine.

This module provides authentication management functionality using ADK's
built-in authentication system. It handles credential requests, retrieval,
and caching for workflow nodes that require authentication.

Requirements:
- 9.1: Use context.request_credential() to trigger auth flows
- 9.2: Provide credential type and scope when triggering auth flows
- 9.3: Use context.get_auth_response() to retrieve credentials
- 9.4: Configure AuthConfig for defining auth requirements
- 9.5: Use ADK's credential caching mechanism
"""

import logging
from typing import Optional, Dict, Any

# Import ADK modules with error handling
try:
    from google.adk.auth import AuthConfig
    from google.adk.tools import ToolContext
    ADK_AUTH_AVAILABLE = True
except ImportError:
    # Fallback for when ADK auth is not installed
    AuthConfig = Any
    ToolContext = Any
    ADK_AUTH_AVAILABLE = False

logger = logging.getLogger(__name__)


class AuthenticationManager:
    """
    Manages authentication flows using ADK's authentication system.
    
    This class provides methods for creating auth configurations, requesting
    credentials, retrieving credentials, and caching them for reuse.
    
    Requirements:
    - 9.1, 9.2, 9.3, 9.4, 9.5: Implement ADK authentication system
    """
    
    def __init__(self):
        """
        Initialize the AuthenticationManager.
        
        Raises:
            ImportError: If ADK authentication modules are not available
        """
        if not ADK_AUTH_AVAILABLE:
            logger.warning(
                "ADK authentication modules not available. "
                "Authentication features will be limited."
            )
        
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        self.logger.info("AuthenticationManager initialized")
    
    def create_auth_config(
        self, 
        credential_type: str, 
        scope: str,
        **kwargs
    ) -> AuthConfig:
        """
        Create AuthConfig for credential requests.
        
        Requirement 9.4: Configure AuthConfig for defining auth requirements
        Requirement 9.2: Provide credential type and scope
        
        Args:
            credential_type: Type of credential needed (e.g., "api_key", "oauth", "basic_auth")
            scope: Scope or permissions required (e.g., "email.read", "calendar.write")
            **kwargs: Additional configuration parameters for AuthConfig
        
        Returns:
            AuthConfig instance configured for the specified credential type and scope
            
        Raises:
            ImportError: If ADK authentication modules are not available
            ValueError: If credential_type or scope is invalid
            
        Example:
            >>> auth_manager = AuthenticationManager()
            >>> auth_config = auth_manager.create_auth_config(
            ...     credential_type="oauth",
            ...     scope="email.read email.send"
            ... )
        """
        if not ADK_AUTH_AVAILABLE:
            raise ImportError(
                "ADK authentication modules not available. "
                "Cannot create AuthConfig."
            )
        
        if not credential_type:
            raise ValueError("credential_type cannot be empty")
        
        if not scope:
            raise ValueError("scope cannot be empty")
        
        self.logger.info(
            f"Creating AuthConfig: type={credential_type}, scope={scope}"
        )
        
        try:
            # Create AuthConfig with the specified parameters
            # The actual AuthConfig constructor may vary based on ADK version
            auth_config = AuthConfig(
                credential_type=credential_type,
                scope=scope,
                **kwargs
            )
            
            self.logger.debug(f"Created AuthConfig: {auth_config}")
            return auth_config
            
        except Exception as error:
            self.logger.error(
                f"Failed to create AuthConfig: {error}",
                exc_info=True
            )
            raise
    
    async def request_credentials(
        self, 
        tool_context: ToolContext, 
        auth_config: AuthConfig
    ) -> None:
        """
        Trigger authentication flow using ADK's credential request system.
        
        Requirement 9.1: Use context.request_credential() to trigger auth flow
        Requirement 9.2: Provide credential type and scope when triggering
        
        This method initiates an authentication flow by calling the ToolContext's
        request_credential method. The workflow execution will pause until
        credentials are provided by the user.
        
        Args:
            tool_context: ADK ToolContext for authentication operations
            auth_config: AuthConfig defining the credential requirements
            
        Raises:
            ImportError: If ADK authentication modules are not available
            AttributeError: If ToolContext doesn't support credential requests
            
        Example:
            >>> auth_config = auth_manager.create_auth_config("oauth", "email.read")
            >>> await auth_manager.request_credentials(tool_context, auth_config)
        """
        if not ADK_AUTH_AVAILABLE:
            raise ImportError(
                "ADK authentication modules not available. "
                "Cannot request credentials."
            )
        
        if not hasattr(tool_context, 'request_credential'):
            raise AttributeError(
                "ToolContext does not support credential requests. "
                "Ensure you are using a compatible ADK version."
            )
        
        invocation_id = getattr(tool_context, 'invocation_id', 'unknown')
        self.logger.info(
            f"Requesting credentials [invocation_id: {invocation_id}]: "
            f"type={auth_config.credential_type}, scope={auth_config.scope}"
        )
        
        try:
            # Requirement 9.1: Use context.request_credential()
            tool_context.request_credential(auth_config)
            
            # Store the auth config in the tool context's actions
            # This allows the ADK framework to track the pending auth request
            if hasattr(tool_context, 'actions') and hasattr(tool_context.actions, 'requested_auth_configs'):
                function_call_id = getattr(tool_context, 'function_call_id', None)
                if function_call_id:
                    tool_context.actions.requested_auth_configs[function_call_id] = auth_config
            
            self.logger.info(
                f"Credential request triggered successfully [invocation_id: {invocation_id}]"
            )
            
        except Exception as error:
            self.logger.error(
                f"Failed to request credentials [invocation_id: {invocation_id}]: {error}",
                exc_info=True
            )
            raise
    
    async def get_credentials(
        self, 
        tool_context: ToolContext, 
        auth_config: AuthConfig
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve provided credentials from ADK's authentication system.
        
        Requirement 9.3: Use context.get_auth_response() to retrieve credentials
        
        This method retrieves credentials that were provided by the user in
        response to an authentication flow. Returns None if credentials are
        not yet available.
        
        Args:
            tool_context: ADK ToolContext for authentication operations
            auth_config: AuthConfig identifying which credentials to retrieve
            
        Returns:
            Dictionary containing the credentials, or None if not available.
            The structure depends on the credential type:
            - API Key: {"api_key": "..."}
            - OAuth: {"access_token": "...", "refresh_token": "...", ...}
            - Basic Auth: {"username": "...", "password": "..."}
            
        Raises:
            ImportError: If ADK authentication modules are not available
            AttributeError: If ToolContext doesn't support auth responses
            
        Example:
            >>> credentials = await auth_manager.get_credentials(tool_context, auth_config)
            >>> if credentials:
            ...     api_key = credentials.get("api_key")
        """
        if not ADK_AUTH_AVAILABLE:
            raise ImportError(
                "ADK authentication modules not available. "
                "Cannot retrieve credentials."
            )
        
        if not hasattr(tool_context, 'get_auth_response'):
            raise AttributeError(
                "ToolContext does not support auth responses. "
                "Ensure you are using a compatible ADK version."
            )
        
        invocation_id = getattr(tool_context, 'invocation_id', 'unknown')
        self.logger.info(
            f"Retrieving credentials [invocation_id: {invocation_id}]: "
            f"type={auth_config.credential_type}"
        )
        
        try:
            # Requirement 9.3: Use context.get_auth_response()
            credentials = tool_context.get_auth_response(auth_config)
            
            if credentials:
                self.logger.info(
                    f"Credentials retrieved successfully [invocation_id: {invocation_id}]"
                )
                # Don't log the actual credentials for security
                self.logger.debug(
                    f"Credential keys: {list(credentials.keys()) if isinstance(credentials, dict) else 'non-dict'}"
                )
            else:
                self.logger.debug(
                    f"No credentials available yet [invocation_id: {invocation_id}]"
                )
            
            return credentials
            
        except Exception as error:
            self.logger.error(
                f"Failed to retrieve credentials [invocation_id: {invocation_id}]: {error}",
                exc_info=True
            )
            raise
    
    def cache_credentials(
        self, 
        tool_context: ToolContext, 
        credential_type: str, 
        credentials: Dict[str, Any]
    ) -> None:
        """
        Cache credentials in session state using ADK's caching mechanism.
        
        Requirement 9.5: Use ADK's credential caching mechanism
        Requirement 10.1: Use context.state assignment for state storage
        
        This method stores credentials in the session state so they can be
        reused across multiple node executions without re-authentication.
        
        Args:
            tool_context: ADK ToolContext for state operations
            credential_type: Type of credential being cached
            credentials: Dictionary containing the credentials to cache
            
        Raises:
            ValueError: If credentials is empty or invalid
            
        Example:
            >>> credentials = {"api_key": "sk-..."}
            >>> auth_manager.cache_credentials(
            ...     tool_context,
            ...     "api_key",
            ...     credentials
            ... )
        """
        if not credentials:
            raise ValueError("Cannot cache empty credentials")
        
        if not isinstance(credentials, dict):
            raise ValueError("Credentials must be a dictionary")
        
        invocation_id = getattr(tool_context, 'invocation_id', 'unknown')
        self.logger.info(
            f"Caching credentials [invocation_id: {invocation_id}]: "
            f"type={credential_type}"
        )
        
        try:
            # Requirement 9.5, 10.1: Use context.state for caching
            # Store credentials with a namespaced key to avoid conflicts
            cache_key = f"_auth_cache_{credential_type}"
            
            # Requirement 10.1: Use context.state assignment
            # This automatically tracks the state change in event.actions.state_delta
            tool_context.state[cache_key] = credentials
            
            self.logger.info(
                f"Credentials cached successfully [invocation_id: {invocation_id}]: "
                f"key={cache_key}"
            )
            self.logger.debug(
                f"Cached credential keys: {list(credentials.keys())}"
            )
            
        except Exception as error:
            self.logger.error(
                f"Failed to cache credentials [invocation_id: {invocation_id}]: {error}",
                exc_info=True
            )
            raise
    
    def get_cached_credentials(
        self,
        tool_context: ToolContext,
        credential_type: str
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached credentials from session state.
        
        Requirement 9.5: Use ADK's credential caching mechanism
        Requirement 10.5: Use context.state dictionary access for reading
        
        This is a helper method to check if credentials are already cached
        before triggering a new authentication flow.
        
        Args:
            tool_context: ADK ToolContext for state operations
            credential_type: Type of credential to retrieve
            
        Returns:
            Dictionary containing cached credentials, or None if not cached
            
        Example:
            >>> cached = auth_manager.get_cached_credentials(tool_context, "api_key")
            >>> if not cached:
            ...     # Need to request credentials
            ...     await auth_manager.request_credentials(tool_context, auth_config)
        """
        invocation_id = getattr(tool_context, 'invocation_id', 'unknown')
        cache_key = f"_auth_cache_{credential_type}"
        
        self.logger.debug(
            f"Checking for cached credentials [invocation_id: {invocation_id}]: "
            f"type={credential_type}, key={cache_key}"
        )
        
        try:
            # Requirement 10.5: Use context.state dictionary access
            credentials = tool_context.state.get(cache_key)
            
            if credentials:
                self.logger.info(
                    f"Found cached credentials [invocation_id: {invocation_id}]: "
                    f"type={credential_type}"
                )
            else:
                self.logger.debug(
                    f"No cached credentials found [invocation_id: {invocation_id}]: "
                    f"type={credential_type}"
                )
            
            return credentials
            
        except Exception as error:
            self.logger.error(
                f"Failed to retrieve cached credentials [invocation_id: {invocation_id}]: {error}",
                exc_info=True
            )
            # Return None on error - caller will need to request credentials
            return None
    
    def clear_cached_credentials(
        self,
        tool_context: ToolContext,
        credential_type: Optional[str] = None
    ) -> None:
        """
        Clear cached credentials from session state.
        
        This is useful when credentials expire or need to be refreshed.
        
        Args:
            tool_context: ADK ToolContext for state operations
            credential_type: Type of credential to clear, or None to clear all
            
        Example:
            >>> # Clear specific credential type
            >>> auth_manager.clear_cached_credentials(tool_context, "api_key")
            >>> 
            >>> # Clear all cached credentials
            >>> auth_manager.clear_cached_credentials(tool_context)
        """
        invocation_id = getattr(tool_context, 'invocation_id', 'unknown')
        
        try:
            if credential_type:
                # Clear specific credential type
                cache_key = f"_auth_cache_{credential_type}"
                if cache_key in tool_context.state:
                    del tool_context.state[cache_key]
                    self.logger.info(
                        f"Cleared cached credentials [invocation_id: {invocation_id}]: "
                        f"type={credential_type}"
                    )
            else:
                # Clear all cached credentials
                keys_to_delete = [
                    key for key in tool_context.state.keys()
                    if key.startswith("_auth_cache_")
                ]
                
                for key in keys_to_delete:
                    del tool_context.state[key]
                
                self.logger.info(
                    f"Cleared all cached credentials [invocation_id: {invocation_id}]: "
                    f"count={len(keys_to_delete)}"
                )
                
        except Exception as error:
            self.logger.error(
                f"Failed to clear cached credentials [invocation_id: {invocation_id}]: {error}",
                exc_info=True
            )
            raise


# Export public API
__all__ = [
    "AuthenticationManager",
    "ADK_AUTH_AVAILABLE",
]
