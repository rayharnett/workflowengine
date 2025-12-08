# Implementation Plan

- [x] 1. Update node executors to use ToolContext properly





  - Modify all node executor signatures to use `ToolContext` instead of `context: Any`
  - Replace manual state access with `tool_context.state.get()` and `tool_context.state[key] = value`
  - Update TransformExecutor, ConditionExecutor, LLMPromptExecutor, EmailPollExecutor, EmailSendExecutor
  - Add invocation_id logging to all executors
  - _Requirements: 1.1, 1.2, 12.1_

- [ ]* 1.1 Write property test for ToolContext state usage
  - **Property 1: ToolContext State Usage**
  - **Validates: Requirements 1.1, 1.2**

- [x] 2. Implement artifact operations using context methods





  - Replace direct artifact_service calls with `tool_context.save_artifact()`
  - Replace artifact loading with `tool_context.load_artifact()`
  - Add `tool_context.list_artifacts()` where needed
  - Update EmailSendExecutor for attachment handling
  - Update PDFConvertExecutor for document artifacts
  - _Requirements: 1.3, 1.4, 1.5, 13.1, 13.2, 13.3_

- [ ]* 2.1 Write property test for artifact context methods
  - **Property 2: Artifact Context Methods**
  - **Validates: Requirements 1.3, 1.4, 1.5**

- [x] 3. Implement EventProcessor class





  - Create src/workflow_engine/event_processor.py
  - Implement process_event_stream() method
  - Implement _handle_state_delta() for logging state changes
  - Implement _handle_artifact_delta() for logging artifact changes
  - Implement _handle_agent_transfer() for agent transfer detection
  - Implement _handle_escalate() for loop termination
  - Implement _is_streaming_chunk() for partial event detection
  - Implement _is_final_response() using event.is_final_response()
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 14.1, 14.2, 14.3, 14.4, 14.5_

- [ ]* 3.1 Write property test for event processing completeness
  - **Property 3: Event Processing Completeness**
  - **Validates: Requirements 2.1**

- [ ]* 3.2 Write property test for state delta logging
  - **Property 4: State Delta Logging**
  - **Validates: Requirements 2.2**

- [ ]* 3.3 Write property test for agent transfer handling
  - **Property 6: Agent Transfer Handling**
  - **Validates: Requirements 2.4**

- [x] 4. Implement CallbackManager class





  - Create src/workflow_engine/callback_manager.py
  - Implement before_model_callback() for content filtering
  - Implement after_model_callback() for response sanitization
  - Implement before_tool_callback() for argument validation
  - Implement after_tool_callback() for result post-processing
  - Implement before_agent_callback() for pre-processing
  - Implement after_agent_callback() for post-processing
  - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 7.1, 7.2, 7.3, 7.4, 7.5, 11.1, 11.2, 11.3, 11.4, 11.5_

- [ ]* 4.1 Write property test for before model callback registration
  - **Property 15: Before Model Callback Registration**
  - **Validates: Requirements 6.1**

- [ ]* 4.2 Write property test for content policy validation
  - **Property 16: Content Policy Validation**
  - **Validates: Requirements 6.2**

- [ ]* 4.3 Write property test for tool argument validation
  - **Property 19: Tool Argument Validation**
  - **Validates: Requirements 7.2**

- [x] 5. Implement ContentFilter class





  - Create src/workflow_engine/content_filter.py
  - Implement check_prompt() method for policy validation
  - Implement sanitize_response() method for content cleaning
  - Add configurable policy rules (forbidden keywords, patterns)
  - Add logging for filtering decisions
  - _Requirements: 6.2, 6.3, 17.1, 17.2, 17.3, 17.4, 17.5_

- [ ]* 5.1 Write property test for content filtering execution
  - **Property 33: Content Filtering Execution**
  - **Validates: Requirements 17.1**


