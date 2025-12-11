"""Tests for node executor base classes and utilities."""

import pytest
from typing import Any, Dict
from src.workflow_engine.node_executors import (
    BaseNodeExecutor,
    NodeExecutionError,
    merge_inputs,
    extract_output_handle_data,
    store_output_handle_data,
)


# Concrete implementation for testing
class TestNodeExecutor(BaseNodeExecutor):
    """Test implementation of BaseNodeExecutor."""
    
    async def execute(
        self,
        context: Any,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Simple test execution that echoes inputs."""
        self._log_execution_start(inputs, properties)
        
        # Simple logic: return inputs as outputs
        outputs = {"output": inputs}
        
        self._log_execution_complete(outputs)
        return outputs


class FailingNodeExecutor(BaseNodeExecutor):
    """Test implementation that always fails."""
    
    async def execute(
        self,
        context: Any,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execution that raises an error."""
        self._log_execution_start(inputs, properties)
        error = ValueError("Test error")
        self._log_execution_error(error)
        raise NodeExecutionError(self.node_id, "Test failure", error)


def test_base_node_executor_initialization():
    """Test BaseNodeExecutor initialization."""
    executor = TestNodeExecutor("test-node-1", "test-component")
    
    assert executor.node_id == "test-node-1"
    assert executor.component_type == "test-component"
    assert executor.logger is not None


@pytest.mark.asyncio
async def test_base_node_executor_execute():
    """Test basic execution of a node executor."""
    executor = TestNodeExecutor("test-node-1", "test-component")
    
    inputs = {"input1": "value1", "input2": 42}
    properties = {"prop1": "config1"}
    
    result = await executor.execute(None, inputs, properties)
    
    assert "output" in result
    assert result["output"] == inputs


def test_sanitize_properties_with_sensitive_data():
    """Test that sensitive properties are redacted in logs."""
    executor = TestNodeExecutor("test-node-1", "test-component")
    
    properties = {
        "username": "user123",
        "password": "secret123",
        "api_key": "key123",
        "apiKey": "key456",
        "normal_field": "visible",
        "nested": {
            "token": "token123",
            "data": "visible"
        }
    }
    
    sanitized = executor._sanitize_properties(properties)
    
    assert sanitized["username"] == "user123"
    assert sanitized["password"] == "***REDACTED***"
    assert sanitized["api_key"] == "***REDACTED***"
    assert sanitized["apiKey"] == "***REDACTED***"
    assert sanitized["normal_field"] == "visible"
    assert sanitized["nested"]["token"] == "***REDACTED***"
    assert sanitized["nested"]["data"] == "visible"


def test_get_input_with_default():
    """Test getting input with default value."""
    executor = TestNodeExecutor("test-node-1", "test-component")
    
    inputs = {"key1": "value1"}
    
    # Existing key
    assert executor._get_input(inputs, "key1") == "value1"
    
    # Missing key with default
    assert executor._get_input(inputs, "key2", default="default") == "default"
    
    # Missing key without default
    assert executor._get_input(inputs, "key3") is None


def test_get_input_required():
    """Test getting required input raises error when missing."""
    executor = TestNodeExecutor("test-node-1", "test-component")
    
    inputs = {"key1": "value1"}
    
    # Existing required key
    assert executor._get_input(inputs, "key1", required=True) == "value1"
    
    # Missing required key
    with pytest.raises(NodeExecutionError, match="Required input 'key2' is missing"):
        executor._get_input(inputs, "key2", required=True)


def test_get_property_with_default():
    """Test getting property with default value."""
    executor = TestNodeExecutor("test-node-1", "test-component")
    
    properties = {"prop1": "value1"}
    
    # Existing property
    assert executor._get_property(properties, "prop1") == "value1"
    
    # Missing property with default
    assert executor._get_property(properties, "prop2", default="default") == "default"
    
    # Missing property without default
    assert executor._get_property(properties, "prop3") is None


def test_get_property_required():
    """Test getting required property raises error when missing."""
    executor = TestNodeExecutor("test-node-1", "test-component")
    
    properties = {"prop1": "value1"}
    
    # Existing required property
    assert executor._get_property(properties, "prop1", required=True) == "value1"
    
    # Missing required property
    with pytest.raises(NodeExecutionError, match="Required property 'prop2' is missing"):
        executor._get_property(properties, "prop2", required=True)


def test_node_execution_error():
    """Test NodeExecutionError creation and message."""
    error = NodeExecutionError("node-123", "Something went wrong")
    
    assert error.node_id == "node-123"
    assert error.message == "Something went wrong"
    assert error.cause is None
    assert "node-123" in str(error)
    assert "Something went wrong" in str(error)


def test_node_execution_error_with_cause():
    """Test NodeExecutionError with underlying cause."""
    cause = ValueError("Original error")
    error = NodeExecutionError("node-123", "Execution failed", cause)
    
    assert error.node_id == "node-123"
    assert error.message == "Execution failed"
    assert error.cause == cause
    assert "caused by" in str(error)


@pytest.mark.asyncio
async def test_failing_node_executor():
    """Test that failing executor raises NodeExecutionError."""
    executor = FailingNodeExecutor("test-node-1", "test-component")
    
    with pytest.raises(NodeExecutionError, match="Test failure"):
        await executor.execute(None, {}, {})


def test_merge_inputs_last_strategy():
    """Test merging inputs with 'last' strategy."""
    inputs = {"input1": "value1", "input2": "value2", "input3": "value3"}
    
    result = merge_inputs(inputs, "last")
    assert result == "value3"


def test_merge_inputs_first_strategy():
    """Test merging inputs with 'first' strategy."""
    inputs = {"input1": "value1", "input2": "value2", "input3": "value3"}
    
    result = merge_inputs(inputs, "first")
    assert result == "value1"


def test_merge_inputs_array_strategy():
    """Test merging inputs with 'array' strategy."""
    inputs = {"input1": "value1", "input2": "value2", "input3": "value3"}
    
    result = merge_inputs(inputs, "array")
    assert result == ["value1", "value2", "value3"]


def test_merge_inputs_merge_strategy():
    """Test merging inputs with 'merge' strategy for dictionaries."""
    inputs = {
        "input1": {"key1": "value1"},
        "input2": {"key2": "value2"},
        "input3": {"key3": "value3"}
    }
    
    result = merge_inputs(inputs, "merge")
    assert result == {"key1": "value1", "key2": "value2", "key3": "value3"}


def test_merge_inputs_merge_strategy_with_overlap():
    """Test merging inputs with 'merge' strategy handles overlapping keys."""
    inputs = {
        "input1": {"key1": "value1", "shared": "first"},
        "input2": {"key2": "value2", "shared": "second"}
    }
    
    result = merge_inputs(inputs, "merge")
    assert result == {"key1": "value1", "key2": "value2", "shared": "second"}


def test_merge_inputs_merge_strategy_fails_with_non_dicts():
    """Test merging inputs with 'merge' strategy fails for non-dictionaries."""
    inputs = {"input1": "value1", "input2": "value2"}
    
    with pytest.raises(ValueError, match="Cannot merge non-dictionary values"):
        merge_inputs(inputs, "merge")


def test_merge_inputs_invalid_strategy():
    """Test merging inputs with invalid strategy raises error."""
    inputs = {"input1": "value1"}
    
    with pytest.raises(ValueError, match="Unknown merge strategy"):
        merge_inputs(inputs, "invalid")


def test_merge_inputs_empty():
    """Test merging empty inputs returns None."""
    result = merge_inputs({})
    assert result is None


def test_extract_output_handle_data():
    """Test extracting data from session state."""
    session_state = {
        "node1.output1": "data1",
        "node2.output2": "data2",
        "other_key": "other_value"
    }
    
    result = extract_output_handle_data(session_state, "node1", "output1")
    assert result == "data1"
    
    result = extract_output_handle_data(session_state, "node2", "output2")
    assert result == "data2"
    
    result = extract_output_handle_data(session_state, "node3", "output3")
    assert result is None


def test_store_output_handle_data():
    """Test storing data in session state."""
    session_state = {}
    
    store_output_handle_data(session_state, "node1", "output1", "data1")
    assert session_state["node1.output1"] == "data1"
    
    store_output_handle_data(session_state, "node2", "output2", {"key": "value"})
    assert session_state["node2.output2"] == {"key": "value"}
    
    # Verify both are stored
    assert len(session_state) == 2



# TransformExecutor Tests

from src.workflow_engine.node_executors.transform_executor import TransformExecutor


@pytest.mark.asyncio
async def test_transform_executor_javascript_simple():
    """Test JavaScript transformation with simple expression."""
    executor = TransformExecutor("transform-1", "data-transform")
    
    inputs = {"input": {"value": 10}}
    properties = {
        "transformType": "javascript",
        "expression": "input.value * 2"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == 20


@pytest.mark.asyncio
async def test_transform_executor_javascript_complex():
    """Test JavaScript transformation with complex logic."""
    executor = TransformExecutor("transform-1", "data-transform")
    
    inputs = {"input": {"numbers": [1, 2, 3, 4, 5]}}
    properties = {
        "transformType": "javascript",
        "expression": "input.numbers.reduce((sum, n) => sum + n, 0)"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == 15


@pytest.mark.asyncio
async def test_transform_executor_javascript_object_creation():
    """Test JavaScript transformation that creates new objects."""
    executor = TransformExecutor("transform-1", "data-transform")
    
    inputs = {"input": {"firstName": "John", "lastName": "Doe"}}
    properties = {
        "transformType": "javascript",
        "expression": "({fullName: input.firstName + ' ' + input.lastName})"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"]["fullName"] == "John Doe"


@pytest.mark.asyncio
async def test_transform_executor_template_simple():
    """Test template transformation with simple variables."""
    executor = TransformExecutor("transform-1", "data-transform")
    
    inputs = {"input": {"name": "Alice", "age": 30}}
    properties = {
        "transformType": "template",
        "expression": "Hello, ${name}! You are ${age} years old."
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == "Hello, Alice! You are 30 years old."


@pytest.mark.asyncio
async def test_transform_executor_template_nested():
    """Test template transformation with nested paths."""
    executor = TransformExecutor("transform-1", "data-transform")
    
    inputs = {"input": {"user": {"profile": {"name": "Bob", "city": "NYC"}}}}
    properties = {
        "transformType": "template",
        "expression": "${user.profile.name} lives in ${user.profile.city}"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == "Bob lives in NYC"


@pytest.mark.asyncio
async def test_transform_executor_template_missing_variable():
    """Test template transformation with missing variable."""
    executor = TransformExecutor("transform-1", "data-transform")
    
    inputs = {"input": {"name": "Charlie"}}
    properties = {
        "transformType": "template",
        "expression": "Hello, ${name}! Your email is ${email}."
    }
    
    result = await executor.execute(None, inputs, properties)
    
    # Missing variable should remain as placeholder
    assert result["output"] == "Hello, Charlie! Your email is ${email}."


@pytest.mark.asyncio
async def test_transform_executor_jsonpath_simple():
    """Test JSONPath transformation with simple query."""
    executor = TransformExecutor("transform-1", "data-transform")
    
    inputs = {"input": {"users": [{"name": "Alice"}, {"name": "Bob"}]}}
    properties = {
        "transformType": "jsonPath",
        "expression": "$.users[0].name"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == "Alice"


@pytest.mark.asyncio
async def test_transform_executor_jsonpath_multiple_matches():
    """Test JSONPath transformation returning multiple matches."""
    executor = TransformExecutor("transform-1", "data-transform")
    
    inputs = {"input": {"users": [{"name": "Alice"}, {"name": "Bob"}, {"name": "Charlie"}]}}
    properties = {
        "transformType": "jsonPath",
        "expression": "$.users[*].name"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == ["Alice", "Bob", "Charlie"]


@pytest.mark.asyncio
async def test_transform_executor_jsonpath_no_match():
    """Test JSONPath transformation with no matches."""
    executor = TransformExecutor("transform-1", "data-transform")
    
    inputs = {"input": {"users": []}}
    properties = {
        "transformType": "jsonPath",
        "expression": "$.users[*].name"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] is None


@pytest.mark.asyncio
async def test_transform_executor_error_returns_original():
    """Test that transformation errors return original input."""
    executor = TransformExecutor("transform-1", "data-transform")
    
    inputs = {"input": {"value": 42}}
    properties = {
        "transformType": "javascript",
        "expression": "this.will.cause.an.error()"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    # Should return original input on error
    assert result["output"] == {"value": 42}


@pytest.mark.asyncio
async def test_transform_executor_invalid_type():
    """Test that invalid transformation type returns original input."""
    executor = TransformExecutor("transform-1", "data-transform")
    
    inputs = {"input": {"value": 42}}
    properties = {
        "transformType": "invalid_type",
        "expression": "something"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    # Should return original input on error
    assert result["output"] == {"value": 42}


@pytest.mark.asyncio
async def test_transform_executor_missing_required_property():
    """Test that missing required property raises error but returns original input."""
    executor = TransformExecutor("transform-1", "data-transform")
    
    inputs = {"input": {"value": 42}}
    properties = {
        "transformType": "javascript"
        # Missing "expression" property
    }
    
    # Should handle the error and return original input
    result = await executor.execute(None, inputs, properties)
    assert result["output"] == {"value": 42}


# ConditionExecutor Tests

from src.workflow_engine.node_executors.condition_executor import ConditionExecutor


@pytest.mark.asyncio
async def test_condition_executor_equals_true():
    """Test condition executor with equals operator returning true."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": "test_value"}
    properties = {
        "operator": "equals",
        "value": "test_value"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "true" in result
    assert result["true"] == "test_value"
    assert "false" not in result


@pytest.mark.asyncio
async def test_condition_executor_equals_false():
    """Test condition executor with equals operator returning false."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": "test_value"}
    properties = {
        "operator": "equals",
        "value": "different_value"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "false" in result
    assert result["false"] == "test_value"
    assert "true" not in result


@pytest.mark.asyncio
async def test_condition_executor_not_equals():
    """Test condition executor with notEquals operator."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": "value1"}
    properties = {
        "operator": "notEquals",
        "value": "value2"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "true" in result
    assert result["true"] == "value1"


@pytest.mark.asyncio
async def test_condition_executor_greater_than_numeric():
    """Test condition executor with greaterThan operator for numbers."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": 100}
    properties = {
        "operator": "greaterThan",
        "value": 50
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "true" in result
    assert result["true"] == 100


@pytest.mark.asyncio
async def test_condition_executor_greater_than_false():
    """Test condition executor with greaterThan operator returning false."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": 30}
    properties = {
        "operator": "greaterThan",
        "value": 50
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "false" in result
    assert result["false"] == 30


@pytest.mark.asyncio
async def test_condition_executor_less_than_numeric():
    """Test condition executor with lessThan operator for numbers."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": 25}
    properties = {
        "operator": "lessThan",
        "value": 50
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "true" in result
    assert result["true"] == 25


@pytest.mark.asyncio
async def test_condition_executor_less_than_string():
    """Test condition executor with lessThan operator for strings."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": "apple"}
    properties = {
        "operator": "lessThan",
        "value": "banana"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "true" in result
    assert result["true"] == "apple"


@pytest.mark.asyncio
async def test_condition_executor_contains_string():
    """Test condition executor with contains operator for strings."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": "hello world"}
    properties = {
        "operator": "contains",
        "value": "world"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "true" in result
    assert result["true"] == "hello world"


@pytest.mark.asyncio
async def test_condition_executor_contains_list():
    """Test condition executor with contains operator for lists."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": [1, 2, 3, 4, 5]}
    properties = {
        "operator": "contains",
        "value": 3
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "true" in result
    assert result["true"] == [1, 2, 3, 4, 5]


@pytest.mark.asyncio
async def test_condition_executor_contains_dict():
    """Test condition executor with contains operator for dictionaries."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": {"key1": "value1", "key2": "value2"}}
    properties = {
        "operator": "contains",
        "value": "value1"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "true" in result


@pytest.mark.asyncio
async def test_condition_executor_contains_false():
    """Test condition executor with contains operator returning false."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": "hello world"}
    properties = {
        "operator": "contains",
        "value": "goodbye"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "false" in result


@pytest.mark.asyncio
async def test_condition_executor_custom_expression_simple():
    """Test condition executor with custom JavaScript expression."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": {"age": 25}}
    properties = {
        "operator": "custom",
        "expression": "input.age >= 18"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "true" in result
    assert result["true"] == {"age": 25}


@pytest.mark.asyncio
async def test_condition_executor_custom_expression_complex():
    """Test condition executor with complex JavaScript expression."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": {"score": 85, "passed": True}}
    properties = {
        "operator": "custom",
        "expression": "input.score > 80 && input.passed"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "true" in result


@pytest.mark.asyncio
async def test_condition_executor_custom_expression_false():
    """Test condition executor with custom expression returning false."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": {"count": 5}}
    properties = {
        "operator": "custom",
        "expression": "input.count > 10"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert "false" in result


@pytest.mark.asyncio
async def test_condition_executor_invalid_operator():
    """Test condition executor with invalid operator raises error."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": "test"}
    properties = {
        "operator": "invalid_operator",
        "value": "test"
    }
    
    with pytest.raises(NodeExecutionError, match="Condition evaluation failed"):
        await executor.execute(None, inputs, properties)


@pytest.mark.asyncio
async def test_condition_executor_missing_required_property():
    """Test condition executor with missing required property raises error."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": "test"}
    properties = {
        # Missing "operator" property
        "value": "test"
    }
    
    with pytest.raises(NodeExecutionError, match="Condition evaluation failed"):
        await executor.execute(None, inputs, properties)


@pytest.mark.asyncio
async def test_condition_executor_custom_missing_expression():
    """Test condition executor with custom operator but missing expression."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": "test"}
    properties = {
        "operator": "custom"
        # Missing "expression" property
    }
    
    with pytest.raises(NodeExecutionError, match="Condition evaluation failed"):
        await executor.execute(None, inputs, properties)


@pytest.mark.asyncio
async def test_condition_executor_custom_expression_error():
    """Test condition executor with invalid JavaScript expression raises error."""
    executor = ConditionExecutor("condition-1")
    
    inputs = {"input": {"value": 10}}
    properties = {
        "operator": "custom",
        "expression": "this.will.cause.an.error()"
    }
    
    with pytest.raises(NodeExecutionError, match="Condition evaluation failed"):
        await executor.execute(None, inputs, properties)


# LLMPromptExecutor Tests

from src.workflow_engine.node_executors.llm_prompt_executor import LLMPromptExecutor


class MockLLM:
    """Mock LLM for testing."""
    
    def __init__(self, response_text="Generated response"):
        self.response_text = response_text
        self.last_prompt = None
        self.last_params = None
    
    async def generate_text(self, prompt, **kwargs):
        """Mock generate_text method."""
        self.last_prompt = prompt
        self.last_params = kwargs
        return self.response_text


class MockContext:
    """Mock ADK context for testing."""
    
    def __init__(self, llm=None):
        self.agent = MockAgent(llm)


class MockAgent:
    """Mock ADK agent for testing."""
    
    def __init__(self, llm=None):
        self.llm = llm


@pytest.mark.asyncio
async def test_llm_prompt_executor_simple_prompt():
    """Test LLM prompt executor with simple prompt template."""
    mock_llm = MockLLM("Hello, Alice!")
    executor = LLMPromptExecutor("llm-1", llm_instance=mock_llm)
    
    inputs = {"input": {"name": "Alice"}}
    properties = {
        "promptTemplate": "Say hello to ${input.name}"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == "Hello, Alice!"
    assert mock_llm.last_prompt == "Say hello to Alice"


@pytest.mark.asyncio
async def test_llm_prompt_executor_complex_template():
    """Test LLM prompt executor with complex template."""
    mock_llm = MockLLM("Email drafted successfully")
    executor = LLMPromptExecutor("llm-1", llm_instance=mock_llm)
    
    inputs = {
        "input": {
            "recipient": "john@example.com",
            "subject": "Meeting Request",
            "context": "quarterly review"
        }
    }
    properties = {
        "promptTemplate": "Draft an email to ${input.recipient} with subject '${input.subject}' about ${input.context}"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == "Email drafted successfully"
    assert "john@example.com" in mock_llm.last_prompt
    assert "Meeting Request" in mock_llm.last_prompt
    assert "quarterly review" in mock_llm.last_prompt


@pytest.mark.asyncio
async def test_llm_prompt_executor_with_temperature():
    """Test LLM prompt executor passes temperature parameter."""
    mock_llm = MockLLM("Creative response")
    executor = LLMPromptExecutor("llm-1", llm_instance=mock_llm)
    
    inputs = {"input": {"topic": "AI"}}
    properties = {
        "promptTemplate": "Write about ${input.topic}",
        "temperature": 0.9
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == "Creative response"
    assert mock_llm.last_params.get("temperature") == 0.9


@pytest.mark.asyncio
async def test_llm_prompt_executor_with_max_tokens():
    """Test LLM prompt executor passes maxTokens parameter."""
    mock_llm = MockLLM("Short response")
    executor = LLMPromptExecutor("llm-1", llm_instance=mock_llm)
    
    inputs = {"input": {"query": "What is AI?"}}
    properties = {
        "promptTemplate": "${input.query}",
        "maxTokens": 100
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == "Short response"
    assert mock_llm.last_params.get("max_tokens") == 100


@pytest.mark.asyncio
async def test_llm_prompt_executor_with_both_parameters():
    """Test LLM prompt executor passes both temperature and maxTokens."""
    mock_llm = MockLLM("Controlled response")
    executor = LLMPromptExecutor("llm-1", llm_instance=mock_llm)
    
    inputs = {"input": {"text": "Hello"}}
    properties = {
        "promptTemplate": "Respond to: ${input.text}",
        "temperature": 0.5,
        "maxTokens": 50
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == "Controlled response"
    assert mock_llm.last_params.get("temperature") == 0.5
    assert mock_llm.last_params.get("max_tokens") == 50


@pytest.mark.asyncio
async def test_llm_prompt_executor_missing_variable():
    """Test LLM prompt executor with missing variable in template."""
    mock_llm = MockLLM("Response")
    executor = LLMPromptExecutor("llm-1", llm_instance=mock_llm)
    
    inputs = {"input": {"name": "Bob"}}
    properties = {
        "promptTemplate": "Hello ${input.name}, your email is ${input.email}"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    # Missing variable should remain as placeholder
    assert "Bob" in mock_llm.last_prompt
    assert "${input.email}" in mock_llm.last_prompt


@pytest.mark.asyncio
async def test_llm_prompt_executor_nested_data():
    """Test LLM prompt executor with deeply nested input data."""
    mock_llm = MockLLM("Nested response")
    executor = LLMPromptExecutor("llm-1", llm_instance=mock_llm)
    
    inputs = {
        "input": {
            "user": {
                "profile": {
                    "name": "Charlie",
                    "location": "NYC"
                }
            }
        }
    }
    properties = {
        "promptTemplate": "User ${input.user.profile.name} from ${input.user.profile.location}"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == "Nested response"
    assert "Charlie" in mock_llm.last_prompt
    assert "NYC" in mock_llm.last_prompt


@pytest.mark.asyncio
async def test_llm_prompt_executor_from_context():
    """Test LLM prompt executor gets LLM from context."""
    mock_llm = MockLLM("Context response")
    context = MockContext(llm=mock_llm)
    executor = LLMPromptExecutor("llm-1")  # No llm_instance provided
    
    inputs = {"input": {"text": "test"}}
    properties = {
        "promptTemplate": "${input.text}"
    }
    
    result = await executor.execute(context, inputs, properties)
    
    assert result["output"] == "Context response"


@pytest.mark.asyncio
async def test_llm_prompt_executor_missing_prompt_template():
    """Test LLM prompt executor with missing promptTemplate raises error."""
    mock_llm = MockLLM("Response")
    executor = LLMPromptExecutor("llm-1", llm_instance=mock_llm)
    
    inputs = {"input": {"text": "test"}}
    properties = {}  # Missing promptTemplate
    
    with pytest.raises(NodeExecutionError, match="LLM prompt execution failed"):
        await executor.execute(None, inputs, properties)


@pytest.mark.asyncio
async def test_llm_prompt_executor_no_llm_available():
    """Test LLM prompt executor with no LLM available raises error."""
    executor = LLMPromptExecutor("llm-1")  # No llm_instance
    
    inputs = {"input": {"text": "test"}}
    properties = {
        "promptTemplate": "${input.text}"
    }
    
    with pytest.raises(NodeExecutionError, match="No LLM instance available"):
        await executor.execute(None, inputs, properties)


@pytest.mark.asyncio
async def test_llm_prompt_executor_extract_text_from_dict():
    """Test extracting text from dictionary response."""
    mock_llm = MockLLM({"text": "Response from dict"})
    executor = LLMPromptExecutor("llm-1", llm_instance=mock_llm)
    
    inputs = {"input": {"query": "test"}}
    properties = {
        "promptTemplate": "${input.query}"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == "Response from dict"


@pytest.mark.asyncio
async def test_llm_prompt_executor_extract_text_from_object():
    """Test extracting text from object with text attribute."""
    class MockResponse:
        def __init__(self):
            self.text = "Response from object"
    
    mock_llm = MockLLM(MockResponse())
    executor = LLMPromptExecutor("llm-1", llm_instance=mock_llm)
    
    inputs = {"input": {"query": "test"}}
    properties = {
        "promptTemplate": "${input.query}"
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == "Response from object"


@pytest.mark.asyncio
async def test_llm_prompt_executor_multiple_variables():
    """Test LLM prompt executor with multiple variables in template."""
    mock_llm = MockLLM("Multi-var response")
    executor = LLMPromptExecutor("llm-1", llm_instance=mock_llm)
    
    inputs = {
        "input": {
            "sender": "Alice",
            "recipient": "Bob",
            "topic": "Project Update"
        }
    }
    properties = {
        "promptTemplate": "From: ${input.sender}\nTo: ${input.recipient}\nSubject: ${input.topic}\n\nPlease draft this email."
    }
    
    result = await executor.execute(None, inputs, properties)
    
    assert result["output"] == "Multi-var response"
    assert "Alice" in mock_llm.last_prompt
    assert "Bob" in mock_llm.last_prompt
    assert "Project Update" in mock_llm.last_prompt


# EmailPollExecutor Tests

from src.workflow_engine.node_executors.email_poll_executor import EmailPollExecutor
from unittest.mock import AsyncMock, MagicMock, patch
from contextlib import contextmanager
import email as email_module


class MockIMAPResponse:
    """Mock IMAP response."""
    
    def __init__(self, result='OK', lines=None):
        self.result = result
        self.lines = lines or []


class MockIMAPClient:
    """Mock IMAP client for testing."""
    
    def __init__(self, emails=None):
        self.emails = emails or []
        self.connected = False
        self.logged_in = False
        self.selected_folder = None
        self.marked_as_read = []
    
    async def wait_hello_from_server(self):
        """Mock wait for server hello."""
        self.connected = True
    
    async def login(self, username, password):
        """Mock login."""
        self.logged_in = True
        return MockIMAPResponse('OK', [b'LOGIN completed'])
    
    async def select(self, folder):
        """Mock folder selection."""
        self.selected_folder = folder
        return MockIMAPResponse('OK', [b'SELECT completed'])
    
    async def search(self, criteria):
        """Mock email search."""
        if not self.emails:
            return MockIMAPResponse('OK', [b''])
        
        # Return email IDs
        email_ids = ' '.join(str(i+1) for i in range(len(self.emails)))
        return MockIMAPResponse('OK', [email_ids.encode('utf-8')])
    
    async def fetch(self, email_id, parts):
        """Mock email fetch."""
        idx = int(email_id) - 1
        if idx < 0 or idx >= len(self.emails):
            return MockIMAPResponse('NO', [])
        
        email_content = self.emails[idx]
        size = len(email_content)
        return MockIMAPResponse('OK', [
            f'{email_id} (RFC822 {{{size}}})'.encode('utf-8'),
            email_content,
            b')'
        ])
    
    async def store(self, email_id, command, flags):
        """Mock store (mark as read)."""
        self.marked_as_read.append(email_id)
        return MockIMAPResponse('OK', [])
    
    async def logout(self):
        """Mock logout."""
        self.connected = False
        self.logged_in = False
        return MockIMAPResponse('OK', [])


def create_test_email(subject="Test Subject", from_addr="sender@example.com", 
                      to_addr="recipient@example.com", body="Test body"):
    """Create a test email message."""
    msg = email_module.message.EmailMessage()
    msg['Subject'] = subject
    msg['From'] = from_addr
    msg['To'] = to_addr
    msg['Date'] = 'Mon, 8 Dec 2025 10:00:00 +0000'
    msg.set_content(body)
    return msg.as_bytes()


@contextmanager
def mock_imap_client(mock_client):
    """Context manager to mock aioimaplib."""
    mock_aioimaplib = MagicMock()
    mock_aioimaplib.IMAP4_SSL = MagicMock(return_value=mock_client)
    with patch('src.workflow_engine.node_executors.email_poll_executor.aioimaplib', mock_aioimaplib):
        yield


@pytest.mark.asyncio
async def test_email_poll_executor_basic():
    """Test basic email polling functionality."""
    # Create test emails
    email1 = create_test_email(
        subject="Important Email",
        from_addr="boss@company.com",
        body="This is an important message"
    )
    
    mock_imap = MockIMAPClient(emails=[email1])
    
    with mock_imap_client(mock_imap):
        executor = EmailPollExecutor("email-poll-1")
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "password123",
            "folder": "INBOX"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["totalRetrieved"] == 1
        assert result["totalMatched"] == 1
        assert result["selectedEmail"] is not None
        assert result["selectedEmail"]["subject"] == "Important Email"
        assert result["selectedEmail"]["from"] == "boss@company.com"
        assert "important message" in result["selectedEmail"]["body"].lower()


@pytest.mark.asyncio
async def test_email_poll_executor_multiple_emails():
    """Test polling multiple emails."""
    email1 = create_test_email(subject="Email 1", body="First email")
    email2 = create_test_email(subject="Email 2", body="Second email")
    email3 = create_test_email(subject="Email 3", body="Third email")
    
    mock_imap = MockIMAPClient(emails=[email1, email2, email3])
    
    with mock_imap_client(mock_imap):
        executor = EmailPollExecutor("email-poll-1")
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "password123"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["totalRetrieved"] == 3
        assert len(result["emails"]) == 3
        assert result["selectedEmail"]["subject"] == "Email 1"


@pytest.mark.asyncio
async def test_email_poll_executor_no_emails():
    """Test polling when no emails are available."""
    mock_imap = MockIMAPClient(emails=[])
    
    with mock_imap_client(mock_imap):
        executor = EmailPollExecutor("email-poll-1")
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "password123"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["totalRetrieved"] == 0
        assert result["totalMatched"] == 0
        assert result["selectedEmail"] is None
        assert result["emails"] == []


@pytest.mark.asyncio
async def test_email_poll_executor_max_emails_limit():
    """Test that maxEmails property limits retrieved emails."""
    emails = [create_test_email(subject=f"Email {i}", body=f"Body {i}") for i in range(20)]
    mock_imap = MockIMAPClient(emails=emails)
    
    with mock_imap_client(mock_imap):
        executor = EmailPollExecutor("email-poll-1")
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "password123",
            "maxEmails": 5
        }
        
        result = await executor.execute(None, inputs, properties)
        
        # Should only retrieve 5 emails
        assert result["totalRetrieved"] == 5
        assert len(result["emails"]) == 5


@pytest.mark.asyncio
async def test_email_poll_executor_mark_as_read():
    """Test marking emails as read."""
    email1 = create_test_email(subject="Test Email", body="Test body")
    mock_imap = MockIMAPClient(emails=[email1])
    
    with mock_imap_client(mock_imap):
        executor = EmailPollExecutor("email-poll-1")
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "password123",
            "markAsRead": True
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["totalRetrieved"] == 1
        # Check that email was marked as read
        assert '1' in mock_imap.marked_as_read


@pytest.mark.asyncio
async def test_email_poll_executor_with_llm_filter():
    """Test email filtering with LLM."""
    email1 = create_test_email(subject="Urgent: Action Required", body="Please respond immediately")
    email2 = create_test_email(subject="Newsletter", body="Monthly updates")
    
    mock_imap = MockIMAPClient(emails=[email1, email2])
    
    # Mock LLM that filters based on "urgent" in the email subject
    class FilteringMockLLM:
        async def generate_text(self, prompt, **kwargs):
            # Check if the email subject contains "Urgent"
            if "subject: urgent:" in prompt.lower():
                return "YES"
            return "NO"
    
    with mock_imap_client(mock_imap):
        mock_llm = FilteringMockLLM()
        executor = EmailPollExecutor("email-poll-1", llm_instance=mock_llm)
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "password123",
            "filterInstruction": "Only match urgent emails"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["totalRetrieved"] == 2
        assert result["totalMatched"] == 1  # Only urgent email matched
        assert result["selectedEmail"]["subject"] == "Urgent: Action Required"


@pytest.mark.asyncio
async def test_email_poll_executor_llm_filter_no_matches():
    """Test LLM filter that matches no emails."""
    email1 = create_test_email(subject="Regular Email", body="Normal content")
    
    mock_imap = MockIMAPClient(emails=[email1])
    
    # Mock LLM that never matches
    class RejectingMockLLM:
        async def generate_text(self, prompt, **kwargs):
            return "NO"
    
    with mock_imap_client(mock_imap):
        mock_llm = RejectingMockLLM()
        executor = EmailPollExecutor("email-poll-1", llm_instance=mock_llm)
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "password123",
            "filterInstruction": "Only match emails about meetings"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["totalRetrieved"] == 1
        assert result["totalMatched"] == 0
        assert result["selectedEmail"] is None


@pytest.mark.asyncio
async def test_email_poll_executor_connection_error():
    """Test handling of connection errors."""
    mock_aioimaplib = MagicMock()
    mock_aioimaplib.IMAP4_SSL = MagicMock(side_effect=Exception("Connection failed"))
    
    with patch('src.workflow_engine.node_executors.email_poll_executor.aioimaplib', mock_aioimaplib):
        executor = EmailPollExecutor("email-poll-1")
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "password123"
        }
        
        with pytest.raises(NodeExecutionError, match="Email polling failed"):
            await executor.execute(None, inputs, properties)


@pytest.mark.asyncio
async def test_email_poll_executor_login_failure():
    """Test handling of login failures."""
    mock_imap = MockIMAPClient()
    mock_imap.login = AsyncMock(return_value=MockIMAPResponse('NO', [b'Login failed']))
    
    with mock_imap_client(mock_imap):
        executor = EmailPollExecutor("email-poll-1")
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "wrong_password"
        }
        
        with pytest.raises(NodeExecutionError, match="IMAP login failed"):
            await executor.execute(None, inputs, properties)


@pytest.mark.asyncio
async def test_email_poll_executor_missing_required_properties():
    """Test that missing required properties raise errors."""
    executor = EmailPollExecutor("email-poll-1")
    
    inputs = {}
    properties = {
        "host": "imap.example.com"
        # Missing username and password
    }
    
    with pytest.raises(NodeExecutionError, match="Email polling failed"):
        await executor.execute(None, inputs, properties)


@pytest.mark.asyncio
async def test_email_poll_executor_multipart_email():
    """Test parsing multipart emails."""
    # Create a multipart email
    msg = email_module.message.EmailMessage()
    msg['Subject'] = "Multipart Email"
    msg['From'] = "sender@example.com"
    msg['To'] = "recipient@example.com"
    msg['Date'] = 'Mon, 8 Dec 2025 10:00:00 +0000'
    msg.set_content("Plain text body")
    msg.add_alternative("<html><body><p>HTML body</p></body></html>", subtype='html')
    
    mock_imap = MockIMAPClient(emails=[msg.as_bytes()])
    
    with mock_imap_client(mock_imap):
        executor = EmailPollExecutor("email-poll-1")
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "password123"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["totalRetrieved"] == 1
        assert "Plain text body" in result["selectedEmail"]["body"]


@pytest.mark.asyncio
async def test_email_poll_executor_custom_folder():
    """Test polling from a custom folder."""
    email1 = create_test_email(subject="Archived Email", body="Old message")
    mock_imap = MockIMAPClient(emails=[email1])
    
    with mock_imap_client(mock_imap):
        executor = EmailPollExecutor("email-poll-1")
        
        inputs = {}
        properties = {
            "host": "imap.example.com",
            "port": 993,
            "username": "user@example.com",
            "password": "password123",
            "folder": "Archive"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert mock_imap.selected_folder == "Archive"
        assert result["totalRetrieved"] == 1


# EmailSendExecutor Tests

from src.workflow_engine.node_executors.email_send_executor import EmailSendExecutor


class MockSMTPClient:
    """Mock SMTP client for testing."""
    
    def __init__(self):
        self.connected = False
        self.logged_in = False
        self.tls_started = False
        self.sent_messages = []
        self.hostname = None
        self.port = None
    
    async def connect(self):
        """Mock connect."""
        self.connected = True
    
    async def starttls(self):
        """Mock STARTTLS."""
        self.tls_started = True
    
    async def login(self, username, password):
        """Mock login."""
        self.logged_in = True
        self.username = username
    
    async def send_message(self, message):
        """Mock send message."""
        self.sent_messages.append(message)
        return {}
    
    async def quit(self):
        """Mock quit."""
        self.connected = False
        self.logged_in = False


@contextmanager
def mock_smtp_client(mock_client):
    """Context manager to mock aiosmtplib."""
    mock_aiosmtplib = MagicMock()
    mock_aiosmtplib.SMTP = MagicMock(return_value=mock_client)
    mock_aiosmtplib.SMTPException = Exception
    with patch('src.workflow_engine.node_executors.email_send_executor.aiosmtplib', mock_aiosmtplib):
        yield


@pytest.mark.asyncio
async def test_email_send_executor_basic():
    """Test basic email sending functionality."""
    mock_smtp = MockSMTPClient()
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        inputs = {}
        properties = {
            "host": "smtp.example.com",
            "port": 587,
            "username": "user@example.com",
            "password": "password123",
            "from": "sender@example.com",
            "to": "recipient@example.com",
            "subject": "Test Email",
            "body": "This is a test email"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["success"] is True
        assert result["recipients"] == ["recipient@example.com"]
        assert result["subject"] == "Test Email"
        assert len(mock_smtp.sent_messages) == 1
        
        # Verify message content
        message = mock_smtp.sent_messages[0]
        assert message["From"] == "sender@example.com"
        assert message["To"] == "recipient@example.com"
        assert message["Subject"] == "Test Email"


@pytest.mark.asyncio
async def test_email_send_executor_multiple_recipients():
    """Test sending email to multiple recipients."""
    mock_smtp = MockSMTPClient()
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        inputs = {}
        properties = {
            "host": "smtp.example.com",
            "port": 587,
            "username": "user@example.com",
            "password": "password123",
            "from": "sender@example.com",
            "to": "recipient1@example.com, recipient2@example.com, recipient3@example.com",
            "subject": "Group Email",
            "body": "Email to multiple recipients"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["success"] is True
        assert len(result["recipients"]) == 3
        assert "recipient1@example.com" in result["recipients"]
        assert "recipient2@example.com" in result["recipients"]
        assert "recipient3@example.com" in result["recipients"]


@pytest.mark.asyncio
async def test_email_send_executor_with_reply_to():
    """Test sending email with reply-to header."""
    mock_smtp = MockSMTPClient()
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        inputs = {}
        properties = {
            "host": "smtp.example.com",
            "port": 587,
            "username": "user@example.com",
            "password": "password123",
            "from": "noreply@example.com",
            "to": "recipient@example.com",
            "subject": "Test Email",
            "body": "Test body",
            "replyTo": "support@example.com"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["success"] is True
        
        # Verify reply-to header
        message = mock_smtp.sent_messages[0]
        assert message["Reply-To"] == "support@example.com"


@pytest.mark.asyncio
async def test_email_send_executor_with_attachments():
    """Test sending email with attachments."""
    mock_smtp = MockSMTPClient()
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        # Create test attachment
        import base64
        attachment_content = base64.b64encode(b"Test file content").decode('utf-8')
        
        inputs = {}
        properties = {
            "host": "smtp.example.com",
            "port": 587,
            "username": "user@example.com",
            "password": "password123",
            "from": "sender@example.com",
            "to": "recipient@example.com",
            "subject": "Email with Attachment",
            "body": "Please see attached file",
            "attachments": [
                {
                    "filename": "test.txt",
                    "content": attachment_content,
                    "contentType": "text/plain"
                }
            ]
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["success"] is True
        
        # Verify message has attachments
        message = mock_smtp.sent_messages[0]
        assert message.is_multipart()


@pytest.mark.asyncio
async def test_email_send_executor_inputs_override_properties():
    """Test that inputs override properties."""
    mock_smtp = MockSMTPClient()
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        inputs = {
            "to": "override@example.com",
            "subject": "Override Subject",
            "body": "Override Body"
        }
        properties = {
            "host": "smtp.example.com",
            "port": 587,
            "username": "user@example.com",
            "password": "password123",
            "from": "sender@example.com",
            "to": "default@example.com",
            "subject": "Default Subject",
            "body": "Default Body"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["success"] is True
        assert result["recipients"] == ["override@example.com"]
        assert result["subject"] == "Override Subject"
        
        # Verify message uses overridden values
        message = mock_smtp.sent_messages[0]
        assert message["To"] == "override@example.com"
        assert message["Subject"] == "Override Subject"


@pytest.mark.asyncio
async def test_email_send_executor_with_ssl():
    """Test sending email with SSL."""
    mock_smtp = MockSMTPClient()
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        inputs = {}
        properties = {
            "host": "smtp.example.com",
            "port": 465,
            "username": "user@example.com",
            "password": "password123",
            "from": "sender@example.com",
            "to": "recipient@example.com",
            "subject": "SSL Email",
            "body": "Sent via SSL",
            "useSSL": True,
            "useTLS": False
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["success"] is True


@pytest.mark.asyncio
async def test_email_send_executor_with_tls():
    """Test sending email with TLS."""
    mock_smtp = MockSMTPClient()
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        inputs = {}
        properties = {
            "host": "smtp.example.com",
            "port": 587,
            "username": "user@example.com",
            "password": "password123",
            "from": "sender@example.com",
            "to": "recipient@example.com",
            "subject": "TLS Email",
            "body": "Sent via TLS",
            "useTLS": True
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["success"] is True
        assert mock_smtp.tls_started is True


@pytest.mark.asyncio
async def test_email_send_executor_missing_required_properties():
    """Test that missing required properties raise errors."""
    mock_smtp = MockSMTPClient()
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        inputs = {}
        properties = {
            "host": "smtp.example.com"
            # Missing username, password, from, to
        }
        
        with pytest.raises(NodeExecutionError, match="Email send failed"):
            await executor.execute(None, inputs, properties)


@pytest.mark.asyncio
async def test_email_send_executor_smtp_error():
    """Test handling of SMTP errors."""
    mock_smtp = MockSMTPClient()
    mock_smtp.send_message = AsyncMock(side_effect=Exception("SMTP error"))
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        inputs = {}
        properties = {
            "host": "smtp.example.com",
            "port": 587,
            "username": "user@example.com",
            "password": "password123",
            "from": "sender@example.com",
            "to": "recipient@example.com",
            "subject": "Test",
            "body": "Test"
        }
        
        with pytest.raises(NodeExecutionError, match="Email send failed"):
            await executor.execute(None, inputs, properties)


@pytest.mark.asyncio
async def test_email_send_executor_connection_error():
    """Test handling of connection errors."""
    mock_aiosmtplib = MagicMock()
    mock_smtp = MockSMTPClient()
    mock_smtp.connect = AsyncMock(side_effect=Exception("Connection failed"))
    mock_aiosmtplib.SMTP = MagicMock(return_value=mock_smtp)
    mock_aiosmtplib.SMTPException = Exception
    
    with patch('src.workflow_engine.node_executors.email_send_executor.aiosmtplib', mock_aiosmtplib):
        executor = EmailSendExecutor("email-send-1")
        
        inputs = {}
        properties = {
            "host": "smtp.example.com",
            "port": 587,
            "username": "user@example.com",
            "password": "password123",
            "from": "sender@example.com",
            "to": "recipient@example.com",
            "subject": "Test",
            "body": "Test"
        }
        
        with pytest.raises(NodeExecutionError, match="Email send failed"):
            await executor.execute(None, inputs, properties)


@pytest.mark.asyncio
async def test_email_send_executor_to_list_input():
    """Test sending email with to addresses as list."""
    mock_smtp = MockSMTPClient()
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        inputs = {
            "to": ["recipient1@example.com", "recipient2@example.com"]
        }
        properties = {
            "host": "smtp.example.com",
            "port": 587,
            "username": "user@example.com",
            "password": "password123",
            "from": "sender@example.com",
            "subject": "Test",
            "body": "Test"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["success"] is True
        assert len(result["recipients"]) == 2


@pytest.mark.asyncio
async def test_email_send_executor_empty_attachments():
    """Test sending email with empty attachments list."""
    mock_smtp = MockSMTPClient()
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        inputs = {}
        properties = {
            "host": "smtp.example.com",
            "port": 587,
            "username": "user@example.com",
            "password": "password123",
            "from": "sender@example.com",
            "to": "recipient@example.com",
            "subject": "Test",
            "body": "Test",
            "attachments": []
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["success"] is True


@pytest.mark.asyncio
async def test_email_send_executor_multiple_attachments():
    """Test sending email with multiple attachments."""
    mock_smtp = MockSMTPClient()
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        import base64
        attachment1 = base64.b64encode(b"File 1 content").decode('utf-8')
        attachment2 = base64.b64encode(b"File 2 content").decode('utf-8')
        
        inputs = {}
        properties = {
            "host": "smtp.example.com",
            "port": 587,
            "username": "user@example.com",
            "password": "password123",
            "from": "sender@example.com",
            "to": "recipient@example.com",
            "subject": "Multiple Attachments",
            "body": "See attached files",
            "attachments": [
                {
                    "filename": "file1.txt",
                    "content": attachment1,
                    "contentType": "text/plain"
                },
                {
                    "filename": "file2.txt",
                    "content": attachment2,
                    "contentType": "text/plain"
                }
            ]
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["success"] is True


@pytest.mark.asyncio
async def test_email_send_executor_default_port():
    """Test that default port is used when not specified."""
    mock_smtp = MockSMTPClient()
    
    with mock_smtp_client(mock_smtp):
        executor = EmailSendExecutor("email-send-1")
        
        inputs = {}
        properties = {
            "host": "smtp.example.com",
            # port not specified, should default to 587
            "username": "user@example.com",
            "password": "password123",
            "from": "sender@example.com",
            "to": "recipient@example.com",
            "subject": "Test",
            "body": "Test"
        }
        
        result = await executor.execute(None, inputs, properties)
        
        assert result["success"] is True
