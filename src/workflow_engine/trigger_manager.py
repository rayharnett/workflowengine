"""
Trigger Manager module for managing workflow triggers.

This module implements trigger management for workflows, including:
- Email polling triggers
- Trigger registration and lifecycle management
- Polling loops with configurable intervals
- Error handling and retries

Validates: Requirements 6.1, 6.5, 10.4
"""

import asyncio
import logging
from typing import Any, Callable, Dict, List, Optional
from datetime import datetime, timezone
from dataclasses import dataclass

from .workflow_definition import WorkflowDefinition, NodeDefinition


logger = logging.getLogger(__name__)


@dataclass
class TriggerConfig:
    """Configuration for a workflow trigger."""
    
    workflow_id: str
    workflow_name: str
    trigger_type: str  # "email-poll", "scheduled", "manual"
    node_id: str
    properties: Dict[str, Any]
    polling_interval: int = 60  # seconds


class SimulationTrigger:
    """
    Simulation trigger for testing workflows.
    
    Fires immediately when registered, useful for testing and development.
    This replaces the old manual trigger functionality.
    """
    
    def __init__(
        self,
        config: TriggerConfig,
        callback: Callable[[Dict[str, Any]], Any]
    ):
        """
        Initialize the simulation trigger.
        
        Args:
            config: Trigger configuration
            callback: Async function to call when trigger fires (workflow execution)
        """
        self.config = config
        self.callback = callback
        self.logger = logging.getLogger(
            f"{__name__}.SimulationTrigger.{config.workflow_id}"
        )
        self._fired = False
    
    async def fire(self) -> None:
        """
        Fire the simulation trigger immediately.
        """
        if self._fired:
            self.logger.debug(
                f"Simulation trigger for workflow '{self.config.workflow_name}' "
                "already fired, skipping"
            )
            return
        
        self._fired = True
        
        self.logger.info(
            f"Firing simulation trigger for workflow '{self.config.workflow_name}'"
        )
        
        try:
            # Prepare trigger data for workflow execution
            trigger_data = {
                "trigger_type": "simulation",
                "workflow_id": self.config.workflow_id,
                "workflow_name": self.config.workflow_name,
                "node_id": self.config.node_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "properties": self.config.properties,
                "triggered": True
            }
            
            # Invoke the callback (workflow execution)
            await self.callback(trigger_data)
            
            self.logger.info(
                f"Simulation trigger completed for workflow '{self.config.workflow_name}'"
            )
            
        except Exception as error:
            self.logger.error(
                f"Error executing simulation trigger for workflow '{self.config.workflow_name}': {error}",
                exc_info=True
            )
            raise


