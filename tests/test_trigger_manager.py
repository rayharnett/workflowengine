"""
Tests for the TriggerManager and EmailPollTrigger classes.
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from src.workflow_engine.trigger_manager import (
    TriggerManager,
    EmailPollTrigger,
    TriggerConfig
)
from src.workflow_engine.workflow_definition import (
    WorkflowDefinition,
    NodeDefinition,
    EdgeDefinition
)


@pytest.fixture
def sample_workflow():
    """Create a sample workflow with an email poll node."""
    return WorkflowDefinition(
        id="workflow-123",
        name="Test Email Workflow",
        description="A workflow with email polling",
        status="active",
        team_id="team-456",
        version=1,
        nodes=[
            NodeDefinition(
                id="email-node-1",
                type="default",
                component_type="integration-email-poll",
                properties={
                    "host": "imap.gmail.com",
                    "port": 993,
                    "username": "test@example.com",
                    "password": "secret",
                    "pollingInterval": 30
                },
                position={"x": 100, "y": 100}
            ),
            NodeDefinition(
                id="transform-node-1",
                type="default",
                component_type="data-transform",
                properties={"expression": "data.toUpperCase()"},
                position={"x": 200, "y": 100}
            )
        ],
        edges=[]
    )


@pytest.fixture
def trigger_config():
    """Create a sample trigger configuration."""
    return TriggerConfig(
        workflow_id="workflow-123",
        workflow_name="Test Workflow",
        trigger_type="email-poll",
        node_id="email-node-1",
        properties={
            "host": "imap.gmail.com",
            "port": 993,
            "pollingInterval": 30
        },
        polling_interval=30
    )


class TestEmailPollTrigger:
    """Test suite for EmailPollTrigger."""
    
    @pytest.mark.asyncio
    async def test_trigger_initialization(self, trigger_config):
        """Test EmailPollTrigger initialization."""
        callback = AsyncMock()
        trigger = EmailPollTrigger(trigger_config, callback)
        
        assert trigger.config == trigger_config
        assert trigger.callback == callback
        assert trigger._running is False
        assert trigger._task is None
    
    @pytest.mark.asyncio
    async def test_trigger_start(self, trigger_config):
        """Test starting the email poll trigger."""
        callback = AsyncMock()
        trigger = EmailPollTrigger(trigger_config, callback)
        
        # Start the trigger
        await trigger.start()
        
        assert trigger._running is True
        assert trigger._task is not None
        
        # Clean up
        await trigger.stop()
    
    @pytest.mark.asyncio
    async def test_trigger_start_already_running(self, trigger_config):
        """Test starting a trigger that is already running."""
        callback = AsyncMock()
        trigger = EmailPollTrigger(trigger_config, callback)
        
        await trigger.start()
        
        # Try to start again
        await trigger.start()
        
        # Should still be running with same task
        assert trigger._running is True
        
        # Clean up
        await trigger.stop()
    
    @pytest.mark.asyncio
    async def test_trigger_stop(self, trigger_config):
        """Test stopping the email poll trigger."""
        callback = AsyncMock()
        trigger = EmailPollTrigger(trigger_config, callback)
        
        await trigger.start()
        assert trigger._running is True
        
        await trigger.stop()
        
        assert trigger._running is False
        assert trigger._task is None
    
    @pytest.mark.asyncio
    async def test_trigger_stop_not_running(self, trigger_config):
        """Test stopping a trigger that is not running."""
        callback = AsyncMock()
        trigger = EmailPollTrigger(trigger_config, callback)
        
        # Should not raise an error
        await trigger.stop()
        
        assert trigger._running is False
    
    @pytest.mark.asyncio
    async def test_poll_loop_executes_callback(self, trigger_config):
        """Test that the poll loop executes the callback."""
        callback = AsyncMock()
        
        # Use a very short polling interval for testing
        trigger_config.polling_interval = 0.1
        trigger = EmailPollTrigger(trigger_config, callback)
        
        await trigger.start()
        
        # Wait for at least one poll to execute
        await asyncio.sleep(0.2)
        
        await trigger.stop()
        
        # Callback should have been called at least once
        assert callback.call_count >= 1
        
        # Check the trigger data passed to callback
        call_args = callback.call_args[0][0]
        assert call_args["trigger_type"] == "email-poll"
        assert call_args["workflow_id"] == trigger_config.workflow_id
        assert call_args["workflow_name"] == trigger_config.workflow_name
        assert call_args["node_id"] == trigger_config.node_id
        assert "timestamp" in call_args
    
    @pytest.mark.asyncio
    async def test_poll_loop_continues_after_error(self, trigger_config):
        """Test that the poll loop continues after callback error."""
        # Create a callback that fails first time, then succeeds
        callback = AsyncMock(
            side_effect=[
                Exception("First poll failed"),
                None,  # Second poll succeeds
                None   # Third poll succeeds
            ]
        )
        
        # Use a very short polling interval for testing
        trigger_config.polling_interval = 0.1
        trigger = EmailPollTrigger(trigger_config, callback)
        
        await trigger.start()
        
        # Wait for multiple polls
        await asyncio.sleep(0.35)
        
        await trigger.stop()
        
        # Callback should have been called multiple times despite first error
        assert callback.call_count >= 2
    
    @pytest.mark.asyncio
    async def test_poll_loop_respects_polling_interval(self, trigger_config):
        """Test that the poll loop respects the configured polling interval."""
        callback = AsyncMock()
        
        # Set a specific polling interval
        trigger_config.polling_interval = 0.2
        trigger = EmailPollTrigger(trigger_config, callback)
        
        await trigger.start()
        
        # Wait for less than one interval
        await asyncio.sleep(0.1)
        
        # Should not have polled yet (or only once at start)
        initial_count = callback.call_count
        assert initial_count <= 1
        
        # Wait for one full interval
        await asyncio.sleep(0.15)
        
        # Should have polled at least once more
        assert callback.call_count > initial_count
        
        await trigger.stop()


class TestTriggerManager:
    """Test suite for TriggerManager."""
    
    @pytest.mark.asyncio
    async def test_manager_initialization(self):
        """Test TriggerManager initialization."""
        manager = TriggerManager()
        
        assert manager._triggers == {}
        assert manager._running is False
    
    @pytest.mark.asyncio
    async def test_register_trigger_with_email_poll_node(self, sample_workflow):
        """Test registering a trigger for a workflow with email poll node."""
        manager = TriggerManager()
        callback = AsyncMock()
        
        await manager.register_trigger(sample_workflow, callback)
        
        # Should have registered one trigger
        assert manager.get_trigger_count() == 1
        
        # Check trigger ID format
        trigger_id = f"{sample_workflow.id}:email-node-1"
        assert trigger_id in manager._triggers
        
        # Check trigger configuration
        trigger = manager._triggers[trigger_id]
        assert trigger.config.workflow_id == sample_workflow.id
        assert trigger.config.workflow_name == sample_workflow.name
        assert trigger.config.node_id == "email-node-1"
        assert trigger.config.polling_interval == 30
    
    @pytest.mark.asyncio
    async def test_register_trigger_without_email_poll_node(self):
        """Test registering a trigger for a workflow without email poll nodes."""
        workflow = WorkflowDefinition(
            id="workflow-456",
            name="No Email Workflow",
            description="A workflow without email polling",
            status="active",
            team_id="team-456",
            version=1,
            nodes=[
                NodeDefinition(
                    id="transform-node-1",
                    type="default",
                    component_type="data-transform",
                    properties={"expression": "data"},
                    position={"x": 100, "y": 100}
                )
            ],
            edges=[]
        )
        
        manager = TriggerManager()
        callback = AsyncMock()
        
        await manager.register_trigger(workflow, callback)
        
        # Should not have registered any triggers
        assert manager.get_trigger_count() == 0
    
    @pytest.mark.asyncio
    async def test_register_trigger_already_registered(self, sample_workflow):
        """Test registering a trigger that is already registered."""
        manager = TriggerManager()
        callback = AsyncMock()
        
        # Register once
        await manager.register_trigger(sample_workflow, callback)
        
        # Try to register again
        await manager.register_trigger(sample_workflow, callback)
        
        # Should still have only one trigger
        assert manager.get_trigger_count() == 1
    
    @pytest.mark.asyncio
    async def test_register_trigger_starts_if_manager_running(self, sample_workflow):
        """Test that registering a trigger starts it if manager is running."""
        manager = TriggerManager()
        callback = AsyncMock()
        
        # Start the manager first
        manager._running = True
        
        # Register trigger
        await manager.register_trigger(sample_workflow, callback)
        
        # Trigger should be started
        trigger_id = f"{sample_workflow.id}:email-node-1"
        trigger = manager._triggers[trigger_id]
        assert trigger._running is True
        
        # Clean up
        await manager.stop_all_triggers()
    
    @pytest.mark.asyncio
    async def test_unregister_trigger_specific_node(self, sample_workflow):
        """Test unregistering a specific trigger."""
        manager = TriggerManager()
        callback = AsyncMock()
        
        await manager.register_trigger(sample_workflow, callback)
        assert manager.get_trigger_count() == 1
        
        # Unregister the specific trigger
        await manager.unregister_trigger(sample_workflow.id, "email-node-1")
        
        assert manager.get_trigger_count() == 0
    
    @pytest.mark.asyncio
    async def test_unregister_trigger_all_for_workflow(self, sample_workflow):
        """Test unregistering all triggers for a workflow."""
        # Add another email poll node
        sample_workflow.nodes.append(
            NodeDefinition(
                id="email-node-2",
                type="default",
                component_type="integration-email-poll",
                properties={
                    "host": "imap.example.com",
                    "port": 993,
                    "pollingInterval": 60
                },
                position={"x": 300, "y": 100}
            )
        )
        
        manager = TriggerManager()
        callback = AsyncMock()
        
        await manager.register_trigger(sample_workflow, callback)
        assert manager.get_trigger_count() == 2
        
        # Unregister all triggers for the workflow
        await manager.unregister_trigger(sample_workflow.id)
        
        assert manager.get_trigger_count() == 0
    
    @pytest.mark.asyncio
    async def test_start_all_triggers(self, sample_workflow):
        """Test starting all registered triggers."""
        manager = TriggerManager()
        callback = AsyncMock()
        
        await manager.register_trigger(sample_workflow, callback)
        
        # Start all triggers
        await manager.start_all_triggers()
        
        assert manager._running is True
        
        # Check that trigger is running
        trigger_id = f"{sample_workflow.id}:email-node-1"
        trigger = manager._triggers[trigger_id]
        assert trigger._running is True
        
        # Clean up
        await manager.stop_all_triggers()
    
    @pytest.mark.asyncio
    async def test_stop_all_triggers(self, sample_workflow):
        """Test stopping all registered triggers."""
        manager = TriggerManager()
        callback = AsyncMock()
        
        await manager.register_trigger(sample_workflow, callback)
        await manager.start_all_triggers()
        
        # Stop all triggers
        await manager.stop_all_triggers()
        
        assert manager._running is False
        
        # Check that trigger is stopped
        trigger_id = f"{sample_workflow.id}:email-node-1"
        trigger = manager._triggers[trigger_id]
        assert trigger._running is False
    
    @pytest.mark.asyncio
    async def test_get_trigger_status(self, sample_workflow):
        """Test getting status of all triggers."""
        manager = TriggerManager()
        callback = AsyncMock()
        
        await manager.register_trigger(sample_workflow, callback)
        await manager.start_all_triggers()
        
        status = manager.get_trigger_status()
        
        assert len(status) == 1
        
        trigger_id = f"{sample_workflow.id}:email-node-1"
        assert trigger_id in status
        
        trigger_status = status[trigger_id]
        assert trigger_status["workflow_id"] == sample_workflow.id
        assert trigger_status["workflow_name"] == sample_workflow.name
        assert trigger_status["trigger_type"] == "email-poll"
        assert trigger_status["node_id"] == "email-node-1"
        assert trigger_status["polling_interval"] == 30
        assert trigger_status["running"] is True
        
        # Clean up
        await manager.stop_all_triggers()
    
    @pytest.mark.asyncio
    async def test_get_trigger_count(self, sample_workflow):
        """Test getting the count of registered triggers."""
        manager = TriggerManager()
        callback = AsyncMock()
        
        assert manager.get_trigger_count() == 0
        
        await manager.register_trigger(sample_workflow, callback)
        
        assert manager.get_trigger_count() == 1
    
    @pytest.mark.asyncio
    async def test_multiple_workflows_with_triggers(self):
        """Test managing triggers for multiple workflows."""
        workflow1 = WorkflowDefinition(
            id="workflow-1",
            name="Workflow 1",
            description="First workflow",
            status="active",
            team_id="team-1",
            version=1,
            nodes=[
                NodeDefinition(
                    id="email-1",
                    type="default",
                    component_type="integration-email-poll",
                    properties={"pollingInterval": 30},
                    position={"x": 100, "y": 100}
                )
            ],
            edges=[]
        )
        
        workflow2 = WorkflowDefinition(
            id="workflow-2",
            name="Workflow 2",
            description="Second workflow",
            status="active",
            team_id="team-1",
            version=1,
            nodes=[
                NodeDefinition(
                    id="email-2",
                    type="default",
                    component_type="integration-email-poll",
                    properties={"pollingInterval": 60},
                    position={"x": 100, "y": 100}
                )
            ],
            edges=[]
        )
        
        manager = TriggerManager()
        callback = AsyncMock()
        
        await manager.register_trigger(workflow1, callback)
        await manager.register_trigger(workflow2, callback)
        
        assert manager.get_trigger_count() == 2
        
        await manager.start_all_triggers()
        
        status = manager.get_trigger_status()
        assert len(status) == 2
        assert all(s["running"] for s in status.values())
        
        # Clean up
        await manager.stop_all_triggers()
