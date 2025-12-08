"""Tests for configuration module."""

import os
import pytest
from src.workflow_engine.config import LLMConfig, EngineConfig


def test_llm_config_creation():
    """Test basic LLMConfig creation."""
    config = LLMConfig(
        provider="openai-compatible",
        model="test-model",
        base_url="http://localhost:1234/v1",
        api_key="test-key",
        temperature=0.7,
        max_tokens=1000
    )
    
    assert config.provider == "openai-compatible"
    assert config.model == "test-model"
    assert config.base_url == "http://localhost:1234/v1"
    assert config.api_key == "test-key"
    assert config.temperature == 0.7
    assert config.max_tokens == 1000


def test_llm_config_validation_success():
    """Test LLMConfig validation with valid config."""
    config = LLMConfig(
        provider="openai-compatible",
        model="test-model",
        base_url="http://localhost:1234/v1"
    )
    
    # Should not raise
    config.validate()


def test_llm_config_validation_missing_provider():
    """Test LLMConfig validation fails with missing provider."""
    config = LLMConfig(
        provider="",
        model="test-model"
    )
    
    with pytest.raises(ValueError, match="LLM provider must be specified"):
        config.validate()


def test_llm_config_validation_missing_model():
    """Test LLMConfig validation fails with missing model."""
    config = LLMConfig(
        provider="openai-compatible",
        model=""
    )
    
    with pytest.raises(ValueError, match="LLM model must be specified"):
        config.validate()


def test_llm_config_validation_missing_base_url():
    """Test LLMConfig validation fails when openai-compatible lacks base_url."""
    config = LLMConfig(
        provider="openai-compatible",
        model="test-model",
        base_url=None
    )
    
    with pytest.raises(ValueError, match="Base URL must be specified"):
        config.validate()


def test_engine_config_creation():
    """Test basic EngineConfig creation."""
    llm_config = LLMConfig(
        provider="openai-compatible",
        model="test-model",
        base_url="http://localhost:1234/v1"
    )
    
    config = EngineConfig(
        mongo_uri="mongodb://localhost:27017",
        mongo_database="test_db",
        mongo_collection="test_collection",
        llm_config=llm_config,
        log_level="INFO",
        max_concurrent_workflows=10
    )
    
    assert config.mongo_uri == "mongodb://localhost:27017"
    assert config.mongo_database == "test_db"
    assert config.mongo_collection == "test_collection"
    assert config.log_level == "INFO"
    assert config.max_concurrent_workflows == 10


def test_engine_config_validation_success():
    """Test EngineConfig validation with valid config."""
    llm_config = LLMConfig(
        provider="openai-compatible",
        model="test-model",
        base_url="http://localhost:1234/v1"
    )
    
    config = EngineConfig(
        mongo_uri="mongodb://localhost:27017",
        mongo_database="test_db",
        mongo_collection="test_collection",
        llm_config=llm_config
    )
    
    # Should not raise
    config.validate()


def test_engine_config_validation_invalid_log_level():
    """Test EngineConfig validation fails with invalid log level."""
    llm_config = LLMConfig(
        provider="openai-compatible",
        model="test-model",
        base_url="http://localhost:1234/v1"
    )
    
    config = EngineConfig(
        mongo_uri="mongodb://localhost:27017",
        mongo_database="test_db",
        mongo_collection="test_collection",
        llm_config=llm_config,
        log_level="INVALID"
    )
    
    with pytest.raises(ValueError, match="Invalid log level"):
        config.validate()


def test_engine_config_from_env(monkeypatch):
    """Test EngineConfig creation from environment variables."""
    # Set environment variables
    monkeypatch.setenv("MONGO_URI", "mongodb://test:27017")
    monkeypatch.setenv("MONGO_DATABASE", "test_db")
    monkeypatch.setenv("MONGO_COLLECTION", "test_workflows")
    monkeypatch.setenv("LLM_PROVIDER", "openai-compatible")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("LLM_BASE_URL", "http://test:1234/v1")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("MAX_CONCURRENT_WORKFLOWS", "5")
    
    config = EngineConfig.from_env()
    
    assert config.mongo_uri == "mongodb://test:27017"
    assert config.mongo_database == "test_db"
    assert config.mongo_collection == "test_workflows"
    assert config.log_level == "DEBUG"
    assert config.max_concurrent_workflows == 5
    assert config.llm_config.provider == "openai-compatible"
    assert config.llm_config.model == "test-model"
    assert config.llm_config.base_url == "http://test:1234/v1"