- [x] 6. Update AgentFactory to register callbacks




  - Modify src/workflow_engine/agent_factory.py
  - Register before_model_callback when creating agents
  - Register after_model_callback when creating agents
  - Register before_tool_callback when creating agents
  - Register after_tool_callback when creating agents
  - Register before_agent_callback when creating agents
  - Register after_agent_callback when creating agents
  - Pass CallbackManager instance to agent configuration
  - _Requirements: 6.1, 6.4, 7.1, 7.4_


- [x] 7. Implement StreamingManager class




  - Create src/workflow_engine/streaming_manager.py
  - Implement stream_events() method
  - Implement _accumulate_streaming_text() for chunk accumulation
  - Implement _is_streaming_enabled() to check workflow configuration
  - Add callback support for on_chunk events
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 16.1, 16.2, 16.3, 16.4, 16.5_

- [ ]* 7.1 Write property test for streaming event processing
  - **Property 12: Streaming Event Processing**
  - **Validates: Requirements 5.1**

- [ ]* 7.2 Write property test for partial event detection
  - **Property 13: Partial Event Detection**
  - **Validates: Requirements 5.2**


- [x] 8. Update WorkflowDefinition to include configuration




  - Modify src/workflow_engine/workflow_definition.py
  - Add WorkflowConfiguration dataclass
  - Add streaming_enabled field
  - Add content_filtering_enabled field
  - Add memory_enabled field
  - Add authentication_required field
  - Add callback_config field
  - Update WorkflowDefinition to include configuration field
  - _Requirements: 16.1, 17.1, 19.1, 20.1_





- [x] 9. Implement WorkflowAgentFactory class






  - Create src/workflow_engine/workflow_agent_factory.py
  - Implement create_workflow_agent() method
  - Implement _analyze_workflow_structure() for workflow type detection
  - Implement _create_sequential_agent() for linear workflows
  - Implement _create_parallel_agent() for concurrent workflows
  - Implement _create_loop_agent() for iterative workflows
  - Implement _wrap_subworkflow_as_agent_tool() for sub-workflows
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 4.1, 4.2, 4.3, 4.4, 4.5, 15.1, 15.2, 15.3, 15.4, 15.5_

- [ ]* 9.1 Write property test for sequential workflow agent usage
  - **Property 7: Sequential Workflow Agent Usage**
  - **Validates: Requirements 3.1**

- [ ]* 9.2 Write property test for parallel workflow agent usage
  - **Property 8: Parallel Workflow Agent Usage**
  - **Validates: Requirements 3.2**



- [ ]* 9.3 Write property test for loop workflow agent usage
  - **Property 9: Loop Workflow Agent Usage**
  - **Validates: Requirements 3.3**

- [x] 10. Implement MemoryService integration



  - Create src/workflow_engine/memory_service.py
  - Implement WorkflowMemoryService class
  - Implement search_workflow_memory() method
  - Implement store_workflow_result() method
  - Implement get_user_context() method
  - Configure MemoryService in WorkflowEngine
  - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_

- [ ]* 10.1 Write property test for memory service configuration
  - **Property 21: Memory Service Configuration**
  - **Validates: Requirements 8.1**

- [ ]* 10.2 Write property test for memory search usage
  - **Property 22: Memory Search Usage**
  - **Validates: Requirements 8.2**



- [x] 11. Update node executors to use memory search



  - Modify all node executors to check if memory is enabled
  - Add memory search at the beginning of execute() method
  - Include memory results in node input data
  - Handle memory search failures gracefully
  - Log memory search operations
  - _Requirements: 8.2, 8.3, 19.1, 19.2, 19.3, 19.4, 19.5_

- [ ]* 11.1 Write property test for memory search enhancement
  - **Property 35: Memory Search Enhancement**
  - **Validates: Requirements 19.1**

- [x] 12. Implement AuthenticationManager class







  - Create src/workflow_engine/auth_manager.py
  - Implement create_auth_config() method
  - Implement request_credentials() method
  - Implement get_credentials() method
  - Implement cache_credentials() method
  - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5_

- [ ]* 12.1 Write property test for credential request triggering
  - **Property 23: Credential Request Triggering**
  - **Validates: Requirements 9.1**

- [ ]* 12.2 Write property test for credential retrieval
  - **Property 24: Credential Retrieval**
  - **Validates: Requirements 9.3**

