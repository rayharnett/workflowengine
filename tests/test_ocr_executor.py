
import pytest
import os
import json
from unittest.mock import MagicMock, patch, AsyncMock
from workflow_engine.node_executors.ocr_executor import OCRExecutor, NodeExecutionError

@pytest.fixture
def mock_tool_context():
    context = MagicMock()
    context.invocation_id = "test-invocation"
    # Mock agent for fallback LLM retrieval
    context.agent = MagicMock()
    context.agent.model = None
    return context

@pytest.fixture
def mock_llm():
    llm = AsyncMock()
    # Setup default response behavior
    response = MagicMock()
    response.text = '{"name": "John Doe", "address": "123 Main St"}'
    llm.generate_content.return_value = response
    return llm

@pytest.mark.asyncio
async def test_ocr_executor_initialization():
    executor = OCRExecutor("test-node")
    assert executor.node_id == "test-node"
    assert executor.component_type == "ocr-llm"

@pytest.mark.asyncio
async def test_ocr_executor_missing_file(mock_tool_context):
    executor = OCRExecutor("test-node")
    inputs = {"file_path": "non_existent.png"}
    properties = {}
    
    with pytest.raises(NodeExecutionError) as excinfo:
        await executor.execute(mock_tool_context, inputs, properties)
    
    assert "File not found" in str(excinfo.value)

@pytest.mark.asyncio
async def test_ocr_executor_success(mock_tool_context, mock_llm):
    # Create temp file
    with open("test_doc.png", "wb") as f:
        f.write(b"fake image content")
        
    try:
        executor = OCRExecutor("test-node", llm_instance=mock_llm)
        inputs = {"file_path": os.path.abspath("test_doc.png")}
        properties = {}
        
        outputs = await executor.execute(mock_tool_context, inputs, properties)
        
        assert outputs["success"] is True
        assert outputs["extracted_data"]["name"] == "John Doe"
        assert outputs["extracted_data"]["address"] == "123 Main St"
        
        # Verify LLM was called
        mock_llm.generate_content.assert_called_once()
        # Verify prompt included key instructions
        call_args = mock_llm.generate_content.call_args
        # Depending on how we called it (args or kwargs), check structure
        # The implementation passes a list of contents in kwargs
        assert "contents" in call_args.kwargs
        contents = call_args.kwargs["contents"]
        text_part = contents[0]["parts"][0]["text"]
        assert "User Information" in text_part
        assert "Name" in text_part
        assert "Address" in text_part

    finally:
        if os.path.exists("test_doc.png"):
            os.remove("test_doc.png")

@pytest.mark.asyncio
async def test_ocr_executor_json_parsing_failure(mock_tool_context, mock_llm):
    # Setup LLM to return bad JSON
    response = MagicMock()
    response.text = "This is not JSON"
    mock_llm.generate_content.return_value = response
    
    with open("test_doc.png", "wb") as f:
        f.write(b"fake")
        
    try:
        executor = OCRExecutor("test-node", llm_instance=mock_llm)
        inputs = {"file_path": os.path.abspath("test_doc.png")}
        
        outputs = await executor.execute(mock_tool_context, inputs, {})
        
        # It should still succeed technically (execution-wise) but contain error info
        assert outputs["success"] is True
        assert "error" in outputs["extracted_data"]
        
    finally:
        if os.path.exists("test_doc.png"):
            os.remove("test_doc.png")

@pytest.mark.asyncio
async def test_ocr_executor_fallback_llm_retrieval(mock_tool_context, mock_llm):
    # Setup context to have the LLM
    mock_tool_context.agent.model = mock_llm
    
    with open("test_doc.png", "wb") as f:
        f.write(b"fake")
        
    try:
        # Don't pass llm_instance to init
        executor = OCRExecutor("test-node")
        inputs = {"file_path": os.path.abspath("test_doc.png")}
        
        outputs = await executor.execute(mock_tool_context, inputs, {})
        
        assert outputs["success"] is True
        mock_llm.generate_content.assert_called_once()
        
    finally:
         if os.path.exists("test_doc.png"):
            os.remove("test_doc.png")
