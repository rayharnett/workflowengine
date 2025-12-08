# Design Document

## Overview

This design document specifies enhancements to the existing ADK Workflow Engine to properly leverage Google's Agent Development Kit capabilities. The current implementation uses basic ADK features but misses critical functionality including proper context management, event processing, workflow agents, streaming, and advanced callbacks.

The enhanced system will:
- Replace manual state management with ADK's context-based state system
- Implement event-driven architecture using ADK's event processing
- Utilize ADK's built-in workflow agents (SequentialAgent, ParallelAgent, LoopAgent) instead of custom flow control
- Add streaming support for real-time responses
- Implement comprehensive callbacks for guardrails and validation
- Support multi-agent systems using AgentTool and agent transfer
- Integrate memory service for cross-session context
- Use ADK's authentication system for credential management

## Architecture

### Current vs Enhanced Architecture

**Current Architecture Issues:**
- Node executors receive `context: Any` but don't use ToolContext methods
- Manual state storage instead of `context.state` assignments
- No event processing from runner
- Custom FlowController instead of ADK workflow agents
- No streaming support
- Missing model and tool callbacks
- Manual credential management

**Enhanced Architecture:**

```
┌─────────────────────────────────────────────────────────────────┐
│                    Enhanced Workflow Engine                      │
│                                                                   │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │         Event Processor (NEW)                              │ │
│  │  - Process all events from runner                          │ │
│  │  - Handle state_delta, artifact_delta                      │ │
│  │  - Process transfer_to_agent, escalate signals             │ │
│  │  - Stream partial responses                                │ │
│  └────────────────────────────────────────────────────────────┘ │
│                           ↓                                      │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │         ADK Workflow Agents (REPLACES FlowController)      │ │
│  │  - SequentialAgent for linear workflows                    │ │
│  │  - ParallelAgent for concurrent execution                  │ │
│  │  - LoopAgent for iterative workflows                       │ │
│  │  - AgentTool for sub-workflows                             │ │
│  └────────────────────────────────────────────────────────────┘ │
│                           ↓                                      │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │         Enhanced Node Executors                            │ │
│  │  - Use ToolContext.state for state management              │ │
│  │  - Use context.save_artifact() / load_artifact()           │ │
│  │  - Use context.search_memory() for memory                  │ │
│  │  - Use context.request_credential() for auth               │ │
│  └────────────────────────────────────────────────────────────┘ │
│                           ↓                                      │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │         Callback System (NEW)                              │ │
│  │  - before_model_callback: Content filtering                │ │
│  │  - after_model_callback: Response sanitization             │ │
│  │  - before_tool_callback: Argument validation               │ │
│  │  - after_tool_callback: Result post-processing             │ │
│  └────────────────────────────────────────────────────────────┘ │
│                           ↓                                      │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │         Memory Service (NEW)                               │ │
│  │  - Cross-session context storage                           │ │
│  │  - Memory search integration                               │ │
│  │  - User-scoped and session-scoped data                     │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

## Components and Interfaces

### 1. Event Processor (`event_processor.py`) - NEW

**Responsibility**: Process all events from the ADK runner and handle event actions

**Key Classes**:
```python
from google.adk.events import Event
from typing import AsyncGenerator, Optional

class EventProcessor:
    def __init__(self, workflow_engine: 'WorkflowEngine')
    
    async def process_event_stream(
        self, 
        events: AsyncGenerator[Event, None]
    ) -> AsyncGenerator[Event, None]:
        """Process events and handle actions"""
        
    def _handle_state_delta(self, event: Event) -> None:
        """Log and process state changes"""
        
    def _handle_artifact_delta(self, event: Event) -> None:
        """Log and process artifact changes"""
        
    def _handle_agent_transfer(self, event: Event) -> Optional[str]:
        """Return target agent name if transfer requested"""
        
    def _handle_escalate(self, event: Event) -> bool:
        """Return True if loop should terminate"""
        
    def _is_streaming_chunk(self, event: Event) -> bool:
        """Check if event is a partial streaming response"""
        
    def _is_final_response(self, event: Event) -> bool:
        """Use event.is_final_response() to identify complete responses"""