class EmailPollTrigger:
    """
    Email polling trigger for workflows.
    
    Continuously polls an email inbox at configured intervals and triggers
    workflow execution when matching emails are found.
    
    Validates: Requirements 6.1, 6.5, 10.4
    """
    
    def __init__(
        self,
        config: TriggerConfig,
        callback: Callable[[Dict[str, Any]], Any]
    ):
        """
        Initialize the email poll trigger.
        
        Requirement 6.1: Start polling process for workflows with email-poll nodes
        
        Args:
            config: Trigger configuration including polling interval
            callback: Async function to call when trigger fires (workflow execution)
        """
        self.config = config
        self.callback = callback
        self.logger = logging.getLogger(
            f"{__name__}.EmailPollTrigger.{config.workflow_id}"
        )
        
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()
    
    async def start(self) -> None:
        """
        Start the polling trigger.
        
        Requirement 6.1: Start polling process for email-poll workflows
        """
        if self._running:
            self.logger.warning(
                f"Email poll trigger for workflow {self.config.workflow_name} "
                "is already running"
            )
            return
        
        self._running = True
        self._stop_event.clear()
        
        self.logger.info(
            f"Starting email poll trigger for workflow '{self.config.workflow_name}' "
            f"(interval: {self.config.polling_interval}s)"
        )
        
        # Start the polling loop in a background task
        self._task = asyncio.create_task(self._poll_loop())
    
    async def stop(self) -> None:
        """
        Stop the polling trigger.
        """
        if not self._running:
            return
        
        self.logger.info(
            f"Stopping email poll trigger for workflow '{self.config.workflow_name}'"
        )
        
        self._running = False
        self._stop_event.set()
        
        # Wait for the polling task to complete
        if self._task:
            try:
                await asyncio.wait_for(self._task, timeout=5.0)
            except asyncio.TimeoutError:
                self.logger.warning("Polling task did not stop gracefully, cancelling")
                self._task.cancel()
                try:
                    await self._task
                except asyncio.CancelledError:
                    pass
            
            self._task = None
        
        self.logger.info(
            f"Stopped email poll trigger for workflow '{self.config.workflow_name}'"
        )
    
    async def _poll_loop(self) -> None:
        """
        Main polling loop that checks for emails at configured intervals.
        
        Requirement 6.5: Repeat email check after polling interval elapses
        Requirement 10.4: Log errors and retry after next polling interval
        """
        self.logger.debug("Entering polling loop")
        
        while self._running:
            try:
                # Execute the poll
                await self._execute_poll()
                
                # Requirement 6.5: Wait for the polling interval before next check
                self.logger.debug(
                    f"Waiting {self.config.polling_interval}s until next poll"
                )
                
                # Use wait_for with stop_event to allow graceful shutdown
                try:
                    await asyncio.wait_for(
                        self._stop_event.wait(),
                        timeout=self.config.polling_interval
                    )
                    # If we get here, stop was requested
                    break
                except asyncio.TimeoutError:
                    # Timeout is expected - continue to next poll
                    pass
                
            except asyncio.CancelledError:
                # Task was cancelled - exit gracefully
                self.logger.info("Polling loop cancelled")
                break
            
            except Exception as error:
                # Requirement 10.4: Log error and retry after next polling interval
                self.logger.error(
                    f"Error in polling loop for workflow '{self.config.workflow_name}': {error}",
                    exc_info=True
                )
                
                # Continue polling after error - wait for interval before retry
                try:
                    await asyncio.wait_for(
                        self._stop_event.wait(),
                        timeout=self.config.polling_interval
                    )
                    break
                except asyncio.TimeoutError:
                    # Continue to next poll attempt
                    pass
        
        self.logger.debug("Exiting polling loop")
    
    async def _execute_poll(self) -> None:
        """
        Execute a single poll operation.
        
        Calls the workflow execution callback with trigger data.
        """
        # Skip polling if email credentials are not configured
        import os
        if not os.getenv("EMAIL_PASSWORD"):
            self.logger.debug(
                f"Skipping poll for workflow '{self.config.workflow_name}' - "
                "EMAIL_PASSWORD not configured"
            )
            return
        
        self.logger.debug(
            f"Executing poll for workflow '{self.config.workflow_name}'"
        )
        
        try:
            # Prepare trigger data for workflow execution
            trigger_data = {
                "trigger_type": "email-poll",
                "workflow_id": self.config.workflow_id,
                "workflow_name": self.config.workflow_name,
                "node_id": self.config.node_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "properties": self.config.properties
            }
            
            # Invoke the callback (workflow execution)
            result = await self.callback(trigger_data)
            
            self.logger.debug(
                f"Poll completed for workflow '{self.config.workflow_name}'"
            )
            
        except Exception as error:
            # Log but don't re-raise - let the poll loop handle retry
            self.logger.error(
                f"Error executing poll callback for workflow '{self.config.workflow_name}': {error}",
                exc_info=True
            )
            raise


