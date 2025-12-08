"""
Tests for ContentFilter class.

Validates: Requirements 6.2, 6.3, 17.1, 17.2, 17.3, 17.4, 17.5
"""

import pytest
from src.workflow_engine.content_filter import ContentFilter


class TestContentFilter:
    """Test suite for ContentFilter functionality."""
    
    def test_init_with_empty_config(self):
        """Test ContentFilter initialization with empty config."""
        filter = ContentFilter()
        assert filter.forbidden_keywords == []
        assert filter.forbidden_patterns == []
        assert filter.sanitization_rules == {}
        assert not filter.is_enabled()
    
    def test_init_with_policy_config(self):
        """Test ContentFilter initialization with policy configuration."""
        config = {
            "forbidden_keywords": ["spam", "malware"],
            "forbidden_patterns": [r"\d{3}-\d{2}-\d{4}"],  # SSN pattern
            "sanitization_rules": {"password": "[REDACTED]"},
            "borderline_keywords": ["suspicious"],
            "mask_patterns": [r"\b\d{16}\b"]  # Credit card pattern
        }
        filter = ContentFilter(config)
        
        assert filter.forbidden_keywords == ["spam", "malware"]
        assert filter.forbidden_patterns == [r"\d{3}-\d{2}-\d{4}"]
        assert filter.sanitization_rules == {"password": "[REDACTED]"}
        assert filter.borderline_keywords == ["suspicious"]
        assert filter.mask_patterns == [r"\b\d{16}\b"]
        assert filter.is_enabled()
    
    def test_check_prompt_empty(self):
        """Test check_prompt with empty prompt."""
        filter = ContentFilter()
        is_valid, error = filter.check_prompt("")
        assert is_valid is True
        assert error is None
    
    def test_check_prompt_valid(self):
        """Test check_prompt with valid prompt."""
        config = {"forbidden_keywords": ["spam", "malware"]}
        filter = ContentFilter(config)
        
        is_valid, error = filter.check_prompt("This is a normal prompt")
        assert is_valid is True
        assert error is None
    
    def test_check_prompt_forbidden_keyword(self):
        """Test check_prompt with forbidden keyword."""
        config = {"forbidden_keywords": ["spam", "malware"]}
        filter = ContentFilter(config)
        
        is_valid, error = filter.check_prompt("This contains spam content")
        assert is_valid is False
        assert "spam" in error
        assert "forbidden keyword" in error
    
    def test_check_prompt_forbidden_keyword_case_insensitive(self):
        """Test check_prompt is case-insensitive for keywords."""
        config = {"forbidden_keywords": ["SPAM"]}
        filter = ContentFilter(config)
        
        is_valid, error = filter.check_prompt("This contains spam content")
        assert is_valid is False
        assert "SPAM" in error
    
    def test_check_prompt_forbidden_pattern(self):
        """Test check_prompt with forbidden pattern."""
        config = {"forbidden_patterns": [r"\d{3}-\d{2}-\d{4}"]}  # SSN pattern
        filter = ContentFilter(config)
        
        is_valid, error = filter.check_prompt("My SSN is 123-45-6789")
        assert is_valid is False
        assert "forbidden pattern" in error
        assert "123-45-6789" in error
    
    def test_check_prompt_borderline_keyword(self):
        """Test check_prompt with borderline keyword (should pass with warning)."""
        config = {"borderline_keywords": ["suspicious"]}
        filter = ContentFilter(config)
        
        is_valid, error = filter.check_prompt("This is suspicious behavior")
        assert is_valid is True  # Borderline content is allowed
        assert error is None
    
    def test_sanitize_response_empty(self):
        """Test sanitize_response with empty response."""
        filter = ContentFilter()
        result = filter.sanitize_response("")
        assert result == ""
    
    def test_sanitize_response_no_rules(self):
        """Test sanitize_response with no sanitization rules."""
        filter = ContentFilter()
        response = "This is a normal response"
        result = filter.sanitize_response(response)
        assert result == response
    
    def test_sanitize_response_with_rules(self):
        """Test sanitize_response with sanitization rules."""
        config = {
            "sanitization_rules": {
                "password": "[REDACTED]",
                "secret": "[HIDDEN]"
            }
        }
        filter = ContentFilter(config)
        
        response = "Your password is 12345 and the secret is xyz"
        result = filter.sanitize_response(response)
        
        assert "password" not in result
        assert "[REDACTED]" in result
        assert "secret" not in result
        assert "[HIDDEN]" in result
    
    def test_sanitize_response_with_mask_patterns(self):
        """Test sanitize_response with mask patterns."""
        config = {
            "mask_patterns": [r"\b\d{16}\b"]  # Credit card pattern
        }
        filter = ContentFilter(config)
        
        response = "Card number: 1234567890123456"
        result = filter.sanitize_response(response)
        
        assert "1234567890123456" not in result
        assert "[REDACTED]" in result
    
    def test_sanitize_response_multiple_occurrences(self):
        """Test sanitize_response with multiple occurrences."""
        config = {
            "sanitization_rules": {"password": "[REDACTED]"}
        }
        filter = ContentFilter(config)
        
        response = "password is password and password again"
        result = filter.sanitize_response(response)
        
        assert result.count("[REDACTED]") == 3
        assert "password" not in result
    
    def test_is_enabled_with_no_rules(self):
        """Test is_enabled returns False when no rules configured."""
        filter = ContentFilter()
        assert not filter.is_enabled()
    
    def test_is_enabled_with_rules(self):
        """Test is_enabled returns True when rules are configured."""
        config = {"forbidden_keywords": ["spam"]}
        filter = ContentFilter(config)
        assert filter.is_enabled()
    
    def test_get_policy_summary(self):
        """Test get_policy_summary returns correct counts."""
        config = {
            "forbidden_keywords": ["spam", "malware"],
            "forbidden_patterns": [r"\d{3}-\d{2}-\d{4}"],
            "sanitization_rules": {"password": "[REDACTED]", "secret": "[HIDDEN]"},
            "borderline_keywords": ["suspicious"],
            "mask_patterns": [r"\b\d{16}\b"]
        }
        filter = ContentFilter(config)
        
        summary = filter.get_policy_summary()
        
        assert summary["forbidden_keywords_count"] == 2
        assert summary["forbidden_patterns_count"] == 1
        assert summary["sanitization_rules_count"] == 2
        assert summary["borderline_keywords_count"] == 1
        assert summary["mask_patterns_count"] == 1
        assert summary["is_enabled"] is True
    
    def test_check_prompt_logs_decisions(self, caplog):
        """Test that check_prompt logs filtering decisions."""
        config = {"forbidden_keywords": ["spam"]}
        filter = ContentFilter(config)
        
        with caplog.at_level("WARNING"):
            filter.check_prompt("This contains spam")
        
        assert "Content policy violation" in caplog.text
        assert "spam" in caplog.text
    
    def test_sanitize_response_logs_modifications(self, caplog):
        """Test that sanitize_response logs modifications."""
        config = {"sanitization_rules": {"password": "[REDACTED]"}}
        filter = ContentFilter(config)
        
        with caplog.at_level("INFO"):
            filter.sanitize_response("Your password is 12345")
        
        assert "Response sanitized" in caplog.text
