"""
Tests for the main entry point and CLI.
"""

import pytest
import sys
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from pathlib import Path
from argparse import Namespace

from src.workflow_engine.__main__ import (
    parse_arguments,
    load_configuration,
    display_config,
    display_version,
    main
)
from src.workflow_engine.config import EngineConfig, LLMConfig


class TestCLIArgumentParsing:
    """Tests for command-line argument parsing."""
    
    def test_parse_arguments_defaults(self):
        """Test parsing with no arguments uses defaults."""
        with patch('sys.argv', ['workflow_engine']):
            args = parse_arguments()
            
            assert args.env_file is None
            assert args.mongo_uri is None
            assert args.mongo_database is None
            assert args.mongo_collection == "workflows"
            assert args.log_level is None
            assert args.show_config is False
            assert args.version is False
    
    def test_parse_arguments_with_mongo_uri(self):
        """Test parsing with MongoDB URI argument."""
        with patch('sys.argv', ['workflow_engine', '--mongo-uri', 'mongodb://test:27017']):
            args = parse_arguments()
            
            assert args.mongo_uri == 'mongodb://test:27017'
    
    def test_parse_arguments_with_log_level(self):
        """Test parsing with log level argument."""
        with patch('sys.argv', ['workflow_engine', '--log-level', 'DEBUG']):
            args = parse_arguments()
            
            assert args.log_level == 'DEBUG'
    
    def test_parse_arguments_with_llm_options(self):
        """Test parsing with LLM configuration arguments."""
        with patch('sys.argv', [
            'workflow_engine',
            '--llm-provider', 'openai-compatible',
            '--llm-model', 'test-model',
            '--llm-base-url', 'http://localhost:8000'
        ]):
            args = parse_arguments()
            
            assert args.llm_provider == 'openai-compatible'
            assert args.llm_model == 'test-model'
            assert args.llm_base_url == 'http://localhost:8000'
    
    def test_parse_arguments_show_config(self):
        """Test parsing with show-config flag."""
        with patch('sys.argv', ['workflow_engine', '--show-config']):
            args = parse_arguments()
            
            assert args.show_config is True
    
    def test_parse_arguments_version(self):
        """Test parsing with version flag."""
        with patch('sys.argv', ['workflow_engine', '--version']):
            args = parse_arguments()
            
            assert args.version is True


