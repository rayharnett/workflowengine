"""Tests for LLM factory module."""

import pytest
from unittest.mock import Mock, patch, MagicMock
from src.workflow_engine.config import LLMConfig
from src.workflow_engine.llm_factory import LLMFactory


def test_create_llm_validates_config():
    """Test that create_llm validates the configuration."""
    # Invalid config - missing provider
    config = LLMConfig(
        provider="",
        model="test-model"
    )
    
    with pytest.raises(ValueError, match="LLM provider must be specified"):
        LLMFactory.create_llm(config)


def test_create_llm_unsupported_provider():
    """Test that create_llm raises error for unsupported provider."""
    config = LLMConfig(
        provider="unsupported-provider",
        model="test-model"
    )
    
    with pytest.raises(ValueError, match="Unsupported LLM provider"):
        LLMFactory.create_llm(config)


def test_create_gemini_llm():
    """Test creating a Gemini LLM instance."""
    # Setup mock
    mock_llm = Mock()
    mock_gemini_class = Mock(return_value=mock_llm)
    
    config = LLMConfig(
        provider="gemini",
        model="gemini-1.5-pro",
        api_key="test-api-key",
        temperature=0.8,
        max_tokens=2000
    )
    
    # Patch the import at the point where it's used
    mock_models = MagicMock()
    mock_models.Gemini = mock_gemini_class
    
    with patch.dict('sys.modules', {'google.adk.models': mock_models}):
        result = LLMFactory.create_llm(config)
    
    # Verify the LLM was created with correct parameters
    mock_gemini_class.assert_called_once_with(
        model="gemini-1.5-pro",
        api_key="test-api-key",
        temperature=0.8,
        max_output_tokens=2000
    )
    assert result == mock_llm


def test_create_openai_llm():
    """Test creating an OpenAI LLM instance."""
    # Setup mock
    mock_llm = Mock()
    mock_litellm_class = Mock(return_value=mock_llm)
    
    config = LLMConfig(
        provider="openai",
        model="gpt-4",
        api_key="test-api-key",
        temperature=0.7,
        max_tokens=1000
    )
    
    # Patch the import at the point where it's used
    mock_lite_llm_module = MagicMock()
    mock_lite_llm_module.LiteLlm = mock_litellm_class
    
    with patch.dict('sys.modules', {'google.adk.models.lite_llm': mock_lite_llm_module}):
        result = LLMFactory.create_llm(config)
    
    # Verify the LLM was created with correct parameters
    mock_litellm_class.assert_called_once_with(
        model="openai/gpt-4",
        api_key="test-api-key",
        temperature=0.7,
        max_tokens=1000
    )
    assert result == mock_llm


def test_create_openai_llm_missing_api_key():
    """Test that creating OpenAI LLM without API key raises error."""
    config = LLMConfig(
        provider="openai",
        model="gpt-4",
        api_key=None
    )
    
    # Patch the import at the point where it's used
    mock_models = MagicMock()
    mock_models.OpenAILlm = Mock()
    
    with patch.dict('sys.modules', {'google.adk.models': mock_models}):
        with pytest.raises(ValueError, match="API key is required for OpenAI provider"):
            LLMFactory.create_llm(config)


def test_create_openai_compatible_llm():
    """Test creating an OpenAI-compatible LLM instance (e.g., LM Studio)."""
    # Setup mock
    mock_llm = Mock()
    mock_litellm_class = Mock(return_value=mock_llm)
    
    config = LLMConfig(
        provider="openai-compatible",
        model="mistralai/ministral-3-3b",
        base_url="http://localhost:1234/v1",
        api_key=None,  # Optional for local servers
        temperature=0.7,
        max_tokens=1000
    )
    
    # Patch the import at the point where it's used
    mock_lite_llm_module = MagicMock()
    mock_lite_llm_module.LiteLlm = mock_litellm_class
    
    with patch.dict('sys.modules', {'google.adk.models.lite_llm': mock_lite_llm_module}):
        result = LLMFactory.create_llm(config)
    
    # Verify the LLM was created with correct parameters
    mock_litellm_class.assert_called_once_with(
        model="mistralai/ministral-3-3b",
        base_url="http://localhost:1234/v1",
        api_key="not-needed",  # Default value when no key provided
        temperature=0.7,
        max_tokens=1000
    )
    assert result == mock_llm


