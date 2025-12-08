# Implementation Plan

- [x] 1. Set up project structure and core configuration





  - Create Python package structure with src/workflow_engine directory
  - Set up requirements.txt with google-adk, pymongo, motor, and other dependencies
  - Create configuration module for environment variables and settings
  - Implement EngineConfig and LLMConfig dataclasses
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

- [ ]* 1.1 Write property test for configuration validation
  - **Property 47: Invalid LLM Configuration Handling**
  - **Validates: Requirements 13.6**

- [x] 2. Implement workflow definition data models





  - Create workflow_definition.py with NodeDefinition, EdgeDefinition, and WorkflowDefinition dataclasses
  - Add validation logic for required fields
  - Implement JSON parsing and serialization methods
  - _Requirements: 2.3_

- [ ]* 2.1 Write property test for workflow parsing
  - **Property 3: Workflow Definition Parsing**
  - **Validates: Requirements 2.3**

- [ ]* 2.2 Write property test for invalid workflow handling
  - **Property 4: Invalid Workflow Handling**
  - **Validates: Requirements 2.5**

- [x] 3. Implement MongoDB workflow loader





  - Create workflow_loader.py with WorkflowLoader class
  - Implement async MongoDB connection with retry logic
  - Implement query for active workflows (status="active")
  - Add environment variable substitution logic
  - Implement workflow change watching (optional for future)
  - _Requirements: 2.1, 2.2, 2.4, 2.5, 12.1, 12.2, 12.3, 12.5, 12.6_

- [ ]* 3.1 Write property test for MongoDB connection retry
  - **Property 1: MongoDB Connection with Retry**
  - **Validates: Requirements 2.1, 2.4**

- [ ]* 3.2 Write property test for active workflow filtering
  - **Property 2: Active Workflow Query Filtering**
  - **Validates: Requirements 2.2**

- [ ]* 3.3 Write property test for environment variable substitution
  - **Property 41: Environment Variable Substitution**
  - **Validates: Requirements 12.1, 12.3, 12.5, 12.6**

- [ ]* 3.4 Write property test for missing environment variable handling
  - **Property 42: Missing Environment Variable Handling**
  - **Validates: Requirements 12.2**