class TestConfigurationLoading:
    """Tests for configuration loading."""
    
    def test_load_configuration_from_env(self):
        """Test loading configuration from environment variables."""
        args = Namespace(
            env_file=None,
            mongo_uri=None,
            mongo_database=None,
            mongo_collection="workflows",
            log_level=None,
            llm_provider=None,
            llm_model=None,
            llm_base_url=None,
            max_concurrent_workflows=None
        )
        
        with patch.dict('os.environ', {
            'MONGO_URI': 'mongodb://localhost:27017',
            'MONGO_DATABASE': 'test_db',
            'MONGO_COLLECTION': 'workflows',
            'LLM_PROVIDER': 'openai-compatible',
            'LLM_MODEL': 'test-model',
            'LLM_BASE_URL': 'http://localhost:1234/v1',
            'LOG_LEVEL': 'INFO'
        }):
            config = load_configuration(args)
            
            assert config.mongo_uri == 'mongodb://localhost:27017'
            assert config.mongo_database == 'test_db'
            assert config.mongo_collection == 'workflows'
            assert config.llm_config.provider == 'openai-compatible'
            assert config.llm_config.model == 'test-model'
            assert config.log_level == 'INFO'
    
    def test_load_configuration_cli_overrides_env(self):
        """Test that CLI arguments override environment variables."""
        args = Namespace(
            env_file=None,
            mongo_uri='mongodb://cli:27017',
            mongo_database='cli_db',
            mongo_collection='cli_workflows',
            log_level='DEBUG',
            llm_provider='openai',
            llm_model='cli-model',
            llm_base_url='http://cli:8000',
            max_concurrent_workflows=20
        )
        
        with patch.dict('os.environ', {
            'MONGO_URI': 'mongodb://env:27017',
            'MONGO_DATABASE': 'env_db',
            'LLM_PROVIDER': 'gemini',
            'LLM_MODEL': 'env-model',
            'LOG_LEVEL': 'INFO'
        }):
            config = load_configuration(args)
            
            # CLI arguments should override environment
            assert config.mongo_uri == 'mongodb://cli:27017'
            assert config.mongo_database == 'cli_db'
            assert config.mongo_collection == 'cli_workflows'
            assert config.log_level == 'DEBUG'
            assert config.llm_config.provider == 'openai'
            assert config.llm_config.model == 'cli-model'
            assert config.llm_config.base_url == 'http://cli:8000'
            assert config.max_concurrent_workflows == 20
    
    def test_load_configuration_with_env_file(self, tmp_path):
        """Test loading configuration from custom .env file."""
        # Create a temporary .env file
        env_file = tmp_path / ".env.test"
        env_file.write_text(
            "MONGO_URI=mongodb://file:27017\n"
            "MONGO_DATABASE=file_db\n"
            "LLM_PROVIDER=openai-compatible\n"
            "LLM_MODEL=file-model\n"
        )
        
        args = Namespace(
            env_file=str(env_file),
            mongo_uri=None,
            mongo_database=None,
            mongo_collection="workflows",
            log_level=None,
            llm_provider=None,
            llm_model=None,
            llm_base_url=None,
            max_concurrent_workflows=None
        )
        
        with patch('src.workflow_engine.__main__.load_dotenv') as mock_load_dotenv:
            with patch.dict('os.environ', {
                'MONGO_URI': 'mongodb://file:27017',
                'MONGO_DATABASE': 'file_db',
                'LLM_PROVIDER': 'openai-compatible',
                'LLM_MODEL': 'file-model',
                'LLM_BASE_URL': 'http://localhost:1234/v1'
            }):
                config = load_configuration(args)
                
                # Verify load_dotenv was called with the file path
                mock_load_dotenv.assert_called_once()
                
                assert config.mongo_uri == 'mongodb://file:27017'
                assert config.mongo_database == 'file_db'
    
    def test_load_configuration_invalid_env_file(self):
        """Test that loading with non-existent env file raises error."""
        args = Namespace(
            env_file='/nonexistent/.env',
            mongo_uri=None,
            mongo_database=None,
            mongo_collection="workflows",
            log_level=None,
            llm_provider=None,
            llm_model=None,
            llm_base_url=None,
            max_concurrent_workflows=None
        )
        
        with pytest.raises(ValueError, match="Environment file not found"):
            load_configuration(args)
    
    def test_load_configuration_validates(self):
        """Test that configuration is validated after loading."""
        args = Namespace(
            env_file=None,
            mongo_uri='',  # Invalid: empty URI
            mongo_database='test_db',
            mongo_collection='workflows',
            log_level=None,
            llm_provider=None,
            llm_model=None,
            llm_base_url=None,
            max_concurrent_workflows=None
        )
        
        with patch.dict('os.environ', {
            'MONGO_URI': '',
            'MONGO_DATABASE': 'test_db',
            'LLM_PROVIDER': 'openai-compatible',
            'LLM_MODEL': 'test-model',
            'LLM_BASE_URL': 'http://localhost:1234/v1'
        }):
            with pytest.raises(ValueError, match="MongoDB URI must be specified"):
                load_configuration(args)


