"""
Content Filter module for validating prompts and sanitizing responses.

This module implements the ContentFilter class that provides:
- check_prompt() method for policy validation
- sanitize_response() method for content cleaning
- Configurable policy rules (forbidden keywords, patterns)
- Logging for filtering decisions

Validates: Requirements 6.2, 6.3, 17.1, 17.2, 17.3, 17.4, 17.5
"""

import logging
import re
from typing import Optional, Dict, Any, List


logger = logging.getLogger(__name__)


class ContentFilter:
    """
    Content filtering implementation for prompt validation and response sanitization.
    
    The ContentFilter provides:
    - Prompt validation against content policies
    - Response sanitization to remove inappropriate content
    - Configurable policy rules including forbidden keywords and patterns
    - Comprehensive logging of all filtering decisions
    
    Validates: Requirements 6.2, 6.3, 17.1, 17.2, 17.3, 17.4, 17.5
    """
    
    def __init__(self, policy_config: Optional[Dict[str, Any]] = None):
        """
        Initialize the content filter with policy configuration.
        
        Requirement 17.1: Check prompts against content policy
        Requirement 17.4: Log all filtering decisions
        
        Args:
            policy_config: Dictionary of content policy rules containing:
                - forbidden_keywords: List of keywords that trigger rejection
                - forbidden_patterns: List of regex patterns that trigger rejection
                - sanitization_rules: Dict mapping patterns to replacements
                - borderline_keywords: List of keywords that trigger modification
                - mask_patterns: List of patterns to mask in responses
        """
        self.policy_config = policy_config or {}
        self.logger = logging.getLogger(f"{__name__}.ContentFilter")
        
        # Extract policy rules with defaults
        self.forbidden_keywords: List[str] = self.policy_config.get("forbidden_keywords", [])
        self.forbidden_patterns: List[str] = self.policy_config.get("forbidden_patterns", [])
        self.sanitization_rules: Dict[str, str] = self.policy_config.get("sanitization_rules", {})
        self.borderline_keywords: List[str] = self.policy_config.get("borderline_keywords", [])
        self.mask_patterns: List[str] = self.policy_config.get("mask_patterns", [])
        
        # Compile regex patterns for efficiency
        self._compiled_forbidden_patterns = [
            re.compile(pattern, re.IGNORECASE) 
            for pattern in self.forbidden_patterns
        ]
        self._compiled_mask_patterns = [
            re.compile(pattern, re.IGNORECASE) 
            for pattern in self.mask_patterns
        ]
        
        self.logger.info(
            f"ContentFilter initialized with "
            f"{len(self.forbidden_keywords)} forbidden keywords, "
            f"{len(self.forbidden_patterns)} forbidden patterns, "
            f"{len(self.borderline_keywords)} borderline keywords"
        )
    
    def check_prompt(self, prompt: str) -> tuple[bool, Optional[str]]:
        """
        Check prompt against content policy and validate for appropriateness.
        
        Requirement 6.2: Validate prompt against content policies
        Requirement 17.1: Check prompts against content policy
        Requirement 17.2: Reject requests with clear error messages
        Requirement 17.3: Modify prompts to remove problematic content (borderline cases)
        Requirement 17.4: Log all filtering decisions
        
        This method performs multi-level validation:
        1. Checks for forbidden keywords (immediate rejection)
        2. Checks for forbidden patterns using regex (immediate rejection)
        3. Checks for borderline keywords (modification suggested)
        
        Args:
            prompt: Prompt text to validate
            
        Returns:
            Tuple of (is_valid, error_message) where:
                - is_valid: True if prompt passes validation, False otherwise
                - error_message: None if valid, descriptive error message if invalid
        """
        if not prompt:
            self.logger.debug("Empty prompt provided, allowing by default")
            return True, None
        
        prompt_lower = prompt.lower()
        
        # Check forbidden keywords
        # Requirement 17.1: Check prompts against content policy
        for keyword in self.forbidden_keywords:
            if keyword.lower() in prompt_lower:
                error_msg = f"Prompt contains forbidden keyword: '{keyword}'"
                # Requirement 17.4: Log all filtering decisions
                self.logger.warning(
                    f"Content policy violation - {error_msg} "
                    f"(prompt length: {len(prompt)} chars)"
                )
                # Requirement 17.2: Reject with clear error message
                return False, error_msg
        
        # Check forbidden patterns using compiled regex
        # Requirement 17.1: Check prompts against content policy
        for i, pattern in enumerate(self._compiled_forbidden_patterns):
            match = pattern.search(prompt)
            if match:
                error_msg = (
                    f"Prompt matches forbidden pattern: '{self.forbidden_patterns[i]}' "
                    f"(matched: '{match.group()}')"
                )
                # Requirement 17.4: Log all filtering decisions
                self.logger.warning(
                    f"Content policy violation - {error_msg} "
                    f"(prompt length: {len(prompt)} chars)"
                )
                # Requirement 17.2: Reject with clear error message
                return False, error_msg
        
        # Check borderline keywords (these suggest modification rather than rejection)
        # Requirement 17.3: Modify prompts to remove problematic content
        borderline_found = []
        for keyword in self.borderline_keywords:
            if keyword.lower() in prompt_lower:
                borderline_found.append(keyword)
        
        if borderline_found:
            # Requirement 17.4: Log all filtering decisions
            self.logger.info(
                f"Borderline content detected: {borderline_found}. "
                f"Consider modifying prompt. Allowing with warning."
            )
            # For borderline content, we allow but log
            # In production, you might want to return a modified prompt
        
        # Prompt is valid
        # Requirement 17.4: Log all filtering decisions
        self.logger.debug(
            f"Prompt passed content policy validation "
            f"(length: {len(prompt)} chars)"
        )
        return True, None
    
    def sanitize_response(self, response: str) -> str:
        """
        Sanitize response by removing or masking inappropriate content.
        
        Requirement 6.3: Modify or reject requests with policy violations
        Requirement 17.3: Modify content to remove problematic content
        Requirement 17.4: Log all filtering decisions
        
        This method applies multiple sanitization strategies:
        1. Applies configured sanitization rules (string replacement)
        2. Masks sensitive patterns using regex
        3. Logs all modifications made
        
        Args:
            response: Response text to sanitize
            
        Returns:
            Sanitized response text with inappropriate content removed or masked
        """
        if not response:
            return response
        
        sanitized = response
        modifications_made = []
        
        # Apply sanitization rules (simple string replacement)
        # Requirement 17.3: Modify content to remove problematic content
        for pattern, replacement in self.sanitization_rules.items():
            if pattern in sanitized:
                count = sanitized.count(pattern)
                sanitized = sanitized.replace(pattern, replacement)
                modifications_made.append(
                    f"Replaced '{pattern}' with '{replacement}' ({count} occurrences)"
                )
        
        # Mask sensitive patterns using regex
        # Requirement 17.3: Modify content to remove problematic content
        for i, pattern in enumerate(self._compiled_mask_patterns):
            matches = pattern.findall(sanitized)
            if matches:
                sanitized = pattern.sub("[REDACTED]", sanitized)
                modifications_made.append(
                    f"Masked pattern '{self.mask_patterns[i]}' "
                    f"({len(matches)} occurrences)"
                )
        
        # Log sanitization results
        # Requirement 17.4: Log all filtering decisions
        if modifications_made:
            self.logger.info(
                f"Response sanitized: {len(modifications_made)} modifications made"
            )
            for modification in modifications_made:
                self.logger.debug(f"  - {modification}")
        else:
            self.logger.debug(
                f"Response sanitization: no modifications needed "
                f"(length: {len(response)} chars)"
            )
        
        return sanitized
    
    def is_enabled(self) -> bool:
        """
        Check if content filtering is enabled.
        
        Requirement 17.5: Skip filtering when disabled
        
        Returns:
            True if any filtering rules are configured, False otherwise
        """
        has_rules = (
            len(self.forbidden_keywords) > 0 or
            len(self.forbidden_patterns) > 0 or
            len(self.sanitization_rules) > 0 or
            len(self.borderline_keywords) > 0 or
            len(self.mask_patterns) > 0
        )
        return has_rules
    
    def get_policy_summary(self) -> Dict[str, Any]:
        """
        Get a summary of the current content policy configuration.
        
        Returns:
            Dictionary containing counts of each policy rule type
        """
        return {
            "forbidden_keywords_count": len(self.forbidden_keywords),
            "forbidden_patterns_count": len(self.forbidden_patterns),
            "sanitization_rules_count": len(self.sanitization_rules),
            "borderline_keywords_count": len(self.borderline_keywords),
            "mask_patterns_count": len(self.mask_patterns),
            "is_enabled": self.is_enabled()
        }
