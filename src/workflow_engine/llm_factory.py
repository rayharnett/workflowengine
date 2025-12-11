"""
LLM Factory module for creating LLM instances based on configuration.
Supports Google Gemini, OpenAI, and OpenAI-compatible endpoints.
"""

from typing import Optional
import logging

from .config import LLMConfig

logger = logging.getLogger(__name__)


class LLMFactory:
    """Factory class for creating LLM instances based on configuration."""
    
    @staticmethod
    def create_llm(config: LLMConfig):
        """
        Create a BaseLlm instance based on the provided configuration.
        
        Args:
            config: LLMConfig instance with provider and model settings
            
        Returns:
            BaseLlm instance configured for the specified provider
            
        Raises:
            ValueError: If the provider is not supported or configuration is invalid
            ImportError: If required dependencies for the provider are not installed
        """
        # Validate configuration before attempting to create LLM
        config.validate()
        
        provider = config.provider.lower()
        
        if provider == "gemini":
            return LLMFactory._create_gemini_llm(config)
        elif provider == "openai":
            return LLMFactory._create_openai_llm(config)
        elif provider == "openai-compatible":
            return LLMFactory._create_openai_compatible_llm(config)
        else:
            raise ValueError(
                f"Unsupported LLM provider: {config.provider}. "
                f"Supported providers: gemini, openai, openai-compatible"
            )
    
    @staticmethod
    def _create_gemini_llm(config: LLMConfig):
        """Create a Gemini LLM instance."""
        try:
            from google.adk.models import Gemini
        except ImportError as e:
            logger.error("Failed to import Gemini from google-adk")
            raise ImportError(
                "google-adk package is required for Gemini provider. "
                "Install it with: pip install google-adk"
            ) from e
        
        logger.info(f"Creating Gemini LLM with model: {config.model}")
        
        # Create Gemini LLM with configuration
        llm = Gemini(
            model=config.model,
            api_key=config.api_key,
            temperature=config.temperature,
            max_output_tokens=config.max_tokens
        )
        
        return llm
    
    @staticmethod
    def _create_openai_llm(config: LLMConfig):
        """Create an OpenAI LLM instance using LiteLlm."""
        try:
            from google.adk.models.lite_llm import LiteLlm
        except ImportError as e:
            logger.error("Failed to import LiteLlm from google-adk")
            raise ImportError(
                "google-adk package with LiteLlm support is required. "
                "Install it with: pip install google-adk openai"
            ) from e
        
        if not config.api_key:
            raise ValueError("API key is required for OpenAI provider")
        
        logger.info(f"Creating OpenAI LLM with model: {config.model}")
        
        # Create OpenAI LLM using LiteLlm
        # Don't add openai/ prefix if it's already present
        model_name = config.model
        if not model_name.startswith("openai/"):
            model_name = f"openai/{model_name}"
        
        llm = LiteLlm(
            model=model_name,
            api_key=config.api_key,
            temperature=config.temperature,
            max_tokens=config.max_tokens
        )
        
        return llm
    
    @staticmethod
    def _create_openai_compatible_llm(config: LLMConfig):
        """
        Create an OpenAI-compatible LLM instance using LiteLlm.
        This supports local model servers like LM Studio that implement the OpenAI API.
        """
        try:
            from google.adk.models.lite_llm import LiteLlm
            import os
        except ImportError as e:
            logger.error("Failed to import LiteLlm from google-adk")
            raise ImportError(
                "google-adk package with LiteLlm support is required. "
                "Install it with: pip install google-adk"
            ) from e
        
        if not config.base_url:
            raise ValueError(
                "Base URL is required for openai-compatible provider. "
                "Default LM Studio URL: http://localhost:1234/v1"
            )
        
        logger.info(
            f"Creating OpenAI-compatible LLM with model: {config.model}, "
            f"base_url: {config.base_url}"
        )
        
        # Set environment variables for LiteLlm to use custom endpoint
        # LiteLlm uses OPENAI_API_BASE and OPENAI_API_KEY env vars
        os.environ["OPENAI_API_BASE"] = config.base_url
        os.environ["OPENAI_API_KEY"] = config.api_key or "anything"
        
        # Create OpenAI-compatible LLM using LiteLlm
        # Don't add openai/ prefix if it's already present
        model_name = config.model
        if not model_name.startswith("openai/"):
            model_name = f"openai/{model_name}"
        
        llm = LiteLlm(
            model=model_name,
            api_base=config.base_url,
            api_key=config.api_key or "anything",  # Some local servers don't require a key
            temperature=config.temperature,
            max_tokens=config.max_tokens
        )
        
        return llm