```

**Interface**:
- Input: AsyncGenerator of Event objects from runner
- Output: Processed events with action handling
- Side Effects: Logs state/artifact changes, triggers agent transfers

### 2. Enhanced Node Executors (`node_executors/`) - MODIFIED

**Changes**: Update all executors to properly use ToolContext

**Base Interface**:
```python
from google.adk.tools import ToolContext
from typing import Dict, Any

class BaseNodeExecutor(ABC):
    @abstractmethod
    async def execute(
        self, 
        tool_context: ToolContext,  # Changed from context: Any
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute node using proper ToolContext methods"""
```

**Key Changes for All Executors**:
```python
# OLD WAY (Current Implementation)
def execute(self, context: Any, inputs: Dict, properties: Dict):
    # Manual state access
    value = self.session_state.get("key")
    self.session_state["key"] = new_value
    
    # Manual artifact handling
    artifact_service.save(...)

# NEW WAY (Enhanced Implementation)
async def execute(self, tool_context: ToolContext, inputs: Dict, properties: Dict):
    # Use context.state
    value = tool_context.state.get("key")
    tool_context.state["key"] = new_value  # Automatically tracked in state_delta
    
    # Use context methods for artifacts
    await tool_context.save_artifact("filename", part)
    part = await tool_context.load_artifact("filename")
    artifacts = await tool_context.list_artifacts()
    
    # Use context for memory search
    if tool_context.memory_service:
        results = await tool_context.search_memory("query")
    
    # Use context for authentication
    if not tool_context.state.get("api_key"):
        auth_config = AuthConfig(...)
        tool_context.request_credential(auth_config)
        tool_context.actions.requested_auth_configs[tool_context.function_call_id] = auth_config
        return {"status": "Auth Required"}
    
    # Access tracking info
    logger.info(f"Executing tool in invocation {tool_context.invocation_id}")
```

### 3. Workflow Agent Factory (`workflow_agent_factory.py`) - NEW

**Responsibility**: Create ADK workflow agents from workflow definitions

**Key Classes**:
```python
from google.adk.agents import SequentialAgent, ParallelAgent, LoopAgent, LlmAgent
from google.adk.tools import AgentTool

class WorkflowAgentFactory:
    def __init__(self, llm_config: LLMConfig, agent_factory: AgentFactory)
    
    def create_workflow_agent(
        self, 
        workflow: WorkflowDefinition
    ) -> Union[SequentialAgent, ParallelAgent, LoopAgent, LlmAgent]:
        """Create appropriate workflow agent based on workflow structure"""
        
    def _analyze_workflow_structure(
        self, 
        workflow: WorkflowDefinition
    ) -> WorkflowType:
        """Determine if workflow is sequential, parallel, or loop-based"""
        
    def _create_sequential_agent(
        self, 
        workflow: WorkflowDefinition
    ) -> SequentialAgent:
        """Create SequentialAgent for linear workflows"""
        
    def _create_parallel_agent(
        self, 
        workflow: WorkflowDefinition
    ) -> ParallelAgent:
        """Create ParallelAgent for concurrent branches"""
        
    def _create_loop_agent(
        self, 
        workflow: WorkflowDefinition
    ) -> LoopAgent:
        """Create LoopAgent for iterative workflows"""
        
    def _wrap_subworkflow_as_agent_tool(
        self, 
        node: NodeDefinition
    ) -> AgentTool:
        """Wrap sub-workflow as AgentTool for multi-agent systems"""
```

**Workflow Type Detection**:
```python
class WorkflowType(Enum):
    SEQUENTIAL = "sequential"  # Linear node execution
    PARALLEL = "parallel"      # Multiple parallel branches
    LOOP = "loop"              # Iterative with condition
    HYBRID = "hybrid"          # Mix of patterns
```

### 4. Callback Manager (`callback_manager.py`) - NEW

**Responsibility**: Manage all callback implementations

**Key Classes**:
```python
from google.adk.agents.callback_context import CallbackContext
from google.adk.tools import ToolContext
from google.adk.models import LlmRequest, LlmResponse
from google.genai import types
from typing import Optional, Dict, Any

class CallbackManager:
    def __init__(self, config: CallbackConfig)
    
    # Model Callbacks
    async def before_model_callback(
        self, 
        callback_context: CallbackContext, 
        llm_request: LlmRequest
    ) -> Optional[LlmResponse]:
        """Validate prompts, implement content filtering"""
        
    async def after_model_callback(
        self, 
        callback_context: CallbackContext, 
        llm_response: LlmResponse
    ) -> Optional[LlmResponse]:
        """Sanitize and format LLM responses"""
        
    # Tool Callbacks
    async def before_tool_callback(
        self, 
        tool_context: ToolContext, 
        tool_name: str, 
        args: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Validate tool arguments"""
        
    async def after_tool_callback(
        self, 
        tool_context: ToolContext, 
        tool_name: str, 
        result: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Post-process tool results"""
        
    # Agent Callbacks
    async def before_agent_callback(
        self, 
        callback_context: CallbackContext
    ) -> Optional[types.Content]:
        """Pre-process agent execution"""
        
    async def after_agent_callback(
        self, 
        callback_context: CallbackContext, 
        content: types.Content
    ) -> Optional[types.Content]:
        """Post-process agent output"""
```

**Content Filtering Implementation**:
```python
class ContentFilter:
    def __init__(self, policy_config: Dict[str, Any])
    
    def check_prompt(self, prompt: str) -> tuple[bool, Optional[str]]:
        """Returns (is_valid, error_message)"""
        
    def sanitize_response(self, response: str) -> str:
        """Remove or mask inappropriate content"""
```

### 5. Memory Service Integration (`memory_service.py`) - NEW

**Responsibility**: Integrate ADK's MemoryService for cross-session context

**Key Classes**:
```python
from google.adk.memory import MemoryService
from typing import List, Dict, Any

class WorkflowMemoryService:
    def __init__(self, memory_service: MemoryService)
    
    async def search_workflow_memory(
        self, 
        query: str, 
        workflow_id: str,
        user_id: str
    ) -> List[Dict[str, Any]]:
        """Search memory for workflow-specific context"""
        
    async def store_workflow_result(
        self, 
        workflow_id: str,
        user_id: str,
        result: Dict[str, Any],
        metadata: Dict[str, Any]
    ) -> None:
        """Store important workflow results in memory"""
        
    async def get_user_context(
        self, 
        user_id: str
    ) -> Dict[str, Any]:
        """Retrieve user-scoped context"""
```

### 6. Streaming Manager (`streaming_manager.py`) - NEW

**Responsibility**: Handle streaming responses from ADK

**Key Classes**:
```python
from google.adk.events import Event
from typing import AsyncGenerator, Callable

class StreamingManager:
    def __init__(self)
    
    async def stream_events(
        self, 
        events: AsyncGenerator[Event, None],
        on_chunk: Callable[[str], None]
    ) -> Event:
        """Stream partial responses and return final event"""
        
    def _accumulate_streaming_text(
        self, 
        event: Event, 
        accumulator: str
    ) -> str:
        """Accumulate streaming text chunks"""
        
    def _is_streaming_enabled(
        self, 
        workflow: WorkflowDefinition
    ) -> bool:
        """Check if workflow has streaming enabled"""
```

### 7. Authentication Manager (`auth_manager.py`) - NEW

**Responsibility**: Manage ADK authentication flows

**Key Classes**:
```python
from google.adk.auth import AuthConfig
from google.adk.tools import ToolContext
from typing import Optional, Dict, Any

class AuthenticationManager:
    def __init__(self)
    
    def create_auth_config(
        self, 
        credential_type: str, 
        scope: str
    ) -> AuthConfig:
        """Create AuthConfig for credential requests"""
        
    async def request_credentials(
        self, 
        tool_context: ToolContext, 
        auth_config: AuthConfig
    ) -> None:
        """Trigger authentication flow"""
        
    async def get_credentials(
        self, 
        tool_context: ToolContext, 
        auth_config: AuthConfig
    ) -> Optional[Dict[str, Any]]:
        """Retrieve provided credentials"""
        
    def cache_credentials(
        self, 
        tool_context: ToolContext, 
        credential_type: str, 
        credentials: Dict[str, Any]
    ) -> None:
        """Cache credentials in state"""
```

## Data Models

### Enhanced Workflow Definition

Add streaming and callback configuration:

```python
@dataclass
class WorkflowConfiguration:
    streaming_enabled: bool = False
    content_filtering_enabled: bool = True
    memory_enabled: bool = False
    authentication_required: bool = False
    callback_config: Optional[Dict[str, Any]] = None

@dataclass
class WorkflowDefinition:
    # ... existing fields ...
    configuration: WorkflowConfiguration = field(default_factory=WorkflowConfiguration)
```

### Event Action Tracking

```python
@dataclass
class EventActionLog:
    event_id: str
    invocation_id: str
    timestamp: float
    state_delta: Dict[str, Any]
    artifact_delta: Dict[str, Any]
    transfer_to_agent: Optional[str]
    escalate: bool
    skip_summarization: bool
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: ToolContext State Usage
*For any* node executor execution, state reads should use `tool_context.state.get()` and state writes should use `tool_context.state[key] = value`.
**Validates: Requirements 1.1, 1.2**

### Property 2: Artifact Context Methods
*For any* artifact operation, the executor should use `tool_context.save_artifact()`, `tool_context.load_artifact()`, or `tool_context.list_artifacts()` instead of direct service calls.
**Validates: Requirements 1.3, 1.4, 1.5**

### Property 3: Event Processing Completeness
*For any* runner execution, all events yielded by `runner.run_async()` should be processed by the EventProcessor.
**Validates: Requirements 2.1**

### Property 4: State Delta Logging
*For any* event containing `event.actions.state_delta`, the EventProcessor should log the state change.
**Validates: Requirements 2.2**

### Property 5: Artifact Delta Logging
*For any* event containing `event.actions.artifact_delta`, the EventProcessor should log the artifact change.
**Validates: Requirements 2.3**

### Property 6: Agent Transfer Handling
*For any* event with `event.actions.transfer_to_agent` set, the EventProcessor should transfer control to the specified agent.
**Validates: Requirements 2.4**

### Property 7: Sequential Workflow Agent Usage
*For any* workflow with sequential node structure, the WorkflowAgentFactory should create a SequentialAgent.
**Validates: Requirements 3.1**

### Property 8: Parallel Workflow Agent Usage
*For any* workflow with parallel branches, the WorkflowAgentFactory should create a ParallelAgent.
**Validates: Requirements 3.2**

### Property 9: Loop Workflow Agent Usage
*For any* workflow with loop conditions, the WorkflowAgentFactory should create a LoopAgent.
**Validates: Requirements 3.3**

### Property 10: Sub-workflow AgentTool Wrapping
*For any* workflow node representing a sub-workflow, the factory should wrap it as an AgentTool.
**Validates: Requirements 4.1**

### Property 11: Agent Transfer State Passing
*For any* agent transfer, the current session state should be passed to the target agent.
**Validates: Requirements 4.4**

### Property 12: Streaming Event Processing
*For any* agent execution with streaming enabled, the engine should use `runner.run_async()` to get an async generator of events.
**Validates: Requirements 5.1**

### Property 13: Partial Event Detection
*For any* event with `event.partial == True`, the StreamingManager should identify it as a streaming chunk.
**Validates: Requirements 5.2**

### Property 14: Final Response Detection
*For any* event stream, the engine should use `event.is_final_response()` to identify complete responses.
**Validates: Requirements 5.4**

### Property 15: Before Model Callback Registration
*For any* agent creation, the CallbackManager should register a before_model_callback.
**Validates: Requirements 6.1**

### Property 16: Content Policy Validation
*For any* before_model_callback execution, the prompt should be validated against content policies.
**Validates: Requirements 6.2**

### Property 17: After Model Callback Registration
*For any* agent creation, the CallbackManager should register an after_model_callback.
**Validates: Requirements 6.4**

### Property 18: Before Tool Callback Registration
*For any* agent creation, the CallbackManager should register a before_tool_callback.
**Validates: Requirements 7.1**

### Property 19: Tool Argument Validation
*For any* before_tool_callback execution, tool arguments should be validated against the tool schema.
**Validates: Requirements 7.2**

### Property 20: After Tool Callback Registration
*For any* agent creation, the CallbackManager should register an after_tool_callback.
**Validates: Requirements 7.4**

### Property 21: Memory Service Configuration
*For any* engine startup with memory enabled, a MemoryService should be configured.
**Validates: Requirements 8.1**

### Property 22: Memory Search Usage
*For any* node executor needing memory, it should use `context.search_memory()` with a query.
**Validates: Requirements 8.2**

### Property 23: Credential Request Triggering
*For any* node requiring credentials, it should use `context.request_credential()` to trigger an auth flow.
**Validates: Requirements 9.1**

### Property 24: Credential Retrieval
*For any* provided credentials, the engine should use `context.get_auth_response()` to retrieve them.
**Validates: Requirements 9.3**

### Property 25: State Assignment Pattern
*For any* state modification, the code should use `context.state[key] = value` instead of manual state storage.
**Validates: Requirements 10.1**

### Property 26: State Delta Tracking
*For any* state modification via context.state, ADK should track the change in `event.actions.state_delta`.
**Validates: Requirements 10.2**

### Property 27: CallbackContext Usage
*For any* callback execution, it should receive a CallbackContext parameter.
**Validates: Requirements 11.1**

### Property 28: Invocation ID Logging
*For any* node executor execution, it should log `context.invocation_id` for tracing.
**Validates: Requirements 12.1**

### Property 29: Context Artifact Methods
*For any* binary data operation, the code should use context methods (`save_artifact`, `load_artifact`, `list_artifacts`).
**Validates: Requirements 13.1, 13.2, 13.3**

### Property 30: Event Type Handling
*For any* event processing, the EventProcessor should handle all event types (user message, agent reply, tool call, state change, error).
**Validates: Requirements 14.1, 14.2, 14.3, 14.4, 14.5**

### Property 31: FlowController Replacement
*For any* workflow execution, ADK workflow agents should be used instead of custom FlowController.
**Validates: Requirements 15.1, 15.2, 15.3, 15.4**

### Property 32: Streaming Configuration
*For any* workflow with streaming configuration, the engine should enable or disable streaming accordingly.
**Validates: Requirements 16.1, 16.2, 16.3**

### Property 33: Content Filtering Execution
*For any* before_model_callback with content filtering enabled, prompts should be checked against content policy.
**Validates: Requirements 17.1**

### Property 34: Argument Validation Execution
*For any* before_tool_callback execution, arguments should be validated against the tool's input schema.
**Validates: Requirements 18.1**

### Property 35: Memory Search Enhancement
*For any* node executor beginning execution with memory enabled, memory should be searched for relevant context.
**Validates: Requirements 19.1**

### Property 36: Authentication Flow Triggering
*For any* node requiring uncached credentials, an authentication flow should be triggered automatically.
**Validates: Requirements 20.1**

## Error Handling

### Enhanced Error Handling with Context

```python
class EnhancedWorkflowExecutionError(Exception):
    def __init__(
        self, 
        workflow_id: str, 
        node_id: str, 
        invocation_id: str,  # NEW
        message: str, 
        cause: Exception = None
    ):
        self.invocation_id = invocation_id
        # ... rest of initialization
```

### Callback Error Handling

```python
class CallbackErrorHandler:
    @staticmethod
    async def handle_callback_error(
        callback_name: str,
        error: Exception,
        context: Union[CallbackContext, ToolContext]
    ) -> None:
        """Handle errors in callbacks gracefully"""
        logger.error(
            f"Callback {callback_name} failed in invocation {context.invocation_id}",
            exc_info=error
        )
        # Don't crash the workflow, log and continue
```

## Testing Strategy

### Unit Testing

Enhanced unit tests for new components:

1. **Event Processor Tests**:
   - Test state_delta processing
   - Test artifact_delta processing
   - Test agent transfer detection
   - Test streaming chunk identification

2. **Callback Tests**:
   - Test content filtering logic
   - Test argument validation
   - Test response sanitization
   - Mock CallbackContext and ToolContext

3. **Workflow Agent Factory Tests**:
   - Test workflow type detection
   - Test SequentialAgent creation
   - Test ParallelAgent creation
   - Test LoopAgent creation

4. **Context Usage Tests**:
   - Test ToolContext.state usage
   - Test artifact context methods
   - Test memory search integration
   - Test authentication flows

### Integration Testing

1. **End-to-End with Streaming**:
   - Create workflow with streaming enabled
   - Verify partial events are processed
   - Verify final response is identified

2. **Multi-Agent Workflow**:
   - Create workflow with sub-workflows
   - Verify AgentTool wrapping
   - Verify agent transfer

3. **Callback Integration**:
   - Test content filtering blocks inappropriate prompts
   - Test argument validation rejects invalid inputs
   - Test response sanitization modifies outputs

4. **Memory Integration**:
   - Test memory search enhances node execution
   - Test workflow results are stored in memory
   - Test cross-session context retrieval

## Migration Strategy

### Phase 1: Context Usage (High Priority)
1. Update all node executors to use ToolContext properly
2. Replace manual state management with context.state
3. Replace manual artifact handling with context methods
4. Add invocation_id logging

### Phase 2: Event Processing (High Priority)
1. Implement EventProcessor
2. Process all events from runner
3. Handle state_delta and artifact_delta
4. Implement agent transfer logic

### Phase 3: Callbacks (High Priority)
1. Implement CallbackManager
2. Add before_model_callback for content filtering
3. Add after_model_callback for response sanitization
4. Add before_tool_callback for argument validation
5. Add after_tool_callback for result post-processing

### Phase 4: Workflow Agents (High Value)
1. Implement WorkflowAgentFactory
2. Detect workflow types
3. Create SequentialAgent for linear workflows
4. Create ParallelAgent for parallel workflows
5. Create LoopAgent for iterative workflows
6. Deprecate custom FlowController

### Phase 5: Streaming (High Value)
1. Implement StreamingManager
2. Add streaming configuration to workflows
3. Process partial events
4. Emit streaming chunks

### Phase 6: Advanced Features (Nice to Have)
1. Integrate MemoryService
2. Implement authentication flows
3. Add AgentTool for sub-workflows
4. Implement agent transfer

## Deployment Considerations

### Updated Dependencies

```
# Existing dependencies
google-adk>=0.1.0
pymongo>=4.0.0
motor>=3.0.0

# New/Updated for enhanced features
# (Most features are in google-adk, but may need specific versions)
google-adk>=0.2.0  # Ensure latest version with all features
```

### Configuration Updates

```bash
# Existing configuration
MONGO_URI=mongodb://localhost:27017
LLM_PROVIDER=openai-compatible

# New configuration for enhanced features
ENABLE_STREAMING=true
ENABLE_CONTENT_FILTERING=true
ENABLE_MEMORY=false
MEMORY_SERVICE_TYPE=in_memory  # or vertex_ai
ENABLE_AUTHENTICATION=false
```

### Monitoring Enhancements

- Track event processing metrics (events/second, state deltas, artifact deltas)
- Monitor callback execution times
- Track agent transfers
- Monitor streaming performance
- Track memory search latency
- Monitor authentication flow success rates
