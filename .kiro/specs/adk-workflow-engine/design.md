# Design Document

## Overview

The ADK Workflow Engine is a Python-based system that dynamically loads workflow definitions from MongoDB and executes them using Google's Agent Development Kit. The engine transforms declarative workflow JSON into executable ADK agents with tools, callbacks, and event handlers. Each workflow operates as an independent agent that can be triggered by external events (like email polling) and executes a series of nodes representing operations such as data transformation, LLM interactions, API calls, and conditional branching.

The system architecture follows a modular design with clear separation between:
- **Workflow Loading**: MongoDB integration and workflow definition parsing
- **Agent Creation**: Dynamic ADK agent instantiation with tools and callbacks
- **Node Execution**: Individual node implementations as ADK tools
- **Flow Control**: Edge-based data routing and conditional branching
- **Trigger Management**: Event-driven workflow initiation (email polling, etc.)

## Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Workflow Engine Core                      │
│  ┌────────────────────────────────────────────────────────┐ │
│  │         Workflow Loader & Parser                       │ │
│  │  - MongoDB Connection                                  │ │
│  │  - Workflow Definition Parsing                         │ │
│  │  - Environment Variable Substitution                   │ │
│  └────────────────────────────────────────────────────────┘ │
│                           ↓                                  │
│  ┌────────────────────────────────────────────────────────┐ │
│  │         Agent Factory                                  │ │
│  │  - Dynamic Agent Creation                              │ │
│  │  - Tool Registration                                   │ │
│  │  - Callback Configuration                              │ │
│  └────────────────────────────────────────────────────────┘ │
│                           ↓                                  │
│  ┌────────────────────────────────────────────────────────┐ │
│  │         Workflow Executor                              │ │
│  │  - Node Execution Orchestration                        │ │
│  │  - Data Flow Management (via Session State)            │ │
│  │  - Error Handling                                      │ │
│  └────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
                           ↓
        ┌──────────────────┴──────────────────┐
        ↓                                      ↓
┌───────────────────┐              ┌───────────────────┐
│  Trigger Manager  │              │   Node Executors  │
│  - Email Polling  │              │  - Email Poll     │
│  - Scheduled      │              │  - Transform      │
│  - Manual         │              │  - LLM Prompt     │
└───────────────────┘              │  - Condition      │
                                   │  - Integration    │
                                   └───────────────────┘
```

### Component Interaction Flow

1. **Startup**: Engine connects to MongoDB and loads all active workflows
2. **Agent Creation**: For each workflow, create an ADK agent with:
   - Tools for each node type
   - Callbacks for flow control
   - Session service for state management
3. **Trigger Activation**: Start polling/listening for trigger events
4. **Workflow Execution**: When triggered:
   - Create new session
   - Execute nodes in order defined by edges
   - Pass data through session state
   - Handle conditions and branching
5. **Completion**: Log results and clean up session

## Components and Interfaces

### 1. Workflow Loader (`workflow_loader.py`)

**Responsibility**: Load and parse workflow definitions from MongoDB

**Key Classes**:
```python
class WorkflowLoader:
    def __init__(self, mongo_uri: str, database: str, collection: str)
    async def connect(self) -> None
    async def load_production_workflows(self) -> List[WorkflowDefinition]
    async def watch_for_changes(self) -> AsyncIterator[WorkflowDefinition]
    def _substitute_env_vars(self, value: Any) -> Any
```

**Interface**:
- Input: MongoDB connection parameters
- Output: List of `WorkflowDefinition` objects
- Error Handling: Retry logic with exponential backoff

### 2. Workflow Definition (`workflow_definition.py`)

**Responsibility**: Represent parsed workflow structure

**Key Classes**:
```python
@dataclass
class NodeDefinition:
    id: str
    type: str
    component_type: str
    properties: Dict[str, Any]
    position: Dict[str, float]

@dataclass
class EdgeDefinition:
    id: str
    source: str
    source_handle: str
    target: str
    target_handle: str

@dataclass
class WorkflowDefinition:
    id: str
    name: str
    description: str
    status: str
    nodes: List[NodeDefinition]
    edges: List[EdgeDefinition]
    team_id: str
    version: int
```

### 3. Agent Factory (`agent_factory.py`)

**Responsibility**: Create ADK agents from workflow definitions

**Key Classes**:
```python
class AgentFactory:
    def __init__(self, llm_config: LLMConfig)
    async def create_agent(self, workflow: WorkflowDefinition) -> LlmAgent
    def _create_tools_for_nodes(self, nodes: List[NodeDefinition]) -> List[Tool]
    def _create_callbacks(self, workflow: WorkflowDefinition) -> Dict[str, Callable]
    def _build_execution_graph(self, edges: List[EdgeDefinition]) -> ExecutionGraph
