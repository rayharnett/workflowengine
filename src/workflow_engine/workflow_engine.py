"""
Main workflow engine module.

This module implements the WorkflowEngine class that orchestrates the entire
workflow execution system, including:
- MongoDB connection and workflow loading
- Agent creation and management
- Trigger management
- Workflow execution coordination
- Graceful shutdown handling
- ADK session and artifact service setup

Validates: Requirements 2.1, 2.2, 3.1, 11.3, 11.4, 13.1
"""

import asyncio
import logging
import signal
from typing import Any, Callable, Dict, List, Optional
from datetime import datetime, timezone

# Import ADK modules with error handling
try:
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.adk.artifacts import InMemoryArtifactService
    ADK_AVAILABLE = True
except ImportError:
    Runner = None
    InMemorySessionService = None
    InMemoryArtifactService = None
    ADK_AVAILABLE = False

from .config import EngineConfig
from .workflow_loader import WorkflowLoader
from .workflow_definition import WorkflowDefinition
from .agent_factory import AgentFactory
from .workflow_agent_factory import WorkflowAgentFactory
from .trigger_manager import TriggerManager
from .memory_service import WorkflowMemoryService
from .event_processor import EventProcessor
from .streaming_manager import StreamingManager
from .error_handler import (
    WorkflowExecutionError,
    setup_logging,
    log_workflow_completion,
)
from .data_integrity import DataIntegrityChecker
# Lazy import to avoid circular dependencies - imported in methods where needed


logger = logging.getLogger(__name__)