class TestDisplayFunctions:
    """Tests for display functions."""
    
    def test_display_config(self, capsys):
        """Test displaying configuration."""
        config = EngineConfig(
            mongo_uri="mongodb://localhost:27017",
            mongo_database="test_db",
            mongo_collection="workflows",
            llm_config=LLMConfig(
                provider="openai-compatible",
                model="test-model",
                base_url="http://localhost:1234/v1",
                api_key="secret-key",
                temperature=0.7,
                max_tokens=1000
            ),
            log_level="INFO",
            max_concurrent_workflows=10
        )
        
        display_config(config)
        
        captured = capsys.readouterr()
        assert "ADK Workflow Engine Configuration" in captured.out
        assert "mongodb://localhost:27017" in captured.out
        assert "test_db" in captured.out
        assert "workflows" in captured.out
        assert "openai-compatible" in captured.out
        assert "test-model" in captured.out
        assert "http://localhost:1234/v1" in captured.out
        assert "******** (hidden)" in captured.out  # API key should be masked
        assert "INFO" in captured.out
    
    def test_display_version(self, capsys):
        """Test displaying version information."""
        display_version()
        
        captured = capsys.readouterr()
        assert "ADK Workflow Engine" in captured.out
        assert "Google Agent Development Kit" in captured.out


class TestMainFunction:
    """Tests for the main entry point function."""
    
    def test_main_with_version_flag(self, capsys):
        """Test main function with --version flag."""
        with patch('sys.argv', ['workflow_engine', '--version']):
            exit_code = main()
            
            assert exit_code == 0
            captured = capsys.readouterr()
            assert "ADK Workflow Engine" in captured.out
    
    def test_main_with_show_config_flag(self, capsys):
        """Test main function with --show-config flag."""
        with patch('sys.argv', ['workflow_engine', '--show-config']):
            with patch.dict('os.environ', {
                'MONGO_URI': 'mongodb://localhost:27017',
                'MONGO_DATABASE': 'test_db',
                'LLM_PROVIDER': 'openai-compatible',
                'LLM_MODEL': 'test-model',
                'LLM_BASE_URL': 'http://localhost:1234/v1'
            }):
                exit_code = main()
                
                assert exit_code == 0
                captured = capsys.readouterr()
                assert "ADK Workflow Engine Configuration" in captured.out
    
    def test_main_with_invalid_config(self, capsys):
        """Test main function with invalid configuration."""
        with patch('sys.argv', ['workflow_engine', '--mongo-uri', '']):
            with patch.dict('os.environ', {
                'MONGO_URI': '',
                'MONGO_DATABASE': 'test_db',
                'LLM_PROVIDER': 'openai-compatible',
                'LLM_MODEL': 'test-model',
                'LLM_BASE_URL': 'http://localhost:1234/v1'
            }):
                exit_code = main()
                
                assert exit_code == 1
                captured = capsys.readouterr()
                assert "Configuration error" in captured.err
    
    @pytest.mark.asyncio
    async def test_main_runs_engine(self):
        """Test that main function runs the engine."""
        with patch('sys.argv', ['workflow_engine']):
            with patch.dict('os.environ', {
                'MONGO_URI': 'mongodb://localhost:27017',
                'MONGO_DATABASE': 'test_db',
                'LLM_PROVIDER': 'openai-compatible',
                'LLM_MODEL': 'test-model',
                'LLM_BASE_URL': 'http://localhost:1234/v1'
            }):
                with patch('src.workflow_engine.__main__.asyncio.run') as mock_run:
                    # Simulate successful run
                    mock_run.return_value = None
                    
                    exit_code = main()
                    
                    assert exit_code == 0
                    mock_run.assert_called_once()
    
    def test_main_handles_keyboard_interrupt(self, capsys):
        """Test that main handles KeyboardInterrupt gracefully."""
        with patch('sys.argv', ['workflow_engine']):
            with patch.dict('os.environ', {
                'MONGO_URI': 'mongodb://localhost:27017',
                'MONGO_DATABASE': 'test_db',
                'LLM_PROVIDER': 'openai-compatible',
                'LLM_MODEL': 'test-model',
                'LLM_BASE_URL': 'http://localhost:1234/v1'
            }):
                with patch('src.workflow_engine.__main__.asyncio.run') as mock_run:
                    # Simulate KeyboardInterrupt
                    mock_run.side_effect = KeyboardInterrupt()
                    
                    exit_code = main()
                    
                    assert exit_code == 0
                    captured = capsys.readouterr()
                    assert "Shutdown requested" in captured.out


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
