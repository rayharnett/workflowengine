"""
Configuration module for the workflow engine.
Handles environment variables and settings.
"""

import os
from dataclasses import dataclass, field
from typing import Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


@dataclass
class LLMConfig:
    """Configuration for Language Model providers."""
    
    provider: str  # "gemini", "openai", "openai-compatible"
    model: str
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 1000
    
    @classmethod
    def from_env(cls) -> "LLMConfig":
        """Create LLMConfig from environment variables."""
        provider = os.getenv("LLM_PROVIDER", "openai-compatible")
        model = os.getenv("LLM_MODEL", "mistralai/ministral-3-3b")
        base_url = os.getenv("LLM_BASE_URL", "http://localhost:1234/v1")
        api_key = os.getenv("LLM_API_KEY")
        temperature = float(os.getenv("LLM_TEMPERATURE", "0.7"))
        max_tokens = int(os.getenv("LLM_MAX_TOKENS", "1000"))
        
        return cls(
            provider=provider,
            model=model,
            base_url=base_url,
            api_key=api_key,
            temperature=temperature,
            max_tokens=max_tokens
        )
    
    def validate(self) -> None:
        """Validate the LLM configuration."""
        if not self.provider:
            raise ValueError("LLM provider must be specified")
        
        if not self.model:
            raise ValueError("LLM model must be specified")
        
        if self.provider == "openai-compatible" and not self.base_url:
            raise ValueError("Base URL must be specified for openai-compatible provider")
        
        if self.temperature < 0 or self.temperature > 2:
            raise ValueError("Temperature must be between 0 and 2")
        
        if self.max_tokens <= 0:
            raise ValueError("Max tokens must be positive")


@dataclass
class EngineConfig:
    """Configuration for the workflow engine."""
    
    mongo_uri: str
    mongo_database: str
    mongo_collection: str
    llm_config: LLMConfig
    log_level: str = "INFO"
    max_concurrent_workflows: int = 10
    streaming_enabled: bool = False
    content_filtering_enabled: bool = True
    memory_enabled: bool = False
    memory_service_type: str = "in_memory"  # "in_memory" or "vertex_ai"
    authentication_enabled: bool = False
    
    @classmethod
    def from_env(cls) -> "EngineConfig":
        """Create EngineConfig from environment variables."""
        mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
        mongo_database = os.getenv("MONGO_DATABASE", "hrassist")
        mongo_collection = os.getenv("MONGO_COLLECTION", "workflows")
        log_level = os.getenv("LOG_LEVEL", "INFO")
        max_concurrent_workflows = int(os.getenv("MAX_CONCURRENT_WORKFLOWS", "10"))
        streaming_enabled = os.getenv("ENABLE_STREAMING", "false").lower() == "true"
        content_filtering_enabled = os.getenv("ENABLE_CONTENT_FILTERING", "true").lower() == "true"
        memory_enabled = os.getenv("ENABLE_MEMORY", "false").lower() == "true"
        memory_service_type = os.getenv("MEMORY_SERVICE_TYPE", "in_memory")
        authentication_enabled = os.getenv("ENABLE_AUTHENTICATION", "false").lower() == "true"
        
        llm_config = LLMConfig.from_env()
        
        return cls(
            mongo_uri=mongo_uri,
            mongo_database=mongo_database,
            mongo_collection=mongo_collection,
            llm_config=llm_config,
            log_level=log_level,
            max_concurrent_workflows=max_concurrent_workflows,
            streaming_enabled=streaming_enabled,
            content_filtering_enabled=content_filtering_enabled,
            memory_enabled=memory_enabled,
            memory_service_type=memory_service_type,
            authentication_enabled=authentication_enabled
        )
    
    def validate(self) -> None:
        """Validate the engine configuration."""
        if not self.mongo_uri:
            raise ValueError("MongoDB URI must be specified")
        
        if not self.mongo_database:
            raise ValueError("MongoDB database must be specified")
        
        if not self.mongo_collection:
            raise ValueError("MongoDB collection must be specified")
        
        if self.log_level not in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
            raise ValueError(f"Invalid log level: {self.log_level}")
        
        if self.max_concurrent_workflows <= 0:
            raise ValueError("Max concurrent workflows must be positive")
        
        if self.memory_service_type not in ["in_memory", "vertex_ai"]:
            raise ValueError(f"Invalid memory service type: {self.memory_service_type}")
        
        # Validate LLM config
        self.llm_config.validate()
