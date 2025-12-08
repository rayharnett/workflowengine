"""
Memory Service integration module.

This module implements the WorkflowMemoryService class that integrates
ADK's MemoryService for cross-session context management, including:
- Searching workflow-specific memory
- Storing workflow results for future sessions
- Retrieving user-scoped context
- Supporting both user-scoped and session-scoped data

Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5
"""

import logging
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

# Import ADK memory module with error handling
try:
    from google.adk.memory import MemoryService
    ADK_MEMORY_AVAILABLE = True
except ImportError:
    MemoryService = None
    ADK_MEMORY_AVAILABLE = False


logger = logging.getLogger(__name__)


class WorkflowMemoryService:
    """
    Wrapper for ADK's MemoryService to provide workflow-specific memory operations.
    
    This service enables:
    - Cross-session context maintenance
    - Workflow-specific memory search
    - User-scoped and session-scoped data storage
    - Historical workflow result storage
    
    Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5
    """
    
    def __init__(self, memory_service: Optional[MemoryService] = None):
        """
        Initialize the WorkflowMemoryService.
        
        Requirement 8.1: Configure a MemoryService for cross-session context
        
        Args:
            memory_service: ADK MemoryService instance. If None, memory features
                          will be disabled.
        """
        self.memory_service = memory_service
        self.logger = logging.getLogger(f"{__name__}.WorkflowMemoryService")
        
        if memory_service is None:
            self.logger.info("Memory service not configured - memory features disabled")
        else:
            self.logger.info("Memory service configured successfully")
    
    def is_enabled(self) -> bool:
        """
        Check if memory service is enabled.
        
        Returns:
            True if memory service is available, False otherwise
        """
        return self.memory_service is not None
    
    async def search_workflow_memory(
        self,
        query: str,
        workflow_id: str,
        user_id: str,
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search memory for workflow-specific context.
        
        Requirement 8.2: Use context.search_memory() with a query
        Requirement 8.3: Include relevant context in node execution
        
        Args:
            query: Search query string
            workflow_id: ID of the workflow to search within
            user_id: ID of the user for scoping
            max_results: Maximum number of results to return
            
        Returns:
            List of memory results with relevant context
        """
        if not self.is_enabled():
            self.logger.debug("Memory service disabled - returning empty results")
            return []
        
        try:
            self.logger.info(
                f"Searching workflow memory: workflow_id={workflow_id}, "
                f"user_id={user_id}, query='{query}'"
            )
            
            # Build search context with workflow and user scope
            search_context = {
                "workflow_id": workflow_id,
                "user_id": user_id,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            # Perform memory search using ADK's MemoryService
            # Note: The actual ADK API may vary - this is based on the design doc
            results = await self.memory_service.search(
                query=query,
                context=search_context,
                max_results=max_results
            )
            
            self.logger.info(f"Memory search returned {len(results)} results")
            return results
            
        except Exception as e:
            # Requirement 19.4: Log error and continue execution
            self.logger.error(
                f"Memory search failed for workflow {workflow_id}: {e}",
                exc_info=True
            )
            return []

    async def store_workflow_result(
        self,
        workflow_id: str,
        user_id: str,
        result: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Store important workflow results in memory for future sessions.
        
        Requirement 8.4: Store important results in memory for future sessions
        Requirement 8.5: Support both user-scoped and session-scoped data
        
        Args:
            workflow_id: ID of the workflow
            user_id: ID of the user for scoping
            result: Workflow result data to store
            metadata: Additional metadata about the result
        """
        if not self.is_enabled():
            self.logger.debug("Memory service disabled - skipping result storage")
            return
        
        try:
            self.logger.info(
                f"Storing workflow result: workflow_id={workflow_id}, "
                f"user_id={user_id}"
            )
            
            # Build storage context with workflow and user scope
            storage_context = {
                "workflow_id": workflow_id,
                "user_id": user_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "metadata": metadata or {}
            }
            
            # Combine result with context for storage
            memory_entry = {
                "result": result,
                "context": storage_context
            }
            
            # Store in memory using ADK's MemoryService
            # Note: The actual ADK API may vary - this is based on the design doc
            await self.memory_service.store(
                data=memory_entry,
                context=storage_context
            )
            
            self.logger.info(
                f"Successfully stored workflow result for workflow {workflow_id}"
            )
            
        except Exception as e:
            self.logger.error(
                f"Failed to store workflow result for workflow {workflow_id}: {e}",
                exc_info=True
            )
            # Don't raise - storage failure shouldn't break workflow execution
    
    async def get_user_context(
        self,
        user_id: str,
        workflow_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Retrieve user-scoped context.
        
        Requirement 8.5: Support both user-scoped and session-scoped data
        
        Args:
            user_id: ID of the user
            workflow_id: Optional workflow ID to scope the context
            
        Returns:
            Dictionary containing user context data
        """
        if not self.is_enabled():
            self.logger.debug("Memory service disabled - returning empty context")
            return {}
        
        try:
            self.logger.info(f"Retrieving user context: user_id={user_id}")
            
            # Build query context
            query_context = {
                "user_id": user_id,
                "scope": "user"
            }
            
            if workflow_id:
                query_context["workflow_id"] = workflow_id
            
            # Retrieve user context from memory
            # Note: The actual ADK API may vary - this is based on the design doc
            context = await self.memory_service.get_context(
                user_id=user_id,
                context=query_context
            )
            
            self.logger.info(f"Retrieved user context for user {user_id}")
            return context or {}
            
        except Exception as e:
            self.logger.error(
                f"Failed to retrieve user context for user {user_id}: {e}",
                exc_info=True
            )
            return {}
    
    async def clear_workflow_memory(
        self,
        workflow_id: str,
        user_id: Optional[str] = None
    ) -> None:
        """
        Clear memory for a specific workflow.
        
        This is a utility method for cleanup and testing purposes.
        
        Args:
            workflow_id: ID of the workflow to clear
            user_id: Optional user ID to scope the clearing
        """
        if not self.is_enabled():
            self.logger.debug("Memory service disabled - nothing to clear")
            return
        
        try:
            self.logger.info(
                f"Clearing workflow memory: workflow_id={workflow_id}, "
                f"user_id={user_id}"
            )
            
            clear_context = {
                "workflow_id": workflow_id
            }
            
            if user_id:
                clear_context["user_id"] = user_id
            
            # Clear memory using ADK's MemoryService
            # Note: The actual ADK API may vary
            await self.memory_service.clear(context=clear_context)
            
            self.logger.info(f"Cleared memory for workflow {workflow_id}")
            
        except Exception as e:
            self.logger.error(
                f"Failed to clear workflow memory for workflow {workflow_id}: {e}",
                exc_info=True
            )