class WorkflowEngine:
    """
    Main workflow engine that orchestrates the entire system.
    
    The engine:
    1. Connects to MongoDB and loads production workflows
    2. Creates ADK agents for each workflow
    3. Sets up session and artifact services
    4. Manages triggers (email polling, etc.)
    5. Coordinates workflow execution
    6. Handles graceful shutdown
    
    Validates: Requirements 2.1, 2.2, 3.1, 11.3, 11.4, 13.1
    """
    
    def __init__(self, config: EngineConfig):
        """
        Initialize the workflow engine.
        
        Requirement 13.1: Read LLM configuration from environment/config
        
        Args:
            config: Engine configuration including MongoDB and LLM settings
        """
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.WorkflowEngine")
        
        # Validate configuration
        self.config.validate()
        
        # Setup logging
        setup_logging(config.log_level)
        
        # Initialize components
        self.workflow_loader: Optional[WorkflowLoader] = None
        self.agent_factory: Optional[AgentFactory] = None
        self.workflow_agent_factory: Optional[WorkflowAgentFactory] = None
        self.trigger_manager: Optional[TriggerManager] = None
        
        # Storage for loaded workflows and their agents
        self.workflows: Dict[str, WorkflowDefinition] = {}
        self.agents: Dict[str, Any] = {}  # workflow_id -> LlmAgent
        self.runners: Dict[str, Any] = {}  # workflow_id -> Runner
        self.state_managers: Dict[str, Any] = {}  # workflow_id -> WorkflowStateManager
        
        # ADK services
        self.session_service: Optional[Any] = None
        self.artifact_service: Optional[Any] = None
        self.memory_service: Optional[WorkflowMemoryService] = None
        self.streaming_manager: Optional[StreamingManager] = None
        
        # Shutdown flag
        self._shutdown_requested = False
        self._shutdown_event = asyncio.Event()
        
        self.logger.info("Workflow engine initialized")
    
    async def start(self) -> None:
        """
        Start the workflow engine.
        
        This method:
        1. Connects to MongoDB (Requirement 2.1)
        2. Loads production workflows (Requirement 2.2)
        3. Creates agents for each workflow (Requirement 3.1)
        4. Sets up ADK session and artifact services (Requirements 11.3, 11.4)
        5. Starts triggers
        
        Raises:
            ImportError: If google-adk is not installed
            ConnectionFailure: If MongoDB connection fails after retries
            ValueError: If configuration is invalid
        """
        if not ADK_AVAILABLE:
            raise ImportError(
                "google-adk package is required for workflow engine. "
                "Install it with: pip install google-adk"
            )
        
        self.logger.info("Starting workflow engine...")
        
        try:
            # Setup ADK services
            await self._setup_adk_services()
            
            # Connect to MongoDB and load workflows
            await self._connect_and_load_workflows()
            
            # Create agents for all workflows
            await self._create_agents()
            
            # Start triggers
            await self._start_triggers()
            
            self.logger.info(
                f"Workflow engine started successfully with "
                f"{len(self.workflows)} production workflow(s)"
            )
            
        except Exception as e:
            self.logger.critical(f"Failed to start workflow engine: {e}", exc_info=True)
            # Cleanup on failure
            await self.stop()
            raise
    
    async def _setup_adk_services(self) -> None:
        """
        Set up ADK session, artifact, and memory services.
        
        Requirement 8.1: Configure a MemoryService for cross-session context
        Requirement 11.3: Persist state using ADK session management
        Requirement 11.4: Maintain event history for sessions
        """
        self.logger.info("Setting up ADK services...")
        
        # Create session service for state persistence
        self.session_service = InMemorySessionService()
        self.logger.info("Initialized InMemorySessionService for state persistence")
        
        # Create artifact service for binary data management
        self.artifact_service = InMemoryArtifactService()
        self.logger.info("Initialized InMemoryArtifactService for artifact management")
        
        # Create memory service if enabled
        if self.config.memory_enabled:
            self.logger.info(
                f"Initializing memory service (type: {self.config.memory_service_type})"
            )
            adk_memory_service = await self._create_adk_memory_service()
            self.memory_service = WorkflowMemoryService(adk_memory_service)
            self.logger.info("Memory service initialized successfully")
        else:
            self.memory_service = WorkflowMemoryService(None)
            self.logger.info("Memory service disabled by configuration")
        
        # Create streaming manager
        # Requirement 16.1: Create StreamingManager instance
        self.streaming_manager = StreamingManager()
        self.logger.info("StreamingManager initialized")
        
        self.logger.info("ADK services setup complete")
    
    async def _create_adk_memory_service(self) -> Optional[Any]:
        """
        Create ADK MemoryService based on configuration.
        
        Requirement 8.1: Configure a MemoryService for cross-session context
        
        Returns:
            ADK MemoryService instance or None if creation fails
        """
        try:
            if self.config.memory_service_type == "in_memory":
                # Import InMemoryMemoryService from ADK
                try:
                    from google.adk.memory import InMemoryMemoryService
                    memory_service = InMemoryMemoryService()
                    self.logger.info("Created InMemoryMemoryService")
                    return memory_service
                except ImportError:
                    self.logger.warning(
                        "InMemoryMemoryService not available in google-adk. "
                        "Memory features will be disabled."
                    )
                    return None
            
            elif self.config.memory_service_type == "vertex_ai":
                # Import Vertex AI MemoryService from ADK
                try:
                    from google.adk.memory import VertexAIMemoryService
                    # Note: Vertex AI memory service may require additional configuration
                    memory_service = VertexAIMemoryService()
                    self.logger.info("Created VertexAIMemoryService")
                    return memory_service
                except ImportError:
                    self.logger.warning(
                        "VertexAIMemoryService not available in google-adk. "
                        "Memory features will be disabled."
                    )
                    return None
            
            else:
                self.logger.error(
                    f"Unknown memory service type: {self.config.memory_service_type}"
                )
                return None
                
        except Exception as e:
            self.logger.error(
                f"Failed to create memory service: {e}",
                exc_info=True
            )
            return None
    
    async def _connect_and_load_workflows(self) -> None:
        """
        Connect to MongoDB and load production workflows.
        
        Requirement 2.1: Connect to MongoDB at configured connection string
        Requirement 2.2: Query for workflows where status="active"
        """
        self.logger.info("Connecting to MongoDB and loading workflows...")
        
        # Create workflow loader
        self.workflow_loader = WorkflowLoader(
            mongo_uri=self.config.mongo_uri,
            database=self.config.mongo_database,
            collection=self.config.mongo_collection
        )
        
        # Connect to MongoDB (with retry logic)
        await self.workflow_loader.connect()
        
        # Load production workflows
        workflows = await self.workflow_loader.load_production_workflows()
        
        # Store workflows by ID
        for workflow in workflows:
            self.workflows[workflow.id] = workflow
        
        self.logger.info(f"Loaded {len(workflows)} production workflow(s)")
    
    async def _create_agents(self) -> None:
        """
        Create ADK agents for all loaded workflows.
        
        Uses WorkflowAgentFactory to create appropriate workflow agents
        (SequentialAgent, ParallelAgent, LoopAgent) based on workflow structure.
        
        This replaces the previous approach of using AgentFactory.create_agent()
        with custom FlowController logic. The WorkflowAgentFactory automatically
        analyzes workflow structure and creates the appropriate ADK workflow agent:
        - SequentialAgent for linear workflows
        - ParallelAgent for concurrent workflows  
        - LoopAgent for iterative workflows
        - LlmAgent for simple single-node workflows
        
        The FlowController is now deprecated in favor of ADK's built-in workflow
        orchestration capabilities.
        
        Requirement 3.1: Create ADK agent instance for each workflow
        Requirement 3.2: Use ParallelAgent for concurrent execution
        Requirement 3.3: Use LoopAgent for iterative workflows
        Requirement 15.1: Replace FlowController with SequentialAgent
        Requirement 15.2: Replace FlowController with ParallelAgent
        Requirement 15.3: Replace FlowController with LoopAgent
        Requirement 15.4: Eliminate custom graph traversal code
        Requirement 15.5: Maintain backward compatibility with existing workflow definitions
        """
        self.logger.info("Creating agents for workflows using WorkflowAgentFactory...")
        
        # Create data integrity checker for each workflow
        data_integrity_checkers = {}
        for workflow_id, workflow in self.workflows.items():
            data_integrity_checker = DataIntegrityChecker(workflow_id, workflow.name)
            data_integrity_checkers[workflow_id] = data_integrity_checker
        
        # Create state manager for each workflow
        # Requirement 1.2, 1.3, 1.4: Enhanced workflow state management
        from .workflow_state_manager import WorkflowStateManager
        for workflow_id, workflow in self.workflows.items():
            state_manager = WorkflowStateManager(workflow_id, workflow.name)
            
            # Initialize nodes in the state manager with their dependencies
            node_dependencies = self._analyze_workflow_dependencies(workflow)
            for node_id, dependencies in node_dependencies.items():
                state_manager.initialize_node(node_id, dependencies)
            
            self.state_managers[workflow_id] = state_manager
            self.logger.info(
                f"Created state manager for workflow '{workflow.name}' "
                f"with {len(node_dependencies)} nodes"
            )
        
        # Create agent factory (for creating child agents)
        # Note: We'll set the specific checker for each workflow during agent creation
        self.agent_factory = AgentFactory(self.config.llm_config)
        
        # Create workflow agent factory
        self.workflow_agent_factory = WorkflowAgentFactory(
            llm_config=self.config.llm_config,
            agent_factory=self.agent_factory
        )
        
        # Store data integrity checkers for later use
        self.data_integrity_checkers = data_integrity_checkers
        
        # Create agent for each workflow
        for workflow_id, workflow in self.workflows.items():
            try:
                # Set the data integrity checker for this specific workflow
                if workflow_id in data_integrity_checkers:
                    self.agent_factory.data_integrity_checker = data_integrity_checkers[workflow_id]
                
                # Use WorkflowAgentFactory to create appropriate workflow agent
                # This replaces the old AgentFactory.create_agent() approach
                # and automatically selects SequentialAgent, ParallelAgent, or LoopAgent
                # based on workflow structure
                agent = await self.workflow_agent_factory.create_workflow_agent(workflow)
                self.agents[workflow_id] = agent
                
                # Create a runner for this agent with session and artifact services
                # Use "agents" as app_name to match where the agent is loaded from
                # This prevents the "App name mismatch" error
                runner = Runner(
                    agent=agent,
                    app_name="agents",
                    session_service=self.session_service,
                    artifact_service=self.artifact_service
                )
                self.runners[workflow_id] = runner
                
                # Log the agent type for debugging
                agent_type = type(agent).__name__
                self.logger.info(
                    f"Created {agent_type} and runner for workflow '{workflow.name}' "
                    f"(ID: {workflow_id})"
                )
                
            except Exception as e:
                self.logger.error(
                    f"Failed to create agent for workflow '{workflow.name}' "
                    f"(ID: {workflow_id}): {e}",
                    exc_info=True
                )
                # Continue with other workflows
                continue
        
        self.logger.info(f"Created {len(self.agents)} agent(s) using WorkflowAgentFactory")
    
    def _analyze_workflow_dependencies(self, workflow: WorkflowDefinition) -> Dict[str, set]:
        """
        Analyze workflow definition to determine node dependencies.
        
        Args:
            workflow: Workflow definition to analyze
            
        Returns:
            Dictionary mapping node_id to set of dependency node_ids
        """
        dependencies = {}
        
        # Initialize all nodes with empty dependencies
        for node in workflow.nodes:
            dependencies[node.id] = set()
        
        # Analyze edges to determine dependencies
        for edge in workflow.edges:
            source_id = edge.source
            target_id = edge.target
            
            # Target node depends on source node
            if target_id in dependencies:
                dependencies[target_id].add(source_id)
        
        return dependencies
    
    async def _start_triggers(self) -> None:
        """
        Start triggers for all workflows.
        
        Registers and starts triggers (email polling, etc.) for workflows
        that have trigger nodes.
        """
        self.logger.info("Starting triggers...")
        
        # Create trigger manager
        self.trigger_manager = TriggerManager()
        
        # Register triggers for each workflow
        for workflow_id, workflow in self.workflows.items():
            try:
                # Create callback for workflow execution
                async def workflow_callback(trigger_data: Dict[str, Any]) -> Any:
                    return await self._execute_workflow(
                        workflow_id=trigger_data["workflow_id"],
                        initial_data=trigger_data
                    )
                
                # Register trigger
                await self.trigger_manager.register_trigger(workflow, workflow_callback)
                
            except Exception as e:
                self.logger.error(
                    f"Failed to register trigger for workflow '{workflow.name}' "
                    f"(ID: {workflow_id}): {e}",
                    exc_info=True
                )
                # Continue with other workflows
                continue
        
        # Start all triggers
        await self.trigger_manager.start_all_triggers()
        
        trigger_count = self.trigger_manager.get_trigger_count()
        self.logger.info(f"Started {trigger_count} trigger(s)")
    
    async def _execute_workflow(
        self,
        workflow_id: str,
        initial_data: Dict[str, Any],
        user_id: str = "default_user",
        session_id: Optional[str] = None,
        on_chunk: Optional[Callable[[str], None]] = None
    ) -> Dict[str, Any]:
        """
        Execute a workflow.
        
        This method coordinates the execution of a workflow by:
        1. Getting the agent and runner for the workflow
        2. Creating or using an existing session
        3. Running the agent with initial data using EventProcessor
        4. Handling agent transfer and escalate signals
        5. Supporting streaming when enabled in workflow configuration
        6. Logging completion
        
        Requirement 2.1: Process all events returned by the runner
        Requirement 2.4: Handle agent transfer signals from EventProcessor
        Requirement 2.5: Handle escalate signals from EventProcessor
        Requirement 5.1: Use runner.run_async() to get async generator of events
        Requirement 16.1: Check workflow configuration for streaming_enabled
        Requirement 16.2: Emit partial results as they arrive when streaming enabled
        Requirement 16.3: Buffer all results before returning when streaming disabled
        
        Args:
            workflow_id: ID of the workflow to execute
            initial_data: Initial data to pass to the workflow
            user_id: User ID for session management
            session_id: Optional session ID (creates new if not provided)
            on_chunk: Optional callback for streaming chunks
            
        Returns:
            Dictionary containing workflow execution results
            
        Raises:
            WorkflowExecutionError: If workflow execution fails
        """
        workflow = self.workflows.get(workflow_id)
        if not workflow:
            raise WorkflowExecutionError(
                workflow_id=workflow_id,
                node_id="",
                message=f"Workflow {workflow_id} not found"
            )
        
        runner = self.runners.get(workflow_id)
        if not runner:
            raise WorkflowExecutionError(
                workflow_id=workflow_id,
                node_id="",
                message=f"Runner for workflow {workflow_id} not found"
            )
        
        # Generate session ID if not provided
        if not session_id:
            session_id = f"{workflow_id}_{datetime.now(timezone.utc).timestamp()}"
        
        self.logger.info(
            f"Executing workflow '{workflow.name}' "
            f"(ID: {workflow_id}, session: {session_id})"
        )
        
        execution_start = datetime.now(timezone.utc)
        
        # Import enhanced error handling components
        from .error_handler import WorkflowErrorAggregator, WorkflowExecutionReporter, ErrorRecoveryStrategy
        
        # Create error aggregator and execution reporter for comprehensive tracking
        error_aggregator = WorkflowErrorAggregator(
            workflow_id=workflow_id,
            workflow_name=workflow.name,
            recovery_strategy=ErrorRecoveryStrategy()
        )
        
        execution_reporter = WorkflowExecutionReporter(
            workflow_id=workflow_id,
            workflow_name=workflow.name
        )
        
        # Get state manager for this workflow
        # Requirement 1.2, 1.3, 1.4: Enhanced workflow state management
        state_manager = self.state_managers.get(workflow_id)
        if state_manager:
            # Transition workflow to running state
            from .workflow_state_manager import WorkflowExecutionState
            state_manager._set_workflow_state(WorkflowExecutionState.RUNNING)
            state_manager.add_execution_metadata("session_id", session_id)
            state_manager.add_execution_metadata("user_id", user_id)
            state_manager.add_execution_metadata("execution_start", execution_start.isoformat())
            
            self.logger.info(f"State manager tracking workflow execution for '{workflow.name}'")
        
        try:
            # Create session in session service before execution
            # This ensures the session exists when the runner tries to use it
            await self.session_service.create_session(
                user_id=user_id,
                session_id=session_id,
                app_name="agents"  # Must match the app_name used in Runner
            )
            self.logger.debug(f"Created session {session_id} for user {user_id}")
            
            # Create EventProcessor for this workflow execution
            event_processor = EventProcessor(
                workflow_id=workflow_id,
                workflow_name=workflow.name
            )
            
            # Record workflow execution start
            execution_reporter.add_completed_step(
                step_id="workflow_start",
                step_type="workflow_initialization",
                outputs={"session_id": session_id, "user_id": user_id}
            )
            
            # Execute the workflow using runner.run_async() to get event stream
            # Requirement 2.1: Process all events returned by the runner
            # Requirement 5.1: Use runner.run_async() to get async generator of events
            # Create a Content object for the message
            from google.genai.types import Content, Part
            message_content = Content(
                role="user",
                parts=[Part(text=str(initial_data))]
            )
            
            event_stream = runner.run_async(
                user_id=user_id,
                session_id=session_id,
                new_message=message_content
            )
            
            # Check if streaming is enabled in workflow configuration
            # Requirement 16.1: Check workflow configuration for streaming_enabled
            streaming_enabled = workflow.configuration.streaming_enabled
            
            self.logger.info(
                f"Executing workflow with streaming "
                f"{'enabled' if streaming_enabled else 'disabled'}"
            )
            
            # Process events through EventProcessor
            # This handles state_delta, artifact_delta, agent transfer, and escalate signals
            final_event = None
            agent_transfer_target = None
            should_escalate = False
            
            try:
                if streaming_enabled and self.streaming_manager:
                    # Requirement 16.2: Use StreamingManager.stream_events() when streaming is enabled
                    # Requirement 5.3: Emit partial content to output stream
                    self.logger.info("Using StreamingManager for event processing")
                    
                    execution_reporter.add_completed_step(
                        step_id="streaming_setup",
                        step_type="streaming_initialization"
                    )
                    
                    # Process events with streaming support
                    processed_stream = event_processor.process_event_stream(event_stream, error_aggregator)
                    
                    # Use StreamingManager to handle streaming chunks
                    final_event = await self.streaming_manager.stream_events(
                        processed_stream,
                        on_chunk=on_chunk
                    )
                    
                    execution_reporter.add_completed_step(
                        step_id="streaming_processing",
                        step_type="event_stream_processing",
                        outputs={"streaming_enabled": True}
                    )
                    
                    # Check final event for agent transfer and escalate signals
                    if final_event.actions:
                        if final_event.actions.transfer_to_agent:
                            agent_transfer_target = final_event.actions.transfer_to_agent
                            self.logger.info(
                                f"Agent transfer requested to: {agent_transfer_target}"
                            )
                            execution_reporter.add_completed_step(
                                step_id="agent_transfer_detected",
                                step_type="agent_transfer",
                                outputs={"target_agent": agent_transfer_target}
                            )
                        
                        if final_event.actions.escalate:
                            should_escalate = True
                            self.logger.info(
                                "Escalate signal received - terminating loop"
                            )
                            execution_reporter.add_completed_step(
                                step_id="escalate_signal_detected",
                                step_type="escalate_signal"
                            )
                
                else:
                    # Requirement 16.3: Buffer complete responses when streaming is disabled
                    self.logger.info("Buffering complete response (streaming disabled)")
                    
                    execution_reporter.add_completed_step(
                        step_id="buffered_processing_setup",
                        step_type="buffered_initialization"
                    )
                    
                    async for event in event_processor.process_event_stream(event_stream, error_aggregator):
                        # Check for agent transfer signal
                        # Requirement 2.4: Handle agent transfer signals from EventProcessor
                        if event.actions and event.actions.transfer_to_agent:
                            agent_transfer_target = event.actions.transfer_to_agent
                            self.logger.info(
                                f"Agent transfer requested to: {agent_transfer_target}"
                            )
                            execution_reporter.add_completed_step(
                                step_id="agent_transfer_detected",
                                step_type="agent_transfer",
                                outputs={"target_agent": agent_transfer_target}
                            )
                        
                        # Check for escalate signal
                        # Requirement 2.5: Handle escalate signals from EventProcessor
                        if event.actions and event.actions.escalate:
                            should_escalate = True
                            self.logger.info(
                                "Escalate signal received - terminating loop"
                            )
                            execution_reporter.add_completed_step(
                                step_id="escalate_signal_detected",
                                step_type="escalate_signal"
                            )
                            # Break out of event processing loop
                            break
                        
                        # Keep track of the final event
                        if event.is_final_response():
                            final_event = event
                    
                    execution_reporter.add_completed_step(
                        step_id="buffered_processing",
                        step_type="event_stream_processing",
                        outputs={"streaming_enabled": False}
                    )
            
            except Exception as event_processing_error:
                execution_reporter.add_failed_step(
                    step_id="event_processing",
                    step_type="event_stream_processing",
                    error=event_processing_error
                )
                raise
            
            # Handle agent transfer if requested
            if agent_transfer_target:
                self.logger.warning(
                    f"Agent transfer to '{agent_transfer_target}' detected but not yet implemented. "
                    f"Multi-agent workflows will be supported in a future update."
                )
                # TODO: Implement agent transfer in future task
                # This would involve:
                # 1. Looking up the target agent
                # 2. Passing current session state to target agent
                # 3. Continuing execution with target agent
            
            # Handle escalate signal
            if should_escalate:
                self.logger.info(
                    "Workflow execution terminated due to escalate signal"
                )
            
            # Extract result from final event
            result = None
            if final_event:
                # Extract the content from the final event
                if hasattr(final_event, 'content') and final_event.content:
                    result = final_event.content
                elif hasattr(final_event, 'text') and final_event.text:
                    result = final_event.text
                else:
                    result = str(final_event)
            
            execution_duration = (datetime.now(timezone.utc) - execution_start).total_seconds()
            
            # Record successful completion
            execution_reporter.add_completed_step(
                step_id="workflow_completion",
                step_type="workflow_finalization",
                outputs={
                    "result": result,
                    "agent_transfer": agent_transfer_target,
                    "escalated": should_escalate
                },
                duration_ms=execution_duration * 1000
            )
            
            # Set final status and generate comprehensive report
            execution_reporter.set_final_status("success", final_output=result)
            success_report = execution_reporter.generate_success_report()
            
            # Update state manager for successful completion
            # Requirement 1.2, 1.3, 1.4: Enhanced workflow state management
            if state_manager:
                from .workflow_state_manager import WorkflowExecutionState
                state_manager._set_workflow_state(WorkflowExecutionState.COMPLETED)
                state_manager.add_execution_metadata("execution_end", datetime.now(timezone.utc).isoformat())
                state_manager.add_execution_metadata("final_result", str(result))
                
                # Validate execution order and state consistency
                order_valid, order_violations = state_manager.validate_execution_order()
                state_consistent, consistency_issues = state_manager.check_state_consistency()
                
                if not order_valid:
                    self.logger.warning(
                        f"Execution order violations detected for workflow '{workflow.name}': "
                        f"{order_violations}"
                    )
                
                if not state_consistent:
                    self.logger.warning(
                        f"State consistency issues detected for workflow '{workflow.name}': "
                        f"{consistency_issues}"
                    )
                
                # Log execution summary
                execution_summary = state_manager.get_execution_summary()
                self.logger.info(
                    f"Workflow state summary for '{workflow.name}': "
                    f"Duration: {execution_summary.get('total_duration_seconds', 'N/A')}s, "
                    f"Nodes: {execution_summary['node_count']}, "
                    f"Transitions: {execution_summary['transition_count']}"
                )
            
            # Log completion with enhanced reporting
            log_workflow_completion(
                workflow_id=workflow_id,
                workflow_name=workflow.name,
                final_output=result,
                duration_ms=execution_duration * 1000,  # Convert to milliseconds
                node_count=len(workflow.nodes)
            )
            
            # Log comprehensive success report
            execution_reporter.log_final_report()
            
            return {
                "workflow_id": workflow_id,
                "workflow_name": workflow.name,
                "session_id": session_id,
                "status": "completed",
                "duration": execution_duration,
                "result": result,
                "agent_transfer": agent_transfer_target,
                "escalated": should_escalate,
                "execution_report": success_report,
                "error_summary": error_aggregator.get_summary()
            }
            
        except Exception as e:
            execution_duration = (datetime.now(timezone.utc) - execution_start).total_seconds()
            
            # Record the failure in the execution reporter
            execution_reporter.add_failed_step(
                step_id="workflow_execution",
                step_type="workflow_execution",
                error=e,
                inputs={"initial_data": initial_data}
            )
            
            # Set final status and generate failure report
            execution_reporter.set_final_status("failed", error=e)
            failure_report = execution_reporter.generate_failure_report()
            
            # Update state manager for failed execution
            # Requirement 1.2, 1.3, 1.4: Enhanced workflow state management
            if state_manager:
                from .workflow_state_manager import WorkflowExecutionState
                state_manager._set_workflow_state(WorkflowExecutionState.FAILED)
                state_manager.add_execution_metadata("execution_end", datetime.now(timezone.utc).isoformat())
                state_manager.add_execution_metadata("failure_reason", str(e))
                
                # Log execution summary even for failures
                execution_summary = state_manager.get_execution_summary()
                self.logger.error(
                    f"Failed workflow state summary for '{workflow.name}': "
                    f"Duration: {execution_summary.get('total_duration_seconds', 'N/A')}s, "
                    f"Nodes: {execution_summary['node_count']}, "
                    f"Transitions: {execution_summary['transition_count']}"
                )
            
            # Add error to aggregator
            recovery_action = error_aggregator.add_error(
                error=e,
                context={"workflow_name": workflow.name, "session_id": session_id}
            )
            
            # Log comprehensive failure report
            execution_reporter.log_final_report()
            
            self.logger.error(
                f"Workflow execution failed for '{workflow.name}' "
                f"(ID: {workflow_id}): {e}",
                extra={
                    "execution_report": failure_report,
                    "error_summary": error_aggregator.get_summary(),
                    "recovery_action": recovery_action
                },
                exc_info=True
            )
            
            raise WorkflowExecutionError(
                workflow_id=workflow_id,
                node_id="",
                message=f"Workflow execution failed: {e}",
                cause=e,
                context={"workflow_name": workflow.name},
                execution_context={
                    "session_id": session_id,
                    "initial_data": initial_data,
                    "execution_duration": execution_duration
                },
                error_chain=error_aggregator.errors
            )
    
    async def reload_workflows(self) -> None:
        """
        Reload workflows from MongoDB.
        
        This method:
        1. Stops all triggers
        2. Reloads workflows from MongoDB
        3. Recreates agents
        4. Restarts triggers
        
        Useful for picking up changes to workflow definitions without
        restarting the entire engine.
        """
        self.logger.info("Reloading workflows...")
        
        try:
            # Stop all triggers
            if self.trigger_manager:
                await self.trigger_manager.stop_all_triggers()
            
            # Clear existing workflows and agents
            self.workflows.clear()
            self.agents.clear()
            self.runners.clear()
            self.state_managers.clear()  # Clear state managers
            
            # Reload workflows
            await self._connect_and_load_workflows()
            
            # Recreate agents
            await self._create_agents()
            
            # Restart triggers
            await self._start_triggers()
            
            self.logger.info(
                f"Workflows reloaded successfully. "
                f"Now managing {len(self.workflows)} workflow(s)"
            )
            
        except Exception as e:
            self.logger.error(f"Failed to reload workflows: {e}", exc_info=True)
            raise
    
    async def stop(self) -> None:
        """
        Stop the workflow engine gracefully.
        
        This method:
        1. Stops all triggers
        2. Closes MongoDB connection
        3. Cleans up resources
        """
        if self._shutdown_requested:
            self.logger.warning("Shutdown already in progress")
            return
        
        self._shutdown_requested = True
        self.logger.info("Stopping workflow engine...")
        
        try:
            # Stop all triggers
            if self.trigger_manager:
                self.logger.info("Stopping triggers...")
                await self.trigger_manager.stop_all_triggers()
                self.logger.info("Triggers stopped")
            
            # Close MongoDB connection
            if self.workflow_loader:
                self.logger.info("Closing MongoDB connection...")
                await self.workflow_loader.close()
                self.logger.info("MongoDB connection closed")
            
            # Clear data structures
            self.workflows.clear()
            self.agents.clear()
            self.runners.clear()
            self.state_managers.clear()  # Clear state managers
            
            self.logger.info("Workflow engine stopped successfully")
            
        except Exception as e:
            self.logger.error(f"Error during shutdown: {e}", exc_info=True)
        finally:
            self._shutdown_event.set()
    
    async def wait_for_shutdown(self) -> None:
        """
        Wait for shutdown signal.
        
        This method blocks until a shutdown is requested, allowing the
        engine to run indefinitely until stopped.
        """
        await self._shutdown_event.wait()
    
    def setup_signal_handlers(self) -> None:
        """
        Setup signal handlers for graceful shutdown.
        
        Handles SIGINT (Ctrl+C) and SIGTERM signals to trigger graceful
        shutdown of the engine.
        """
        def signal_handler(signum, frame):
            """Handle shutdown signals."""
            signal_name = signal.Signals(signum).name
            self.logger.info(f"Received {signal_name} signal, initiating shutdown...")
            
            # Schedule shutdown in the event loop
            asyncio.create_task(self.stop())
        
        # Register signal handlers
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        self.logger.info("Signal handlers registered for graceful shutdown")
    
    def get_status(self) -> Dict[str, Any]:
        """
        Get the current status of the workflow engine.
        
        Returns:
            Dictionary containing engine status information
        """
        trigger_status = {}
        if self.trigger_manager:
            trigger_status = self.trigger_manager.get_trigger_status()
        
        # Get state manager summaries
        state_summaries = {}
        for workflow_id, state_manager in self.state_managers.items():
            state_summaries[workflow_id] = state_manager.get_execution_summary()
        
        return {
            "running": not self._shutdown_requested,
            "workflows": {
                workflow_id: {
                    "name": workflow.name,
                    "description": workflow.description,
                    "node_count": len(workflow.nodes),
                    "edge_count": len(workflow.edges),
                    "has_agent": workflow_id in self.agents,
                    "has_runner": workflow_id in self.runners,
                    "has_state_manager": workflow_id in self.state_managers,
                    "state_summary": state_summaries.get(workflow_id, {})
                }
                for workflow_id, workflow in self.workflows.items()
            },
            "triggers": trigger_status,
            "state_managers": {
                workflow_id: {
                    "workflow_state": state_manager.workflow_state.value,
                    "node_count": len(state_manager.nodes),
                    "transition_count": len(state_manager.state_transitions)
                }
                for workflow_id, state_manager in self.state_managers.items()
            },
            "config": {
                "mongo_uri": self.config.mongo_uri,
                "mongo_database": self.config.mongo_database,
                "mongo_collection": self.config.mongo_collection,
                "llm_provider": self.config.llm_config.provider,
                "llm_model": self.config.llm_config.model,
                "log_level": self.config.log_level,
            }
        }


# Export public classes
__all__ = [
    "WorkflowEngine",
]