- [x] 13. Update node executors to use authentication flows







  - Modify executors that require credentials (EmailPollExecutor, EmailSendExecutor, WorkdayFetchExecutor)
  - Check for cached credentials in tool_context.state
  - Use tool_context.request_credential() when credentials are missing
  - Use tool_context.get_auth_response() to retrieve credentials
  - Cache credentials after successful authentication
  - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 20.1, 20.2, 20.3, 20.4, 20.5_

- [ ]* 13.1 Write property test for authentication flow triggering
  - **Property 36: Authentication Flow Triggering**
  - **Validates: Requirements 20.1**





- [x] 14. Update WorkflowEngine to use EventProcessor








  - Modify src/workflow_engine/workflow_engine.py
  - Create EventProcessor instance
  - Replace direct runner.run_async() usage with EventProcessor.process_event_stream()
  - Handle agent transfer signals from EventProcessor
  - Handle escalate signals from EventProcessor

  - Log all event actions (state_delta, artifact_delta)

  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_


- [x] 15. Update WorkflowEngine to use WorkflowAgentFactory




  - Modify src/workflow_engine/workflow_engine.py
  - Create WorkflowAgentFactory instance
  - Replace AgentFactory.create_agent() with WorkflowAgentFactory.create_workflow_agent()
  - Handle SequentialAgent, ParallelAgent, and LoopAgent types
  - Deprecate FlowController usage
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 15.1, 15.2, 15.3, 15.4, 15.5_


- [x] 16. Update WorkflowEngine to support streaming






  - Modify src/workflow_engine/workflow_engine.py
  - Create StreamingManager instance
  - Check workflow configuration for streaming_enabled
  - Use StreamingManager.stream_events() when streaming is enabled
  - Emit partial responses via callback
  - Buffer complete responses when streaming is disabled
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 16.1, 16.2, 16.3, 16.4, 16.5_



- [x] 17. Update error handling to include invocation_id




  - Modify src/workflow_engine/error_handler.py
  - Add invocation_id parameter to WorkflowExecutionError
  - Update all error logging to include invocation_id
  - Implement CallbackErrorHandler class
  - Add graceful callback error handling
  - _Requirements: 12.1, 12.2, 12.3, 12.4_

- [ ]* 17.1 Write property test for invocation ID logging
  - **Property 28: Invocation ID Logging**
  - **Validates: Requirements 12.1**



- [x] 18. Add configuration for enhanced features






  - Update src/workflow_engine/config.py
  - Add streaming_enabled configuration
  - Add content_filtering_enabled configuration
  - Add memory_enabled configuration
  - Add memory_service_type configuration
  - Add authentication_enabled configuration
  - Update EngineConfig dataclass
  - _Requirements: 16.1, 17.1, 8.1, 9.1_



- [x] 19. Update example workflows with new configuration






  - Modify examples/simple-email-workflow.json
  - Add configuration section with streaming_enabled
  - Add configuration section with content_filtering_enabled
  - Create examples/streaming-workflow.json
  - Create examples/multi-agent-workflow.json
  - Update examples/README.md with new features
  - _Requirements: All_



- [x] 20. Update documentation for enhanced features







  - Update docs/SETUP_GUIDE.md with new configuration options
  - Update docs/ENVIRONMENT_VARIABLES.md with new variables
  - Create docs/ADK_FEATURES.md documenting ADK usage
  - Create docs/STREAMING.md documenting streaming support
  - Create docs/CALLBACKS.md documenting callback system
  - Create docs/MEMORY.md documenting memory integration
  - _Requirements: All_




- [x] 21. Add integration tests for enhanced features






  - Create tests/integration/test_event_processing.py
  - Create tests/integration/test_callbacks.py
  - Create tests/integration/test_streaming.py
  - Create tests/integration/test_workflow_agents.py
  - Create tests/integration/test_memory_integration.py
  - Create tests/integration/test_authentication.py
  - Test end-to-end workflows with all features enabled
  - _Requirements: All_

- [ ] 22. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.