def test_create_openai_compatible_llm_with_api_key():
    """Test creating OpenAI-compatible LLM with API key."""
    # Setup mock
    mock_llm = Mock()
    mock_litellm_class = Mock(return_value=mock_llm)
    
    config = LLMConfig(
        provider="openai-compatible",
        model="custom-model",
        base_url="http://custom-server:8080/v1",
        api_key="custom-key",
        temperature=0.5,
        max_tokens=500
    )
    
    # Patch the import at the point where it's used
    mock_lite_llm_module = MagicMock()
    mock_lite_llm_module.LiteLlm = mock_litellm_class
    
    with patch.dict('sys.modules', {'google.adk.models.lite_llm': mock_lite_llm_module}):
        result = LLMFactory.create_llm(config)
    
    # Verify the LLM was created with correct parameters
    mock_litellm_class.assert_called_once_with(
        model="custom-model",
        base_url="http://custom-server:8080/v1",
        api_key="custom-key",
        temperature=0.5,
        max_tokens=500
    )
    assert result == mock_llm


def test_create_openai_compatible_llm_missing_base_url():
    """Test that creating OpenAI-compatible LLM without base URL raises error."""
    config = LLMConfig(
        provider="openai-compatible",
        model="test-model",
        base_url=None
    )
    
    # Patch the import at the point where it's used
    mock_models = MagicMock()
    mock_models.OpenAILlm = Mock()
    
    with patch.dict('sys.modules', {'google.adk.models': mock_models}):
        with pytest.raises(ValueError, match="Base URL must be specified for openai-compatible provider"):
            LLMFactory.create_llm(config)


def test_create_llm_import_error_gemini():
    """Test that appropriate error is raised when google-adk is not installed."""
    config = LLMConfig(
        provider="gemini",
        model="gemini-1.5-pro"
    )
    
    # Simulate import error by making the module unavailable
    import sys
    original_modules = sys.modules.copy()
    
    # Remove google.adk.models if it exists
    if 'google.adk.models' in sys.modules:
        del sys.modules['google.adk.models']
    
    try:
        with pytest.raises(ImportError, match="google-adk package is required"):
            LLMFactory._create_gemini_llm(config)
    finally:
        # Restore original modules
        sys.modules.update(original_modules)


def test_create_llm_import_error_openai():
    """Test that appropriate error is raised when OpenAI support is not available."""
    config = LLMConfig(
        provider="openai",
        model="gpt-4",
        api_key="test-key"
    )
    
    # Simulate import error by making the module unavailable
    import sys
    original_modules = sys.modules.copy()
    
    # Remove google.adk.models if it exists
    if 'google.adk.models' in sys.modules:
        del sys.modules['google.adk.models']
    
    try:
        with pytest.raises(ImportError, match="google-adk package with OpenAI support is required"):
            LLMFactory._create_openai_llm(config)
    finally:
        # Restore original modules
        sys.modules.update(original_modules)


def test_default_lm_studio_configuration():
    """Test that default LM Studio configuration works correctly."""
    config = LLMConfig(
        provider="openai-compatible",
        model="mistralai/ministral-3-3b",
        base_url="http://localhost:1234/v1"  # Default LM Studio URL
    )
    
    # Validate config
    config.validate()
    
    assert config.provider == "openai-compatible"
    assert config.model == "mistralai/ministral-3-3b"
    assert config.base_url == "http://localhost:1234/v1"
    assert config.temperature == 0.7  # Default
    assert config.max_tokens == 1000  # Default
