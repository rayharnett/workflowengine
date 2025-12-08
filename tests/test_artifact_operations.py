"""
Tests for artifact operations using ToolContext methods.

This module tests the artifact helper methods added to BaseNodeExecutor
to ensure proper usage of ToolContext.save_artifact(), load_artifact(),
and list_artifacts() methods.

Validates: Requirements 1.3, 1.4, 1.5, 13.1, 13.2, 13.3
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.workflow_engine.node_executors import BaseNodeExecutor, NodeExecutionError


class TestArtifactExecutor(BaseNodeExecutor):
    """Test executor for artifact operations."""
    
    async def execute(self, tool_context, inputs, properties):
        """Dummy execute method."""
        return {}


@pytest.mark.asyncio
async def test_save_artifact_success():
    """Test successful artifact save using ToolContext."""
    # Arrange
    executor = TestArtifactExecutor("test-node", "test-type")
    mock_context = Mock()
    mock_context.save_artifact = AsyncMock(return_value="artifact-123")
    
    content = b"test content"
    filename = "test.txt"
    content_type = "text/plain"
    
    # Act
    artifact_id = await executor._save_artifact(
        mock_context,
        filename,
        content,
        content_type
    )
    
    # Assert
    assert artifact_id == "artifact-123"
    mock_context.save_artifact.assert_called_once_with(
        filename,
        content,
        content_type=content_type
    )


@pytest.mark.asyncio
async def test_save_artifact_failure():
    """Test artifact save failure handling."""
    # Arrange
    executor = TestArtifactExecutor("test-node", "test-type")
    mock_context = Mock()
    mock_context.save_artifact = AsyncMock(side_effect=Exception("Save failed"))
    
    content = b"test content"
    filename = "test.txt"
    
    # Act & Assert
    with pytest.raises(NodeExecutionError) as exc_info:
        await executor._save_artifact(mock_context, filename, content)
    
    assert "Failed to save artifact" in str(exc_info.value)
    assert "test-node" in str(exc_info.value)


@pytest.mark.asyncio
async def test_load_artifact_success():
    """Test successful artifact load using ToolContext."""
    # Arrange
    executor = TestArtifactExecutor("test-node", "test-type")
    mock_context = Mock()
    expected_content = b"loaded content"
    mock_context.load_artifact = AsyncMock(return_value=expected_content)
    
    artifact_id = "artifact-123"
    
    # Act
    content = await executor._load_artifact(mock_context, artifact_id)
    
    # Assert
    assert content == expected_content
    mock_context.load_artifact.assert_called_once_with(artifact_id)


@pytest.mark.asyncio
async def test_load_artifact_not_found():
    """Test artifact load when artifact returns None."""
    # Arrange
    executor = TestArtifactExecutor("test-node", "test-type")
    mock_context = Mock()
    mock_context.load_artifact = AsyncMock(return_value=None)
    
    artifact_id = "artifact-123"
    
    # Act & Assert
    with pytest.raises(NodeExecutionError) as exc_info:
        await executor._load_artifact(mock_context, artifact_id)
    
    assert "not found" in str(exc_info.value).lower()
    assert artifact_id in str(exc_info.value)


@pytest.mark.asyncio
async def test_load_artifact_failure():
    """Test artifact load failure handling."""
    # Arrange
    executor = TestArtifactExecutor("test-node", "test-type")
    mock_context = Mock()
    mock_context.load_artifact = AsyncMock(side_effect=Exception("Load failed"))
    
    artifact_id = "artifact-123"
    
    # Act & Assert
    with pytest.raises(NodeExecutionError) as exc_info:
        await executor._load_artifact(mock_context, artifact_id)
    
    assert "Failed to load artifact" in str(exc_info.value)
    assert artifact_id in str(exc_info.value)


@pytest.mark.asyncio
async def test_list_artifacts_success():
    """Test successful artifact listing using ToolContext."""
    # Arrange
    executor = TestArtifactExecutor("test-node", "test-type")
    mock_context = Mock()
    expected_artifacts = [
        {"filename": "file1.txt", "id": "art-1"},
        {"filename": "file2.pdf", "id": "art-2"},
    ]
    mock_context.list_artifacts = AsyncMock(return_value=expected_artifacts)
    
    # Act
    artifacts = await executor._list_artifacts(mock_context)
    
    # Assert
    assert artifacts == expected_artifacts
    mock_context.list_artifacts.assert_called_once()


@pytest.mark.asyncio
async def test_list_artifacts_with_filter():
    """Test artifact listing with filename filter."""
    # Arrange
    executor = TestArtifactExecutor("test-node", "test-type")
    mock_context = Mock()
    all_artifacts = [
        {"filename": "file1.txt", "id": "art-1"},
        {"filename": "file2.pdf", "id": "art-2"},
        {"filename": "file3.txt", "id": "art-3"},
    ]
    mock_context.list_artifacts = AsyncMock(return_value=all_artifacts)
    
    # Act
    artifacts = await executor._list_artifacts(mock_context, filter_pattern="*.txt")
    
    # Assert
    assert len(artifacts) == 2
    assert all(a["filename"].endswith(".txt") for a in artifacts)


@pytest.mark.asyncio
async def test_list_artifacts_failure():
    """Test artifact listing failure handling."""
    # Arrange
    executor = TestArtifactExecutor("test-node", "test-type")
    mock_context = Mock()
    mock_context.list_artifacts = AsyncMock(side_effect=Exception("List failed"))
    
    # Act & Assert
    with pytest.raises(NodeExecutionError) as exc_info:
        await executor._list_artifacts(mock_context)
    
    assert "Failed to list artifacts" in str(exc_info.value)


@pytest.mark.asyncio
async def test_email_send_with_artifact_attachment():
    """Test EmailSendExecutor loading attachment from artifact."""
    from src.workflow_engine.node_executors import EmailSendExecutor
    
    # Arrange
    executor = EmailSendExecutor("email-node")
    mock_context = Mock()
    mock_context.invocation_id = "inv-123"
    mock_context.load_artifact = AsyncMock(return_value=b"attachment content")
    
    # Create a mock message
    from email.mime.multipart import MIMEMultipart
    message = MIMEMultipart()
    
    attachment = {
        "filename": "document.pdf",
        "artifact_id": "artifact-456",
        "contentType": "application/pdf"
    }
    
    # Act
    await executor._add_attachment(message, attachment, mock_context)
    
    # Assert
    mock_context.load_artifact.assert_called_once_with("artifact-456")
    # Check that attachment was added to message
    assert len(message.get_payload()) > 0


@pytest.mark.asyncio
async def test_email_send_with_missing_artifact():
    """Test EmailSendExecutor handling missing artifact gracefully."""
    from src.workflow_engine.node_executors import EmailSendExecutor
    
    # Arrange
    executor = EmailSendExecutor("email-node")
    mock_context = Mock()
    mock_context.invocation_id = "inv-123"
    mock_context.load_artifact = AsyncMock(return_value=None)
    
    from email.mime.multipart import MIMEMultipart
    message = MIMEMultipart()
    
    attachment = {
        "filename": "document.pdf",
        "artifact_id": "artifact-456",
        "contentType": "application/pdf"
    }
    
    # Act - should not raise, just log warning
    await executor._add_attachment(message, attachment, mock_context)
    
    # Assert
    mock_context.load_artifact.assert_called_once_with("artifact-456")
    # No attachment should be added
    assert len(message.get_payload()) == 0


@pytest.mark.asyncio
async def test_pdf_convert_with_artifact_input():
    """Test PDFConvertExecutor loading document from artifact."""
    from src.workflow_engine.node_executors import PDFConvertExecutor
    
    # Arrange
    executor = PDFConvertExecutor("pdf-node")
    mock_context = Mock()
    mock_context.invocation_id = "inv-123"
    mock_context.load_artifact = AsyncMock(return_value=b"document content")
    
    inputs = {
        "artifact_id": "artifact-789",
        "format": "docx"
    }
    properties = {
        "pageSize": "A4",
        "orientation": "portrait"
    }
    
    # Act & Assert - should raise because it's a stub, but should have loaded artifact
    with pytest.raises(NodeExecutionError) as exc_info:
        await executor.execute(mock_context, inputs, properties)
    
    # Verify artifact was loaded
    mock_context.load_artifact.assert_called_once_with("artifact-789")
    assert "not yet implemented" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_pdf_convert_with_missing_artifact():
    """Test PDFConvertExecutor handling missing artifact."""
    from src.workflow_engine.node_executors import PDFConvertExecutor
    
    # Arrange
    executor = PDFConvertExecutor("pdf-node")
    mock_context = Mock()
    mock_context.invocation_id = "inv-123"
    mock_context.load_artifact = AsyncMock(return_value=None)
    
    inputs = {
        "artifact_id": "artifact-789",
        "format": "docx"
    }
    properties = {}
    
    # Act & Assert - should raise error about missing artifact
    with pytest.raises(NodeExecutionError) as exc_info:
        await executor.execute(mock_context, inputs, properties)
    
    # Verify error is about missing artifact, not stub
    assert "no content" in str(exc_info.value).lower()
