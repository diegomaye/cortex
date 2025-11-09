"""
Configuration management for CORTEX.
"""

import yaml
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass, field, asdict

from cortex.policy import Policy


@dataclass
class MCPConfig:
    """Configuration for an MCP server connection."""
    name: str
    command: Optional[str] = None
    args: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    transport: str = "stdio"  # stdio, sse, or websocket
    url: Optional[str] = None  # For sse/websocket transports


@dataclass
class CortexConfig:
    """Main configuration for CORTEX."""
    
    # MCP server configurations
    mcp_servers: Dict[str, MCPConfig] = field(default_factory=dict)
    
    # Default policy
    default_policy: Optional[Policy] = None
    
    # Server-specific policies
    server_policies: Dict[str, Policy] = field(default_factory=dict)
    
    # TLS/mTLS settings
    tls_enabled: bool = False
    tls_cert_path: Optional[str] = None
    tls_key_path: Optional[str] = None
    tls_ca_path: Optional[str] = None
    
    # Observability
    enable_tracing: bool = True
    enable_logging: bool = True
    log_level: str = "INFO"
    
    @classmethod
    def from_yaml(cls, path: str) -> "CortexConfig":
        """Load configuration from YAML file."""
        with open(path, "r") as f:
            data = yaml.safe_load(f)
        
        config = cls()
        
        # Load MCP servers
        if "mcp_servers" in data:
            for name, server_data in data["mcp_servers"].items():
                config.mcp_servers[name] = MCPConfig(
                    name=name,
                    command=server_data.get("command"),
                    args=server_data.get("args", []),
                    env=server_data.get("env", {}),
                    transport=server_data.get("transport", "stdio"),
                    url=server_data.get("url"),
                )
        
        # Load policies
        if "policies" in data:
            policies_data = data["policies"]
            
            # Default policy
            if "default" in policies_data:
                config.default_policy = cls._load_policy(policies_data["default"])
            
            # Server-specific policies
            if "servers" in policies_data:
                for server_name, policy_data in policies_data["servers"].items():
                    config.server_policies[server_name] = cls._load_policy(policy_data)
        
        # TLS settings
        if "tls" in data:
            tls_data = data["tls"]
            config.tls_enabled = tls_data.get("enabled", False)
            config.tls_cert_path = tls_data.get("cert_path")
            config.tls_key_path = tls_data.get("key_path")
            config.tls_ca_path = tls_data.get("ca_path")
        
        # Observability
        if "observability" in data:
            obs_data = data["observability"]
            config.enable_tracing = obs_data.get("tracing", True)
            config.enable_logging = obs_data.get("logging", True)
            config.log_level = obs_data.get("log_level", "INFO")
        
        return config
    
    @staticmethod
    def _load_policy(data: Dict[str, Any]) -> Policy:
        """Load a Policy from dictionary."""
        return Policy(
            allowed_tools=set(data.get("allowed_tools", [])),
            denied_tools=set(data.get("denied_tools", [])),
            allowed_resources=set(data.get("allowed_resources", [])),
            denied_resources=set(data.get("denied_resources", [])),
            scopes=set(data.get("scopes", [])),
            rate_limit_per_minute=data.get("rate_limit_per_minute"),
            rate_limit_per_hour=data.get("rate_limit_per_hour"),
            redaction_patterns=data.get("redaction_patterns", []),
            max_context_size=data.get("max_context_size"),
            require_authentication=data.get("require_authentication", True),
        )
    
    def to_yaml(self, path: str):
        """Save configuration to YAML file."""
        data = {
            "mcp_servers": {
                name: {
                    "command": server.command,
                    "args": server.args,
                    "env": server.env,
                    "transport": server.transport,
                    "url": server.url,
                }
                for name, server in self.mcp_servers.items()
            },
            "policies": {},
            "tls": {
                "enabled": self.tls_enabled,
                "cert_path": self.tls_cert_path,
                "key_path": self.tls_key_path,
                "ca_path": self.tls_ca_path,
            },
            "observability": {
                "tracing": self.enable_tracing,
                "logging": self.enable_logging,
                "log_level": self.log_level,
            },
        }
        
        if self.default_policy:
            data["policies"]["default"] = self._policy_to_dict(self.default_policy)
        
        if self.server_policies:
            data["policies"]["servers"] = {
                name: self._policy_to_dict(policy)
                for name, policy in self.server_policies.items()
            }
        
        with open(path, "w") as f:
            yaml.dump(data, f, default_flow_style=False)
    
    @staticmethod
    def _policy_to_dict(policy: Policy) -> Dict[str, Any]:
        """Convert Policy to dictionary."""
        return {
            "allowed_tools": list(policy.allowed_tools),
            "denied_tools": list(policy.denied_tools),
            "allowed_resources": list(policy.allowed_resources),
            "denied_resources": list(policy.denied_resources),
            "scopes": list(policy.scopes),
            "rate_limit_per_minute": policy.rate_limit_per_minute,
            "rate_limit_per_hour": policy.rate_limit_per_hour,
            "redaction_patterns": policy.redaction_patterns,
            "max_context_size": policy.max_context_size,
            "require_authentication": policy.require_authentication,
        }