```

**Interface**:
- Input: `WorkflowDefinition`
- Output: Configured `LlmAgent` instance
- Dependencies: Node executors, LLM configuration

### 4. Node Executors (`node_executors/`)

**Responsibility**: Implement execution logic for each node type

**Base Interface**:
```python
class BaseNodeExecutor(ABC):
    @abstractmethod
    async def execute(self, 
                     context: ToolContext, 
                     inputs: Dict[str, Any],
                     properties: Dict[str, Any]) -> Dict[str, Any]
```

**Implementations**:
- `EmailPollExecutor`: Poll email inbox using IMAP
- `TransformExecutor`: Execute JavaScript transformations
- `LLMPromptExecutor`: Send prompts to LLM
- `ConditionExecutor`: Evaluate conditional expressions
- `EmailSendExecutor`: Send emails via SMTP
- `WorkdayFetchExecutor`: Fetch data from Workday API
- `PDFConvertExecutor`: Convert documents to PDF
- `DataStoreExecutor`: Store data to database/storage

### 5. Flow Controller (`flow_controller.py`)

**Responsibility**: Manage execution flow based on edges and conditions

**Key Classes**:
```python
class ExecutionGraph:
    def __init__(self, edges: List[EdgeDefinition])
    def get_next_nodes(self, current_node: str, output_handle: str) -> List[str]
    def get_input_mapping(self, node_id: str) -> Dict[str, str]
    def get_start_nodes(self) -> List[str]

class FlowController:
    def __init__(self, graph: ExecutionGraph)
    async def execute_workflow(self, 
                               agent: LlmAgent,
                               initial_data: Dict[str, Any],
                               session_id: str) -> Dict[str, Any]
```

### 6. Trigger Manager (`trigger_manager.py`)

**Responsibility**: Manage workflow triggers (email polling, scheduled, etc.)

**Key Classes**:
```python
class TriggerManager:
    def __init__(self)
    async def register_trigger(self, workflow_id: str, trigger_config: Dict[str, Any])
    async def start_all_triggers(self)
    async def stop_all_triggers(self)

class EmailPollTrigger:
    def __init__(self, config: Dict[str, Any], callback: Callable)
    async def start(self)
    async def stop(self)
    async def _poll_loop(self)
```

### 7. LLM Configuration (`llm_config.py`)

**Responsibility**: Configure LLM providers (Gemini, OpenAI-compatible)

**Key Classes**:
```python
@dataclass
class LLMConfig:
    provider: str  # "gemini", "openai", "openai-compatible"
    model: str
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 1000

class LLMFactory:
    @staticmethod
    def create_llm(config: LLMConfig) -> BaseLlm
```

### 8. Workflow Engine (`workflow_engine.py`)

**Responsibility**: Main orchestrator that ties all components together

**Key Classes**:
```python
class WorkflowEngine:
    def __init__(self, config: EngineConfig)
    async def start(self)
    async def stop(self)
    async def reload_workflows(self)
    def _setup_logging(self)
```

## Data Models

### Workflow Definition (MongoDB Schema)

```json
{
  "_id": ObjectId,
  "name": "string",
  "description": "string",
  "teamId": ObjectId,
  "status": "active" | "inactive" | "draft",
  "version": "number",
  "nodes": [
    {
      "id": "string",
      "type": "default",
      "position": {"x": "number", "y": "number"},
      "data": {
        "label": "string",
        "componentType": "string",
        "componentDefinition": {...},
        "properties": {...}
      }
    }
  ],
  "edges": [
    {
      "id": "string",
      "source": "string",
      "sourceHandle": "string",
      "target": "string",
      "targetHandle": "string"
    }
  ],
  "createdBy": ObjectId,
  "createdAt": Date,
  "lastModifiedBy": ObjectId,
  "lastModifiedAt": Date
}
```

### Session State Structure

The ADK session state will store intermediate data as workflows execute:

```python
{
  # Node outputs keyed by "nodeId.outputHandle"
  "email-poll-1.selectedEmail": {...},
  "transform-1.output": {...},
  "llm-1.output": "string",
  
  # Workflow metadata
  "workflow_id": "string",
  "workflow_name": "string",
  "execution_start": "timestamp",
  
  # Temporary execution data
  "temp:current_node": "string",
  "temp:execution_path": ["node1", "node2", ...]
}
```

### Configuration Model

```python
@dataclass
class EngineConfig:
    mongo_uri: str
    mongo_database: str
    mongo_collection: str
    llm_config: LLMConfig
    log_level: str = "INFO"
    max_concurrent_workflows: int = 10