class TriggerManager:
    """
    Manager for workflow triggers.
    
    Handles registration, lifecycle management, and coordination of
    various trigger types (email polling, scheduled, manual).
    
    Validates: Requirements 6.1, 6.5, 10.4
    """
    
    def __init__(self):
        """Initialize the trigger manager."""
        self.logger = logging.getLogger(f"{__name__}.TriggerManager")
        self._triggers: Dict[str, EmailPollTrigger] = {}
        self._simulation_triggers: Dict[str, SimulationTrigger] = {}
        self._running = False
    
    async def register_trigger(
        self,
        workflow: WorkflowDefinition,
        callback: Callable[[Dict[str, Any]], Any]
    ) -> None:
        """
        Register a trigger for a workflow.
        
        Requirement 6.1: Start polling process for workflows with email-poll nodes
        
        Args:
            workflow: Workflow definition to register trigger for
            callback: Async function to call when trigger fires
        """
        # Find trigger nodes in the workflow
        email_poll_nodes = [
            node for node in workflow.nodes
            if node.component_type == "integration-email-poll"
        ]
        
        simulation_trigger_nodes = [
            node for node in workflow.nodes
            if node.component_type == "trigger-simulation"
        ]
        
        if not email_poll_nodes and not simulation_trigger_nodes:
            self.logger.debug(
                f"No trigger nodes found in workflow '{workflow.name}', "
                "skipping trigger registration"
            )
            return
        
        # Handle simulation triggers - fire immediately
        for node in simulation_trigger_nodes:
            trigger_id = f"{workflow.id}:{node.id}"
            
            self.logger.info(
                f"Simulation trigger detected for workflow '{workflow.name}' (node: {node.id}), "
                "will fire immediately"
            )
            
            # Create trigger configuration
            config = TriggerConfig(
                workflow_id=workflow.id,
                workflow_name=workflow.name,
                trigger_type="simulation",
                node_id=node.id,
                properties=node.properties,
                polling_interval=0  # Not used for simulation triggers
            )
            
            # Create and store the simulation trigger
            sim_trigger = SimulationTrigger(config, callback)
            self._simulation_triggers[trigger_id] = sim_trigger
            
            # Fire the trigger immediately
            asyncio.create_task(sim_trigger.fire())
        
        # Register a trigger for each email poll node
        for node in email_poll_nodes:
            trigger_id = f"{workflow.id}:{node.id}"
            
            if trigger_id in self._triggers:
                self.logger.warning(
                    f"Trigger {trigger_id} already registered, skipping"
                )
                continue
            
            # Get polling interval from node properties (default: 60 seconds)
            polling_interval = node.properties.get("pollingInterval", 60)
            
            # Create trigger configuration
            config = TriggerConfig(
                workflow_id=workflow.id,
                workflow_name=workflow.name,
                trigger_type="email-poll",
                node_id=node.id,
                properties=node.properties,
                polling_interval=polling_interval
            )
            
            # Create the trigger
            trigger = EmailPollTrigger(config, callback)
            self._triggers[trigger_id] = trigger
            
            self.logger.info(
                f"Registered email poll trigger for workflow '{workflow.name}' "
                f"(node: {node.id}, interval: {polling_interval}s)"
            )
            
            # Start the trigger if manager is already running
            if self._running:
                await trigger.start()
    
    async def unregister_trigger(
        self,
        workflow_id: str,
        node_id: Optional[str] = None
    ) -> None:
        """
        Unregister a trigger.
        
        Args:
            workflow_id: ID of the workflow
            node_id: Optional node ID. If not provided, unregisters all triggers
                    for the workflow
        """
        if node_id:
            # Unregister specific trigger
            trigger_id = f"{workflow_id}:{node_id}"
            trigger = self._triggers.get(trigger_id)
            
            if trigger:
                await trigger.stop()
                del self._triggers[trigger_id]
                self.logger.info(f"Unregistered trigger {trigger_id}")
        else:
            # Unregister all triggers for the workflow
            trigger_ids = [
                tid for tid in self._triggers.keys()
                if tid.startswith(f"{workflow_id}:")
            ]
            
            for trigger_id in trigger_ids:
                trigger = self._triggers[trigger_id]
                await trigger.stop()
                del self._triggers[trigger_id]
                self.logger.info(f"Unregistered trigger {trigger_id}")
    
    async def start_all_triggers(self) -> None:
        """
        Start all registered triggers.
        
        Requirement 6.1: Start polling processes for all email-poll workflows
        """
        self.logger.info(f"Starting {len(self._triggers)} triggers")
        self._running = True
        
        # Start all triggers
        for trigger_id, trigger in self._triggers.items():
            try:
                await trigger.start()
            except Exception as error:
                self.logger.error(
                    f"Error starting trigger {trigger_id}: {error}",
                    exc_info=True
                )
        
        self.logger.info("All triggers started")
    
    async def stop_all_triggers(self) -> None:
        """
        Stop all registered triggers.
        """
        self.logger.info(f"Stopping {len(self._triggers)} triggers")
        self._running = False
        
        # Stop all triggers
        stop_tasks = [
            trigger.stop()
            for trigger in self._triggers.values()
        ]
        
        # Wait for all triggers to stop
        if stop_tasks:
            await asyncio.gather(*stop_tasks, return_exceptions=True)
        
        self.logger.info("All triggers stopped")
    
    def get_trigger_status(self) -> Dict[str, Dict[str, Any]]:
        """
        Get status of all registered triggers.
        
        Returns:
            Dictionary mapping trigger IDs to status information
        """
        status = {}
        
        for trigger_id, trigger in self._triggers.items():
            status[trigger_id] = {
                "workflow_id": trigger.config.workflow_id,
                "workflow_name": trigger.config.workflow_name,
                "trigger_type": trigger.config.trigger_type,
                "node_id": trigger.config.node_id,
                "polling_interval": trigger.config.polling_interval,
                "running": trigger._running
            }
        
        return status
    
    def get_trigger_count(self) -> int:
        """
        Get the number of registered triggers.
        
        Returns:
            Number of registered triggers
        """
        return len(self._triggers)


# Export public classes
__all__ = [
    "TriggerManager",
    "EmailPollTrigger",
    "SimulationTrigger",
    "TriggerConfig"
]
