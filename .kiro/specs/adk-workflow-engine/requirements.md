# Requirements Document

## Introduction

This document specifies the requirements for an LLM-driven deterministic workflow engine built using Google's Agent Development Kit (ADK) for Python. The system will dynamically load workflow definitions from a MongoDB database, instantiate corresponding ADK agents with appropriate callbacks and event handlers, and execute workflows triggered by external events such as email polling. The engine enables automated, multi-step business processes where each workflow node represents a specific operation (integration, transformation, LLM interaction, etc.) that can be orchestrated deterministically.

## Glossary

- **Workflow Engine**: The core Python application that manages the lifecycle of workflows, including loading definitions, creating agents, and orchestrating execution
- **Python ADK**: The Python implementation of Google's Agent Development Kit used to build and execute agents
- **Workflow Definition**: A JSON document stored in MongoDB that describes a workflow's structure, including nodes, edges, properties, and trigger configuration
- **Workflow Node**: A single step or operation within a workflow, such as polling email, transforming data, calling an LLM, or sending notifications
- **ADK Agent**: An agent instance created using Google's Agent Development Kit that executes workflow logic
- **MongoDB Collection**: The database collection named "workflows" that stores workflow definitions
- **Trigger**: An event or condition that initiates workflow execution, such as receiving an email or a scheduled time
- **LLM Provider**: The language model service used for generating content, which can be Google Gemini, OpenAI, or OpenAI-compatible endpoints
- **OpenAI-Compatible Endpoint**: An API endpoint that implements the OpenAI API specification, such as LM Studio or other local model servers
- **Component Type**: The category of operation a node performs (e.g., integration-email-poll, data-transform, llm-prompt)
- **Node Properties**: Configuration parameters specific to each node that define its behavior
- **Edge**: A connection between two nodes that defines the flow of data and control through the workflow
- **Session State**: Runtime data maintained by ADK during workflow execution
- **Callback**: A function executed at specific points in the agent lifecycle (before/after agent, model, or tool execution)
- **Event**: A unit of communication in ADK representing occurrences during agent interaction
- **Tool**: An ADK capability that gives agents abilities beyond conversation, such as calling APIs or executing code
- **Polling Interval**: The frequency at which a trigger checks for new events (e.g., checking email every 60 seconds)

## Requirements

### Requirement 1

**User Story:** As a developer, I want the workflow engine to be implemented in Python using the ADK Python SDK, so that the system can leverage Python's ecosystem and ADK's agent capabilities.

#### Acceptance Criteria

1. THE Workflow Engine SHALL be implemented using Python 3.10 or higher
2. THE Workflow Engine SHALL use the google-adk Python package for agent creation and management
3. THE Workflow Engine SHALL use the pymongo library for MongoDB connectivity
4. THE Workflow Engine SHALL use asyncio for asynchronous operations and concurrent workflow execution
5. THE Workflow Engine SHALL follow Python best practices including type hints and proper error handling

### Requirement 2

**User Story:** As a system administrator, I want the workflow engine to load all active workflows from MongoDB on startup, so that the system can begin processing workflows immediately without manual intervention.

#### Acceptance Criteria

1. WHEN the Workflow Engine starts, THE Workflow Engine SHALL connect to the MongoDB database at the configured connection string
2. WHEN the Workflow Engine connects to MongoDB, THE Workflow Engine SHALL query the workflows collection for all documents where status equals "active"
3. WHEN active workflows are retrieved, THE Workflow Engine SHALL parse each workflow definition into an internal workflow representation
4. IF the MongoDB connection fails, THEN THE Workflow Engine SHALL log the error and retry connection with exponential backoff up to 5 attempts
5. IF a workflow definition contains invalid JSON or missing required fields, THEN THE Workflow Engine SHALL log a warning and skip that workflow

### Requirement 3

**User Story:** As a workflow designer, I want each active workflow to create a corresponding ADK agent with the appropriate configuration, so that workflows can execute their defined logic using the ADK framework.

#### Acceptance Criteria

1. WHEN a workflow definition is loaded, THE Workflow Engine SHALL create an ADK agent instance for that workflow
2. WHEN creating an agent, THE Workflow Engine SHALL set the agent name to match the workflow name from the definition
3. WHEN creating an agent, THE Workflow Engine SHALL configure the agent description using the workflow description field
4. WHEN a workflow contains nodes of type "llm-prompt", THE Workflow Engine SHALL configure the agent with the specified LLM model from node properties
5. WHEN a workflow contains tool-requiring nodes, THE Workflow Engine SHALL register corresponding ADK tools with the agent