```

## Error Handling

### Error Categories

1. **Startup Errors**:
   - MongoDB connection failures → Retry with exponential backoff
   - Invalid configuration → Fail fast with clear error message
   - LLM provider unavailable → Log warning, continue with other workflows

2. **Workflow Loading Errors**:
   - Invalid JSON → Skip workflow, log warning
   - Missing required fields → Skip workflow, log warning
   - Environment variable not found → Log warning, leave placeholder

3. **Execution Errors**:
   - Node execution failure → Halt workflow, log error with context
   - Tool timeout → Halt workflow, log timeout error
   - LLM API error → Retry up to 3 times, then fail workflow

4. **Integration Errors**:
   - Email connection failure → Log error, retry on next poll interval
   - API authentication failure → Halt workflow, log auth error
   - Network timeout → Retry with backoff, then fail

### Error Handling Strategy

```python
class WorkflowExecutionError(Exception):
    def __init__(self, workflow_id: str, node_id: str, message: str, cause: Exception = None)

class ErrorHandler:
    @staticmethod
    async def handle_node_error(error: Exception, context: Dict[str, Any]) -> None:
        # Log error with full context
        # Update workflow status
        # Optionally notify administrators
        # Clean up resources
```

### Logging Strategy

- **Structured Logging**: Use Python's `logging` module with JSON formatting
- **Log Levels**:
  - DEBUG: Detailed execution traces, state changes
  - INFO: Workflow start/stop, node execution
  - WARNING: Recoverable errors, missing optional config
  - ERROR: Workflow failures, integration errors
  - CRITICAL: System-level failures

## Testing Strategy

### Unit Testing

Unit tests will verify individual components in isolation:

1. **Workflow Loader Tests**:
   - Test MongoDB connection and query logic
   - Test environment variable substitution
   - Test error handling for invalid workflows

2. **Node Executor Tests**:
   - Test each executor with various input combinations
   - Test error conditions (invalid inputs, API failures)
   - Mock external dependencies (email servers, APIs)

3. **Flow Controller Tests**:
   - Test graph construction from edges
   - Test node ordering and execution paths
   - Test conditional branching logic

4. **Agent Factory Tests**:
   - Test agent creation with different workflow configurations
   - Test tool registration
   - Test callback setup

### Integration Testing

Integration tests will verify component interactions:

1. **End-to-End Workflow Tests**:
   - Load sample workflow from test MongoDB
   - Execute complete workflow with mocked integrations
   - Verify correct data flow through nodes
   - Verify session state updates

2. **Trigger Integration Tests**:
   - Test email polling with test IMAP server
   - Verify workflow execution on trigger
   - Test concurrent workflow execution

3. **LLM Integration Tests**:
   - Test with local LM Studio instance
   - Verify prompt construction and response parsing
   - Test error handling for LLM failures

### Test Data

Create sample workflows for testing:
- Simple linear workflow (3-4 nodes)
- Workflow with conditional branching
- Workflow with email trigger
- Workflow with LLM interaction
- Workflow with error conditions

## Deployment Considerations

### Environment Variables

```bash
# MongoDB Configuration
MONGO_URI=mongodb://localhost:27017
MONGO_DATABASE=hrassist
MONGO_COLLECTION=workflows

# LLM Configuration
LLM_PROVIDER=openai-compatible
LLM_BASE_URL=http://localhost:1234/v1
LLM_MODEL=mistralai/ministral-3-3b
LLM_API_KEY=  # Optional for local LM Studio

# Email Configuration (for nodes)
EMAIL_PASSWORD=app_password_here
SMTP_PASSWORD=smtp_password_here

# Workday Configuration (for nodes)
WORKDAY_USERNAME=integration_user
WORKDAY_PASSWORD=integration_password

# Engine Configuration
LOG_LEVEL=INFO
MAX_CONCURRENT_WORKFLOWS=10
```

### Dependencies

```
# Core dependencies
google-adk>=0.1.0
pymongo>=4.0.0
motor>=3.0.0  # Async MongoDB driver

# LLM providers
openai>=1.0.0  # For OpenAI-compatible endpoints

# Email handling
aiosmtplib>=2.0.0
aioimaplib>=1.0.0

# Data processing
jsonpath-ng>=1.5.0

