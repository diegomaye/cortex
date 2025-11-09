"""
Policy Engine for CORTEX

Defines and enforces policies on MCP server interactions.
"""

import re
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Any, Callable, Tuple
from collections import defaultdict
from datetime import datetime, timedelta


@dataclass
class Policy:
    """Policy configuration for agent interactions."""
    
    # Allow/Deny lists
    allowed_tools: Set[str] = field(default_factory=set)
    denied_tools: Set[str] = field(default_factory=set)
    allowed_resources: Set[str] = field(default_factory=set)
    denied_resources: Set[str] = field(default_factory=set)
    
    # Scopes
    scopes: Set[str] = field(default_factory=set)
    
    # Rate limiting
    rate_limit_per_minute: Optional[int] = None
    rate_limit_per_hour: Optional[int] = None
    
    # Redaction patterns (regex patterns for PII)
    redaction_patterns: List[str] = field(default_factory=list)
    
    # Context-aware settings
    max_context_size: Optional[int] = None
    require_authentication: bool = True
    
    # Custom validation function
    custom_validator: Optional[Callable[[str, Dict[str, Any]], bool]] = None
    
    def __post_init__(self):
        """Compile redaction patterns."""
        self._compiled_patterns = [
            re.compile(pattern) for pattern in self.redaction_patterns
        ]


class PolicyEngine:
    """Engine for enforcing policies on MCP operations."""
    
    def __init__(self, policy: Policy):
        self.policy = policy
        self.request_timestamps: List[datetime] = []
        self._audit_log: List[Dict[str, Any]] = []
    
    def check_tool_access(self, tool_name: str) -> Tuple[bool, Optional[str]]:
        """
        Check if a tool can be accessed.
        
        Returns:
            (allowed, reason) tuple
        """
        # Check deny list first (takes precedence)
        if self.policy.denied_tools:
            if any(
                re.match(pattern, tool_name) 
                for pattern in self.policy.denied_tools
            ):
                return False, f"Tool '{tool_name}' is in deny list"
        
        # Check allow list
        if self.policy.allowed_tools:
            if not any(
                re.match(pattern, tool_name) 
                for pattern in self.policy.allowed_tools
            ):
                return False, f"Tool '{tool_name}' is not in allow list"
        
        # Check custom validator
        if self.policy.custom_validator:
            if not self.policy.custom_validator(tool_name, {"type": "tool"}):
                return False, f"Tool '{tool_name}' failed custom validation"
        
        return True, None
    
    def check_resource_access(self, resource_uri: str) -> Tuple[bool, Optional[str]]:
        """
        Check if a resource can be accessed.
        
        Returns:
            (allowed, reason) tuple
        """
        # Check deny list first
        if self.policy.denied_resources:
            if any(
                re.match(pattern, resource_uri) 
                for pattern in self.policy.denied_resources
            ):
                return False, f"Resource '{resource_uri}' is in deny list"
        
        # Check allow list
        if self.policy.allowed_resources:
            if not any(
                re.match(pattern, resource_uri) 
                for pattern in self.policy.allowed_resources
            ):
                return False, f"Resource '{resource_uri}' is not in allow list"
        
        return True, None
    
    def check_rate_limit(self) -> Tuple[bool, Optional[str]]:
        """
        Check if rate limits are being exceeded.
        
        Returns:
            (allowed, reason) tuple
        """
        now = datetime.now()
        
        # Clean old timestamps
        self.request_timestamps = [
            ts for ts in self.request_timestamps 
            if now - ts < timedelta(hours=1)
        ]
        
        # Check per-minute limit
        if self.policy.rate_limit_per_minute:
            recent_minute = [
                ts for ts in self.request_timestamps
                if now - ts < timedelta(minutes=1)
            ]
            if len(recent_minute) >= self.policy.rate_limit_per_minute:
                return False, f"Rate limit exceeded: {self.policy.rate_limit_per_minute} requests per minute"
        
        # Check per-hour limit
        if self.policy.rate_limit_per_hour:
            recent_hour = [
                ts for ts in self.request_timestamps
                if now - ts < timedelta(hours=1)
            ]
            if len(recent_hour) >= self.policy.rate_limit_per_hour:
                return False, f"Rate limit exceeded: {self.policy.rate_limit_per_hour} requests per hour"
        
        # Record this request
        self.request_timestamps.append(now)
        return True, None
    
    def redact_content(self, content: str) -> str:
        """
        Redact sensitive information from content.
        
        Args:
            content: Content to redact
            
        Returns:
            Redacted content
        """
        redacted = content
        for pattern in self.policy._compiled_patterns:
            redacted = pattern.sub("[REDACTED]", redacted)
        return redacted
    
    def validate_context_size(self, context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Validate context size against policy limits.
        
        Args:
            context: Context dictionary to validate
            
        Returns:
            (allowed, reason) tuple
        """
        if self.policy.max_context_size:
            context_str = str(context)
            if len(context_str) > self.policy.max_context_size:
                return False, f"Context size {len(context_str)} exceeds limit {self.policy.max_context_size}"
        
        return True, None
    
    def log_audit(self, action: str, resource: str, allowed: bool, reason: Optional[str] = None):
        """Log an audit event."""
        self._audit_log.append({
            "timestamp": datetime.now().isoformat(),
            "action": action,
            "resource": resource,
            "allowed": allowed,
            "reason": reason,
        })
    
    def get_audit_log(self) -> List[Dict[str, Any]]:
        """Get audit log entries."""
        return self._audit_log.copy()