### Requirement 4

**User Story:** As a workflow designer, I want workflow nodes to be mapped to ADK tools or callbacks, so that each step in the workflow can be executed by the agent framework.

#### Acceptance Criteria

1. WHEN a workflow node has componentType "integration-email-poll", THE Workflow Engine SHALL create an ADK tool that polls the specified email inbox
2. WHEN a workflow node has componentType "data-transform", THE Workflow Engine SHALL create an ADK tool that executes the JavaScript transformation expression
3. WHEN a workflow node has componentType "llm-prompt", THE Workflow Engine SHALL create an ADK tool that sends prompts to the configured language model
4. WHEN a workflow node has componentType "control-condition", THE Workflow Engine SHALL create an ADK callback that evaluates the condition and controls flow
5. WHEN a workflow node has componentType "integration-email-send", THE Workflow Engine SHALL create an ADK tool that sends emails via SMTP

### Requirement 5

**User Story:** As a workflow designer, I want workflow edges to define data flow between nodes, so that outputs from one node can be used as inputs to subsequent nodes.

#### Acceptance Criteria

1. WHEN an edge connects two nodes, THE Workflow Engine SHALL map the source node output handle to the target node input handle
2. WHEN a node completes execution, THE Workflow Engine SHALL store its output in the ADK session state using the output handle as the key
3. WHEN a node begins execution, THE Workflow Engine SHALL retrieve required inputs from the ADK session state using the input handle as the key
4. WHEN multiple edges connect to a single target node input, THE Workflow Engine SHALL merge the data according to the input type specification
5. IF a required input is missing from session state, THEN THE Workflow Engine SHALL log an error and halt workflow execution

### Requirement 6

**User Story:** As a system administrator, I want workflows with email polling triggers to continuously monitor inboxes, so that workflows can respond to incoming emails automatically.

#### Acceptance Criteria

1. WHEN a workflow contains a node with componentType "integration-email-poll", THE Workflow Engine SHALL start a polling process for that workflow
2. WHEN the polling process runs, THE Workflow Engine SHALL connect to the email server using the configured host, port, username, and password
3. WHEN emails are retrieved, THE Workflow Engine SHALL apply the LLM filter instruction to determine which emails match the workflow criteria
4. WHEN an email matches the filter criteria, THE Workflow Engine SHALL trigger workflow execution with the email data as input
5. WHEN the polling interval elapses, THE Workflow Engine SHALL repeat the email check process

### Requirement 7

**User Story:** As a workflow designer, I want conditional nodes to control workflow branching, so that different execution paths can be taken based on runtime data.

#### Acceptance Criteria

1. WHEN a condition node evaluates its expression, THE Workflow Engine SHALL use the configured operator to compare input values
2. WHEN the condition evaluates to true, THE Workflow Engine SHALL follow edges connected to the "true" output handle
3. WHEN the condition evaluates to false, THE Workflow Engine SHALL follow edges connected to the "false" output handle
4. WHEN the operator is "custom", THE Workflow Engine SHALL evaluate the condition as a JavaScript expression
5. IF condition evaluation fails, THEN THE Workflow Engine SHALL log the error and halt workflow execution

### Requirement 8

**User Story:** As a workflow designer, I want transformation nodes to manipulate data between workflow steps, so that data can be reformatted or extracted as needed.

#### Acceptance Criteria

1. WHEN a transform node executes, THE Workflow Engine SHALL evaluate the transformation expression in a sandboxed JavaScript environment
2. WHEN the transformation type is "javascript", THE Workflow Engine SHALL execute the expression and return the result
3. WHEN the transformation type is "template", THE Workflow Engine SHALL replace template variables with values from the input data
4. WHEN the transformation type is "jsonPath", THE Workflow Engine SHALL extract data using the JSONPath query
5. IF transformation execution fails, THEN THE Workflow Engine SHALL log the error and return the original input data

### Requirement 9

**User Story:** As a workflow designer, I want LLM nodes to generate dynamic content using configurable language model providers, so that workflows can create personalized responses and documents using local or cloud-based models.

#### Acceptance Criteria