# Utilities
python-dotenv>=1.0.0
pydantic>=2.0.0
```

### Docker Deployment

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/

CMD ["python", "-m", "src.workflow_engine"]
```

### Monitoring and Observability

- **Metrics**: Track workflow execution counts, success/failure rates, execution duration
- **Tracing**: Use ADK's built-in event tracing for debugging
- **Health Checks**: Expose HTTP endpoint for liveness/readiness probes
- **Alerts**: Configure alerts for repeated workflow failures, MongoDB connection issues

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: MongoDB Connection with Retry
*For any* valid MongoDB connection string, when the engine starts and connection fails, the system should retry with exponential backoff up to 5 attempts before giving up.
**Validates: Requirements 2.1, 2.4**

### Property 2: Active Workflow Query Filtering
*For any* database state containing workflows with various status values, querying for active workflows should return only workflows where status equals "active".
**Validates: Requirements 2.2**

### Property 3: Workflow Definition Parsing
*For any* valid workflow JSON document, parsing should produce a WorkflowDefinition object with all required fields populated correctly.
**Validates: Requirements 2.3**

### Property 4: Invalid Workflow Handling
*For any* workflow definition with invalid JSON or missing required fields, the engine should log a warning and skip that workflow without crashing.
**Validates: Requirements 2.5**

### Property 5: Agent Creation from Workflow
*For any* valid workflow definition, loading the workflow should create exactly one ADK agent instance.
**Validates: Requirements 3.1**

### Property 6: Agent Metadata Mapping
*For any* workflow definition with name N and description D, the created agent should have name N and description D.
**Validates: Requirements 3.2, 3.3**

### Property 7: LLM Model Configuration
*For any* workflow containing nodes of type "llm-prompt" with model M specified, the created agent should be configured to use model M.
**Validates: Requirements 3.4**

### Property 8: Tool Registration
*For any* workflow containing tool-requiring nodes, the created agent should have all corresponding ADK tools registered.
**Validates: Requirements 3.5**

### Property 9: Node Type to Executor Mapping
*For any* workflow node with a recognized componentType, the engine should create the correct executor (tool or callback) for that component type.
**Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5**

### Property 10: Edge Data Flow Mapping
*For any* edge connecting source node S with output handle O to target node T with input handle I, the engine should map S.O to T.I in the execution graph.
**Validates: Requirements 5.1**

### Property 11: Node Output Storage
*For any* node execution that completes successfully, the output should be stored in ADK session state with key "nodeId.outputHandle".
**Validates: Requirements 5.2**

### Property 12: Node Input Retrieval
*For any* node execution with required inputs, the engine should retrieve input values from session state using the correct input handle keys.
**Validates: Requirements 5.3**

### Property 13: Multiple Edge Data Merging
*For any* target node input with multiple incoming edges, the engine should merge the data according to the input type specification.
**Validates: Requirements 5.4**

### Property 14: Missing Input Error Handling
*For any* node execution where a required input is missing from session state, the engine should log an error and halt workflow execution.
**Validates: Requirements 5.5**

### Property 15: Email Polling Trigger Activation
*For any* workflow containing a node with componentType "integration-email-poll", the engine should start a polling process for that workflow.
**Validates: Requirements 6.1**

### Property 16: Email Server Connection Parameters
*For any* email polling execution, the connection should use the configured host, port, username, and password from the node properties.
**Validates: Requirements 6.2**

### Property 17: Email LLM Filtering
*For any* set of retrieved emails, the engine should apply the configured LLM filter instruction to determine which emails match the workflow criteria.
**Validates: Requirements 6.3**

### Property 18: Email Match Workflow Trigger
*For any* email that matches the filter criteria, the engine should trigger workflow execution with the email data as input.
**Validates: Requirements 6.4**

### Property 19: Polling Interval Repetition
*For any* polling process, after the configured interval elapses, the engine should repeat the email check process.
**Validates: Requirements 6.5**

### Property 20: Condition Operator Application
*For any* condition node evaluation, the engine should use the configured operator to compare input values.
**Validates: Requirements 7.1**

### Property 21: Conditional Branching
*For any* condition node evaluation, the engine should follow edges connected to the "true" output handle when the condition is true, and edges connected to the "false" output handle when the condition is false.
**Validates: Requirements 7.2, 7.3**

### Property 22: Custom Condition JavaScript Evaluation
*For any* condition node with operator "custom", the engine should evaluate the condition as a JavaScript expression.
**Validates: Requirements 7.4**

### Property 23: Condition Evaluation Error Handling
*For any* condition evaluation that fails, the engine should log the error and halt workflow execution.
**Validates: Requirements 7.5**