- [x] 4. Implement LLM configuration and factory





  - Create llm_config.py with LLMConfig dataclass
  - Implement LLMFactory to create BaseLlm instances
  - Add support for OpenAI-compatible endpoints
  - Configure default LM Studio base URL (http://localhost:1234/v1)
  - _Requirements: 13.1, 13.2, 13.3, 13.4, 13.5, 13.6_

- [ ]* 4.1 Write property test for OpenAI-compatible provider configuration
  - **Property 45: OpenAI-Compatible Base URL Configuration**
  - **Validates: Requirements 13.2**

- [ ]* 4.2 Write property test for LLM API authentication
  - **Property 46: LLM API Authentication**
  - **Validates: Requirements 13.5**

- [x] 5. Implement base node executor interface





  - Create node_executors/__init__.py
  - Define BaseNodeExecutor abstract base class
  - Define common executor utilities and helpers
  - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_

- [x] 6. Implement data transformation node executor





  - Create node_executors/transform_executor.py
  - Implement JavaScript expression evaluation (using py_mini_racer or similar)
  - Implement template string substitution
  - Implement JSONPath query execution
  - Add sandboxing for JavaScript execution
  - Add error handling with fallback to original input
  - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_

- [ ]* 6.1 Write property test for transform type execution
  - **Property 25: Transform Type Execution**
  - **Validates: Requirements 8.2, 8.3, 8.4**

- [ ]* 6.2 Write property test for transform error recovery
  - **Property 26: Transform Error Recovery**
  - **Validates: Requirements 8.5**

- [ ]* 6.3 Write property test for sandboxed execution
  - **Property 24: Transform Sandboxed Execution**
  - **Validates: Requirements 8.1**

- [x] 7. Implement condition node executor




  - Create node_executors/condition_executor.py
  - Implement operator evaluation (equals, notEquals, greaterThan, lessThan, contains)
  - Implement custom JavaScript expression evaluation
  - Add error handling for failed evaluations
  - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5_

- [ ]* 7.1 Write property test for condition operator application
  - **Property 20: Condition Operator Application**
  - **Validates: Requirements 7.1**

- [ ]* 7.2 Write property test for conditional branching
  - **Property 21: Conditional Branching**
  - **Validates: Requirements 7.2, 7.3**

- [ ]* 7.3 Write property test for custom condition evaluation
  - **Property 22: Custom Condition JavaScript Evaluation**
  - **Validates: Requirements 7.4**

- [x] 8. Implement LLM prompt node executor




  - Create node_executors/llm_prompt_executor.py
  - Implement prompt template construction with input data
  - Implement ADK LLM invocation
  - Add parameter passing (temperature, maxTokens)
  - Extract and return generated text from response
  - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7_

- [ ]* 8.1 Write property test for prompt construction
  - **Property 27: LLM Prompt Construction**
  - **Validates: Requirements 9.1**

- [ ]* 8.2 Write property test for LLM parameter passing
  - **Property 30: LLM Parameter Passing**
  - **Validates: Requirements 9.4, 9.5**

- [ ]* 8.3 Write property test for response extraction
  - **Property 29: LLM Response Extraction**
  - **Validates: Requirements 9.3**

- [x] 9. Implement email polling node executor





  - Create node_executors/email_poll_executor.py
  - Implement IMAP connection and email retrieval
  - Implement LLM-based email filtering
  - Add support for marking emails as read
  - Handle connection errors gracefully
  - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

- [ ]* 9.1 Write property test for email server connection
  - **Property 16: Email Server Connection Parameters**
  - **Validates: Requirements 6.2**

- [ ]* 9.2 Write property test for email LLM filtering
  - **Property 17: Email LLM Filtering**
  - **Validates: Requirements 6.3**

- [x] 10. Implement email send node executor





  - Create node_executors/email_send_executor.py
  - Implement SMTP connection and email sending
  - Support attachments
  - Support reply-to functionality
  - Handle SMTP errors
  - _Requirements: 4.5, 14.2_

- [ ]* 10.1 Write property test for email sending
  - **Property 48: Integration Node Execution** (email-send portion)
  - **Validates: Requirements 14.2**

- [x] 11. Implement integration node executors (stubs for now)





  - Create node_executors/workday_fetch_executor.py (stub)
  - Create node_executors/pdf_convert_executor.py (stub)
  - Create node_executors/data_store_executor.py (stub)
  - Add TODO comments for full implementation
  - _Requirements: 14.1, 14.3, 14.4_

- [x] 12. Implement execution graph and flow controller using ADK




  - Create flow_controller.py with ExecutionGraph class
  - Build graph from edge definitions
  - Implement node ordering and dependency resolution
  - Implement get_next_nodes() for flow control
  - Implement get_start_nodes() to find entry points
  - Create FlowController class for workflow execution orchestration
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

- [ ]* 12.1 Write property test for edge data flow mapping
  - **Property 10: Edge Data Flow Mapping**
  - **Validates: Requirements 5.1**

- [ ]* 12.2 Write property test for node output storage
  - **Property 11: Node Output Storage**
  - **Validates: Requirements 5.2**

- [ ]* 12.3 Write property test for node input retrieval
  - **Property 12: Node Input Retrieval**
  - **Validates: Requirements 5.3**

- [ ]* 12.4 Write property test for multiple edge merging
  - **Property 13: Multiple Edge Data Merging**
  - **Validates: Requirements 5.4**

- [x] 13. Implement agent factory using ADK





  - Create agent_factory.py with AgentFactory class
  - Implement agent creation from workflow definition
  - Map workflow name and description to agent metadata
  - Register tools for each node type
  - Configure callbacks for flow control
  - Set up LLM model configuration
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 4.1, 4.2, 4.3, 4.4, 4.5_

- [ ]* 13.1 Write property test for agent creation
  - **Property 5: Agent Creation from Workflow**
  - **Validates: Requirements 3.1**

- [ ]* 13.2 Write property test for agent metadata mapping
  - **Property 6: Agent Metadata Mapping**
  - **Validates: Requirements 3.2, 3.3**

- [ ]* 13.3 Write property test for LLM model configuration
  - **Property 7: LLM Model Configuration**
  - **Validates: Requirements 3.4**

- [ ]* 13.4 Write property test for tool registration
  - **Property 8: Tool Registration**
  - **Validates: Requirements 3.5**

- [ ]* 13.5 Write property test for node type to executor mapping
  - **Property 9: Node Type to Executor Mapping**
  - **Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5**

- [x] 14. Implement trigger manager





  - Create trigger_manager.py with TriggerManager class
  - Implement EmailPollTrigger class
  - Add trigger registration and lifecycle management
  - Implement polling loop with configurable intervals
  - Handle trigger errors and retries
  - _Requirements: 6.1, 6.5, 10.4_

- [ ]* 14.1 Write property test for polling trigger activation
  - **Property 15: Email Polling Trigger Activation**
  - **Validates: Requirements 6.1**

- [ ]* 14.2 Write property test for polling interval repetition
  - **Property 19: Polling Interval Repetition**
  - **Validates: Requirements 6.5**

- [ ]* 14.3 Write property test for polling error retry
  - **Property 34: Polling Error Retry**
  - **Validates: Requirements 10.4**

- [x] 15. Implement error handling and logging




  - Create error_handler.py with WorkflowExecutionError exception
  - Implement structured logging with JSON formatting
  - Add error context tracking (workflow ID, node ID, etc.)
  - Implement credential masking in logs
  - Add debug logging for callbacks and tools
  - _Requirements: 10.1, 10.2, 10.3, 10.5, 11.1, 11.2, 11.5, 12.4_

- [ ]* 15.1 Write property test for node failure logging
  - **Property 32: Node Failure Error Logging**
  - **Validates: Requirements 10.1**

- [ ]* 15.2 Write property test for workflow isolation
  - **Property 33: Workflow Instance Isolation**
  - **Validates: Requirements 10.2, 10.3**

- [ ]* 15.3 Write property test for credential logging protection
  - **Property 43: Credential Logging Protection**
  - **Validates: Requirements 12.4**

- [ ]* 15.4 Write property test for node execution logging
  - **Property 36: Node Execution Logging**
  - **Validates: Requirements 11.1**

- [ ]* 15.5 Write property test for workflow completion logging
  - **Property 37: Workflow Completion Logging**
  - **Validates: Requirements 11.2**

- [x] 16. Implement main workflow engine





  - Create workflow_engine.py with WorkflowEngine class
  - Implement startup sequence (connect to MongoDB, load workflows, create agents)
  - Implement workflow execution coordination
  - Add graceful shutdown handling
  - Implement workflow reload functionality
  - Set up ADK session service and artifact service
  - _Requirements: 2.1, 2.2, 3.1, 11.3, 11.4, 13.1_

- [ ]* 16.1 Write property test for LLM configuration loading
  - **Property 44: LLM Configuration Loading**
  - **Validates: Requirements 13.1**

- [ ]* 16.2 Write property test for state persistence
  - **Property 38: State Persistence**
  - **Validates: Requirements 11.3**

- [ ]* 16.3 Write property test for event history maintenance
  - **Property 39: Event History Maintenance**
  - **Validates: Requirements 11.4**

- [x] 17. Create main entry point and CLI





  - Create __main__.py for module execution
  - Add command-line argument parsing
  - Implement configuration loading from environment and files
  - Add signal handlers for graceful shutdown
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

- [ ] 18. Add integration tests for complete workflows
  - Create tests/integration/ directory
  - Write test for simple linear workflow (email → transform → LLM → email send)
  - Write test for workflow with conditional branching
  - Write test for workflow with multiple parallel paths
  - Set up test MongoDB instance and test data
  - Mock external integrations (email servers, APIs)
  - _Requirements: All_

- [x] 19. Create example workflows and documentation




  - Create examples/ directory with sample workflow JSON files
  - Write README.md with setup instructions
  - Document environment variables and configuration
  - Add example .env file
  - Create docker-compose.yml for local development (MongoDB + LM Studio)
  - _Requirements: All_

- [ ] 20. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.