1. WHEN an LLM node executes, THE Workflow Engine SHALL construct a prompt using the configured template and input data
2. WHEN the prompt is ready, THE Workflow Engine SHALL send it to the specified language model via ADK
3. WHEN the LLM responds, THE Workflow Engine SHALL extract the generated text from the response
4. WHEN temperature is configured, THE Workflow Engine SHALL pass the temperature parameter to the LLM
5. WHEN maxTokens is configured, THE Workflow Engine SHALL limit the response length to the specified token count
6. WHEN the LLM provider is configured as "openai-compatible", THE Workflow Engine SHALL connect to the specified base URL endpoint
7. WHEN using an OpenAI-compatible endpoint, THE Workflow Engine SHALL support the model name "mistralai/ministral-3-3b" for LM Studio integration

### Requirement 10

**User Story:** As a system administrator, I want the workflow engine to handle errors gracefully, so that individual workflow failures do not crash the entire system.

#### Acceptance Criteria

1. WHEN a node execution fails, THE Workflow Engine SHALL log the error with workflow name, node ID, and error details
2. WHEN a node execution fails, THE Workflow Engine SHALL halt execution of that specific workflow instance
3. WHEN a workflow fails, THE Workflow Engine SHALL continue processing other active workflows
4. WHEN an email polling error occurs, THE Workflow Engine SHALL log the error and retry after the next polling interval
5. WHEN a database connection error occurs, THE Workflow Engine SHALL attempt to reconnect before processing the next workflow event

### Requirement 11

**User Story:** As a workflow designer, I want workflow execution to be deterministic and traceable, so that I can debug issues and understand workflow behavior.

#### Acceptance Criteria

1. WHEN a workflow executes, THE Workflow Engine SHALL log each node execution with timestamp, node ID, and input data
2. WHEN a workflow completes, THE Workflow Engine SHALL log the final output and execution duration
3. WHEN workflow state changes, THE Workflow Engine SHALL persist the state using ADK session management
4. WHEN a workflow uses ADK events, THE Workflow Engine SHALL maintain a complete event history for the session
5. WHEN debugging is enabled, THE Workflow Engine SHALL log detailed information about ADK callbacks and tool executions

### Requirement 12

**User Story:** As a system administrator, I want the workflow engine to support environment variable substitution in node properties and LLM configuration, so that sensitive credentials and endpoint URLs can be managed securely.

#### Acceptance Criteria

1. WHEN a node property value contains the pattern "${VARIABLE_NAME}", THE Workflow Engine SHALL replace it with the corresponding environment variable value
2. WHEN an environment variable is not found, THE Workflow Engine SHALL log a warning and leave the placeholder unchanged
3. WHEN multiple environment variables are present in a single property, THE Workflow Engine SHALL replace all occurrences
4. WHEN environment variables are used for credentials, THE Workflow Engine SHALL not log the actual values in debug output
5. WHEN the workflow definition is loaded, THE Workflow Engine SHALL perform environment variable substitution before creating agents
6. WHEN LLM configuration includes base URL or API keys, THE Workflow Engine SHALL support environment variable substitution for these values

### Requirement 13

**User Story:** As a system administrator, I want to configure the LLM provider globally for the workflow engine, so that all workflows use a consistent language model configuration with support for local and cloud-based providers.

#### Acceptance Criteria

1. WHEN the Workflow Engine starts, THE Workflow Engine SHALL read LLM configuration from environment variables or configuration file
2. WHEN the LLM provider is set to "openai-compatible", THE Workflow Engine SHALL configure ADK to use the OpenAI-compatible base URL
3. WHEN using LM Studio, THE Workflow Engine SHALL default to the base URL "http://localhost:1234/v1"
4. WHEN the model name is specified as "mistralai/ministral-3-3b", THE Workflow Engine SHALL pass this model identifier to the LLM provider
5. WHEN API authentication is required, THE Workflow Engine SHALL include the configured API key in requests to the LLM provider
6. IF the LLM provider configuration is invalid or missing, THEN THE Workflow Engine SHALL log an error and fail to start

### Requirement 14

**User Story:** As a workflow designer, I want integration nodes to connect with external systems, so that workflows can interact with third-party services and APIs.

#### Acceptance Criteria

1. WHEN an integration node of type "integration-workday-fetch" executes, THE Workflow Engine SHALL connect to the Workday API using configured credentials
2. WHEN an integration node of type "integration-email-send" executes, THE Workflow Engine SHALL send emails via the configured SMTP server
3. WHEN an integration node of type "document-convert-pdf" executes, THE Workflow Engine SHALL convert the input document to PDF format
4. WHEN an integration node of type "data-store" executes, THE Workflow Engine SHALL store data to the configured storage system
5. IF an integration fails due to network or authentication errors, THEN THE Workflow Engine SHALL log the error and halt workflow execution