### Property 24: Transform Sandboxed Execution
*For any* transform node execution, the engine should evaluate the transformation expression in a sandboxed JavaScript environment.
**Validates: Requirements 8.1**

### Property 25: Transform Type Execution
*For any* transform node with type T (javascript, template, or jsonPath), the engine should execute the transformation using the appropriate method for type T.
**Validates: Requirements 8.2, 8.3, 8.4**

### Property 26: Transform Error Recovery
*For any* transformation execution that fails, the engine should log the error and return the original input data unchanged.
**Validates: Requirements 8.5**

### Property 27: LLM Prompt Construction
*For any* LLM node execution, the engine should construct a prompt by combining the configured template with the input data.
**Validates: Requirements 9.1**

### Property 28: LLM Request Transmission
*For any* constructed prompt, the engine should send it to the specified language model via ADK.
**Validates: Requirements 9.2**

### Property 29: LLM Response Extraction
*For any* LLM response received, the engine should extract the generated text from the response.
**Validates: Requirements 9.3**

### Property 30: LLM Parameter Passing
*For any* LLM node with configured temperature or maxTokens parameters, the engine should pass these parameters to the LLM.
**Validates: Requirements 9.4, 9.5**

### Property 31: OpenAI-Compatible Provider Connection
*For any* LLM configuration with provider set to "openai-compatible", the engine should connect to the specified base URL endpoint.
**Validates: Requirements 9.6**

### Property 32: Node Failure Error Logging
*For any* node execution failure, the engine should log the error with workflow name, node ID, and error details.
**Validates: Requirements 10.1**

### Property 33: Workflow Instance Isolation
*For any* node execution failure in workflow W, the engine should halt execution of workflow W but continue processing other active workflows.
**Validates: Requirements 10.2, 10.3**

### Property 34: Polling Error Retry
*For any* email polling error, the engine should log the error and retry after the next polling interval.
**Validates: Requirements 10.4**

### Property 35: Database Reconnection
*For any* database connection error, the engine should attempt to reconnect before processing the next workflow event.
**Validates: Requirements 10.5**

### Property 36: Node Execution Logging
*For any* workflow execution, the engine should log each node execution with timestamp, node ID, and input data.
**Validates: Requirements 11.1**

### Property 37: Workflow Completion Logging
*For any* workflow that completes, the engine should log the final output and execution duration.
**Validates: Requirements 11.2**

### Property 38: State Persistence
*For any* workflow state change, the engine should persist the state using ADK session management.
**Validates: Requirements 11.3**

### Property 39: Event History Maintenance
*For any* workflow using ADK events, the engine should maintain a complete event history for the session.
**Validates: Requirements 11.4**

### Property 40: Debug Logging Detail
*For any* workflow execution when debugging is enabled, the engine should log detailed information about ADK callbacks and tool executions.
**Validates: Requirements 11.5**

### Property 41: Environment Variable Substitution
*For any* node property or LLM configuration value containing the pattern "${VARIABLE_NAME}", the engine should replace it with the corresponding environment variable value before creating agents.
**Validates: Requirements 12.1, 12.3, 12.5, 12.6**

### Property 42: Missing Environment Variable Handling
*For any* environment variable that is not found, the engine should log a warning and leave the placeholder unchanged.
**Validates: Requirements 12.2**

### Property 43: Credential Logging Protection
*For any* environment variable used for credentials, the engine should not log the actual value in debug output.
**Validates: Requirements 12.4**

### Property 44: LLM Configuration Loading
*For any* engine startup, the engine should read LLM configuration from environment variables or configuration file.
**Validates: Requirements 13.1**

### Property 45: OpenAI-Compatible Base URL Configuration
*For any* LLM provider set to "openai-compatible", the engine should configure ADK to use the OpenAI-compatible base URL.
**Validates: Requirements 13.2**

### Property 46: LLM API Authentication
*For any* LLM provider requiring authentication, the engine should include the configured API key in requests.
**Validates: Requirements 13.5**

### Property 47: Invalid LLM Configuration Handling
*For any* invalid or missing LLM provider configuration, the engine should log an error and fail to start.
**Validates: Requirements 13.6**

### Property 48: Integration Node Execution
*For any* integration node (workday-fetch, email-send, document-convert-pdf, data-store), the engine should execute the integration using the configured credentials and parameters.
**Validates: Requirements 14.1, 14.2, 14.3, 14.4**

### Property 49: Integration Error Handling
*For any* integration failure due to network or authentication errors, the engine should log the error and halt workflow execution.
**Validates: Requirements 14.5**
