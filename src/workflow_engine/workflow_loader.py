"""
MongoDB workflow loader with retry logic and environment variable substitution.
Loads workflow definitions from MongoDB and handles connection failures gracefully.
"""

import asyncio
import logging
import os
import re
from typing import Any, AsyncIterator, Dict, List, Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase, AsyncIOMotorCollection
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

from .workflow_definition import WorkflowDefinition


logger = logging.getLogger(__name__)


class WorkflowLoader:
    """
    Loads workflow definitions from MongoDB with retry logic and environment variable substitution.
    
    Handles:
    - Async MongoDB connection with exponential backoff retry
    - Querying for production workflows (status="production")
    - Environment variable substitution in workflow properties
    - Workflow change watching (optional for future)
    """
    
    def __init__(
        self,
        mongo_uri: str,
        database: str,
        collection: str,
        max_retries: int = 5,
        initial_retry_delay: float = 1.0
    ):
        """
        Initialize the WorkflowLoader.
        
        Args:
            mongo_uri: MongoDB connection string
            database: Database name
            collection: Collection name (typically "workflows")
            max_retries: Maximum number of connection retry attempts
            initial_retry_delay: Initial delay in seconds for exponential backoff
        """
        self.mongo_uri = mongo_uri
        self.database_name = database
        self.collection_name = collection
        self.max_retries = max_retries
        self.initial_retry_delay = initial_retry_delay
        
        self._client: Optional[AsyncIOMotorClient] = None
        self._database: Optional[AsyncIOMotorDatabase] = None
        self._collection: Optional[AsyncIOMotorCollection] = None
    
    async def connect(self) -> None:
        """
        Connect to MongoDB with exponential backoff retry logic.
        
        Retries up to max_retries times with exponential backoff.
        Raises ConnectionFailure if all retries are exhausted.
        """
        retry_delay = self.initial_retry_delay
        
        for attempt in range(1, self.max_retries + 1):
            try:
                logger.info(f"Attempting to connect to MongoDB (attempt {attempt}/{self.max_retries})...")
                
                # Create client with timeout
                self._client = AsyncIOMotorClient(
                    self.mongo_uri,
                    serverSelectionTimeoutMS=5000
                )
                
                # Test the connection
                await self._client.admin.command('ping')
                
                # Connection successful
                self._database = self._client[self.database_name]
                self._collection = self._database[self.collection_name]
                
                logger.info(f"Successfully connected to MongoDB: {self.database_name}.{self.collection_name}")
                return
                
            except (ConnectionFailure, ServerSelectionTimeoutError) as e:
                logger.error(f"MongoDB connection attempt {attempt} failed: {e}")
                
                if attempt == self.max_retries:
                    logger.critical(f"Failed to connect to MongoDB after {self.max_retries} attempts")
                    raise ConnectionFailure(
                        f"Failed to connect to MongoDB after {self.max_retries} attempts"
                    ) from e
                
                # Exponential backoff
                logger.info(f"Retrying in {retry_delay:.1f} seconds...")
                await asyncio.sleep(retry_delay)
                retry_delay *= 2  # Exponential backoff
            
            except Exception as e:
                logger.critical(f"Unexpected error during MongoDB connection: {e}")
                raise
    
    async def load_production_workflows(self) -> List[WorkflowDefinition]:
        """
        Load all production workflows from MongoDB.
        
        Queries for workflows where status="production" and parses them into
        WorkflowDefinition objects. Performs environment variable substitution
        on all workflow properties.
        
        Returns:
            List of WorkflowDefinition objects for production workflows
            
        Raises:
            RuntimeError: If not connected to MongoDB
        """
        if self._collection is None:
            raise RuntimeError("Not connected to MongoDB. Call connect() first.")
        
        logger.info("Loading production workflows from MongoDB...")
        
        workflows = []
        
        try:
            # Query for production workflows
            cursor = self._collection.find({"status": "production"})
            
            async for doc in cursor:
                try:
                    # Substitute environment variables in the document
                    doc = self._substitute_env_vars(doc)
                    
                    # Parse into WorkflowDefinition
                    workflow = WorkflowDefinition.from_dict(doc)
                    
                    # Validate the workflow
                    workflow.validate()
                    
                    workflows.append(workflow)
                    logger.info(f"Loaded workflow: {workflow.name} (ID: {workflow.id})")
                    
                except ValueError as e:
                    # Invalid workflow - log warning and skip
                    workflow_id = doc.get("_id", doc.get("id", "unknown"))
                    workflow_name = doc.get("name", "unknown")
                    logger.warning(
                        f"Skipping invalid workflow {workflow_name} (ID: {workflow_id}): {e}"
                    )
                    continue
                    
                except Exception as e:
                    # Unexpected error parsing workflow
                    workflow_id = doc.get("_id", doc.get("id", "unknown"))
                    workflow_name = doc.get("name", "unknown")
                    logger.warning(
                        f"Failed to parse workflow {workflow_name} (ID: {workflow_id}): {e}"
                    )
                    continue
            
            logger.info(f"Successfully loaded {len(workflows)} production workflow(s)")
            return workflows
            
        except Exception as e:
            logger.error(f"Error loading workflows from MongoDB: {e}")
            raise
    
    def _substitute_env_vars(self, value: Any) -> Any:
        """
        Recursively substitute environment variables in a value.
        
        Replaces patterns like ${VARIABLE_NAME} with the corresponding
        environment variable value. If the variable is not found, logs
        a warning and leaves the placeholder unchanged.
        
        Args:
            value: The value to process (can be dict, list, str, or other)
            
        Returns:
            The value with environment variables substituted
        """
        if isinstance(value, dict):
            # Recursively process dictionary values
            return {k: self._substitute_env_vars(v) for k, v in value.items()}
        
        elif isinstance(value, list):
            # Recursively process list items
            return [self._substitute_env_vars(item) for item in value]
        
        elif isinstance(value, str):
            # Find all ${VAR_NAME} patterns
            pattern = r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}'
            
            def replace_var(match):
                var_name = match.group(1)
                env_value = os.getenv(var_name)
                
                if env_value is None:
                    logger.warning(
                        f"Environment variable '{var_name}' not found, "
                        f"leaving placeholder unchanged"
                    )
                    return match.group(0)  # Return original placeholder
                
                return env_value
            
            return re.sub(pattern, replace_var, value)
        
        else:
            # Return other types unchanged
            return value
    
    async def watch_for_changes(self) -> AsyncIterator[WorkflowDefinition]:
        """
        Watch for changes to workflows in MongoDB (optional for future).
        
        Uses MongoDB change streams to detect when workflows are added,
        modified, or deleted. Yields WorkflowDefinition objects for changes.
        
        This is a placeholder for future implementation.
        
        Yields:
            WorkflowDefinition objects for changed workflows
            
        Raises:
            RuntimeError: If not connected to MongoDB
            NotImplementedError: This feature is not yet implemented
        """
        if self._collection is None:
            raise RuntimeError("Not connected to MongoDB. Call connect() first.")
        
        # TODO: Implement change stream watching
        # This would use MongoDB change streams to detect workflow changes
        # and yield WorkflowDefinition objects for changed workflows
        
        raise NotImplementedError("Workflow change watching is not yet implemented")
        yield  # Make this an async generator (unreachable but needed for type)
    
    async def close(self) -> None:
        """Close the MongoDB connection."""
        if self._client:
            self._client.close()
            logger.info("MongoDB connection closed")
            self._client = None
            self._database = None
            self._collection = None
    
    def __del__(self):
        """Cleanup on deletion."""
        if self._client:
            self._client.close()
