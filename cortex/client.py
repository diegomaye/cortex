"""
CORTEX Client for MCP server interactions with policy enforcement.
"""

import json
import logging
import subprocess
import asyncio
from typing import Dict, List, Optional, Any, AsyncIterator
from pathlib import Path

from cortex.policy import Policy, PolicyEngine
from cortex.config import CortexConfig, MCPConfig


logger = logging.getLogger(__name__)


class CortexClient:
    """
    Client for interacting with MCP servers with policy enforcement.
    
    Supports both sync and async operations.
    """
    
    def __init__(
        self,
        config: Optional[CortexConfig] = None,
        policy: Optional[Policy] = None,
        server_name: Optional[str] = None,
    ):
        """
        Initialize CORTEX client.
        
        Args:
            config: CORTEX configuration (optional)
            policy: Policy to enforce (optional, uses config default if not provided)
            server_name: Name of MCP server to connect to (if using config)
        """
        self.config = config or CortexConfig()
        self.server_name = server_name
        
        # Determine which policy to use
        if policy:
            self.policy = policy
        elif server_name and server_name in self.config.server_policies:
            self.policy = self.config.server_policies[server_name]
        elif self.config.default_policy:
            self.policy = self.config.default_policy
        else:
            # Default permissive policy
            self.policy = Policy()
        
        self.policy_engine = PolicyEngine(self.policy)
        
        # MCP server process
        self._process: Optional[subprocess.Popen] = None
        self._server_config: Optional[MCPConfig] = None
        
        # Setup logging
        if self.config.enable_logging:
            logging.basicConfig(
                level=getattr(logging, self.config.log_level),
                format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            )
    
    def connect(self, server_name: Optional[str] = None):
        """
        Connect to an MCP server.
        
        Args:
            server_name: Name of server from config (uses instance server_name if not provided)
        """
        name = server_name or self.server_name
        if not name:
            raise ValueError("server_name must be provided")
        
        if name not in self.config.mcp_servers:
            raise ValueError(f"Server '{name}' not found in configuration")
        
        self._server_config = self.config.mcp_servers[name]
        
        if self._server_config.transport != "stdio":
            raise NotImplementedError(f"Transport '{self._server_config.transport}' not yet implemented")
        
        # Start MCP server process
        cmd = [self._server_config.command] + self._server_config.args
        env = {**self._server_config.env}
        
        self._process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            text=True,
        )
        
        logger.info(f"Connected to MCP server: {name}")
    
    def disconnect(self):
        """Disconnect from MCP server."""
        if self._process:
            self._process.terminate()
            self._process.wait()
            self._process = None
            logger.info("Disconnected from MCP server")
    
    def _send_request(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Send a JSON-RPC request to the MCP server."""
        if not self._process:
            raise RuntimeError("Not connected to MCP server")
        
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params or {},
        }
        
        request_str = json.dumps(request) + "\n"
        self._process.stdin.write(request_str)
        self._process.stdin.flush()
        
        # Read response
        response_line = self._process.stdout.readline()
        response = json.loads(response_line)
        
        if "error" in response:
            raise RuntimeError(f"MCP error: {response['error']}")
        
        return response.get("result", {})
    
    def list_tools(self) -> List[Dict[str, Any]]:
        """
        List available tools from the MCP server.
        
        Returns:
            List of tool definitions
        """
        if not self._process:
            self.connect()
        
        # Check rate limit
        allowed, reason = self.policy_engine.check_rate_limit()
        if not allowed:
            self.policy_engine.log_audit("list_tools", "tools", False, reason)
            raise PermissionError(reason)
        
        result = self._send_request("tools/list", {})
        tools = result.get("tools", [])
        
        # Filter tools based on policy
        filtered_tools = []
        for tool in tools:
            tool_name = tool.get("name", "")
            allowed, reason = self.policy_engine.check_tool_access(tool_name)
            if allowed:
                filtered_tools.append(tool)
            else:
                self.policy_engine.log_audit("list_tools", tool_name, False, reason)
        
        self.policy_engine.log_audit("list_tools", "tools", True)
        return filtered_tools
    
    def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        redact_output: bool = True,
    ) -> Dict[str, Any]:
        """
        Call a tool on the MCP server.
        
        Args:
            tool_name: Name of the tool to call
            arguments: Arguments to pass to the tool
            redact_output: Whether to redact sensitive information from output
            
        Returns:
            Tool execution result
        """
        if not self._process:
            self.connect()
        
        # Check tool access
        allowed, reason = self.policy_engine.check_tool_access(tool_name)
        if not allowed:
            self.policy_engine.log_audit("call_tool", tool_name, False, reason)
            raise PermissionError(f"Cannot access tool '{tool_name}': {reason}")
        
        # Check rate limit
        allowed, reason = self.policy_engine.check_rate_limit()
        if not allowed:
            self.policy_engine.log_audit("call_tool", tool_name, False, reason)
            raise PermissionError(reason)
        
        # Validate context size
        context = {"tool": tool_name, "arguments": arguments}
        allowed, reason = self.policy_engine.validate_context_size(context)
        if not allowed:
            self.policy_engine.log_audit("call_tool", tool_name, False, reason)
            raise PermissionError(reason)
        
        # Call tool
        result = self._send_request("tools/call", {
            "name": tool_name,
            "arguments": arguments,
        })
        
        # Redact output if requested
        if redact_output and result.get("content"):
            for item in result.get("content", []):
                if "text" in item:
                    item["text"] = self.policy_engine.redact_content(item["text"])
        
        self.policy_engine.log_audit("call_tool", tool_name, True)
        return result
    
    def list_resources(self) -> List[Dict[str, Any]]:
        """
        List available resources from the MCP server.
        
        Returns:
            List of resource definitions
        """
        if not self._process:
            self.connect()
        
        # Check rate limit
        allowed, reason = self.policy_engine.check_rate_limit()
        if not allowed:
            self.policy_engine.log_audit("list_resources", "resources", False, reason)
            raise PermissionError(reason)
        
        result = self._send_request("resources/list", {})
        resources = result.get("resources", [])
        
        # Filter resources based on policy
        filtered_resources = []
        for resource in resources:
            resource_uri = resource.get("uri", "")
            allowed, reason = self.policy_engine.check_resource_access(resource_uri)
            if allowed:
                filtered_resources.append(resource)
            else:
                self.policy_engine.log_audit("list_resources", resource_uri, False, reason)
        
        self.policy_engine.log_audit("list_resources", "resources", True)
        return filtered_resources
    
    def read_resource(
        self,
        resource_uri: str,
        redact_output: bool = True,
    ) -> Dict[str, Any]:
        """
        Read a resource from the MCP server.
        
        Args:
            resource_uri: URI of the resource to read
            redact_output: Whether to redact sensitive information from output
            
        Returns:
            Resource content
        """
        if not self._process:
            self.connect()
        
        # Check resource access
        allowed, reason = self.policy_engine.check_resource_access(resource_uri)
        if not allowed:
            self.policy_engine.log_audit("read_resource", resource_uri, False, reason)
            raise PermissionError(f"Cannot access resource '{resource_uri}': {reason}")
        
        # Check rate limit
        allowed, reason = self.policy_engine.check_rate_limit()
        if not allowed:
            self.policy_engine.log_audit("read_resource", resource_uri, False, reason)
            raise PermissionError(reason)
        
        # Read resource
        result = self._send_request("resources/read", {
            "uri": resource_uri,
        })
        
        # Redact output if requested
        if redact_output and result.get("contents"):
            for item in result.get("contents", []):
                if "text" in item:
                    item["text"] = self.policy_engine.redact_content(item["text"])
        
        self.policy_engine.log_audit("read_resource", resource_uri, True)
        return result
    
    def get_audit_log(self) -> List[Dict[str, Any]]:
        """Get audit log of all policy decisions."""
        return self.policy_engine.get_audit_log()
    
    def __enter__(self):
        """Context manager entry."""
        if self.server_name:
            self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()


class AsyncCortexClient:
    """
    Async version of CortexClient for async/await usage.
    """
    
    def __init__(
        self,
        config: Optional[CortexConfig] = None,
        policy: Optional[Policy] = None,
        server_name: Optional[str] = None,
    ):
        self.sync_client = CortexClient(config, policy, server_name)
    
    async def connect(self, server_name: Optional[str] = None):
        """Connect to MCP server (async)."""
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self.sync_client.connect, server_name)
    
    async def disconnect(self):
        """Disconnect from MCP server (async)."""
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self.sync_client.disconnect)
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """List available tools (async)."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.sync_client.list_tools)
    
    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        redact_output: bool = True,
    ) -> Dict[str, Any]:
        """Call a tool (async)."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self.sync_client.call_tool,
            tool_name,
            arguments,
            redact_output,
        )
    
    async def list_resources(self) -> List[Dict[str, Any]]:
        """List available resources (async)."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.sync_client.list_resources)
    
    async def read_resource(
        self,
        resource_uri: str,
        redact_output: bool = True,
    ) -> Dict[str, Any]:
        """Read a resource (async)."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self.sync_client.read_resource,
            resource_uri,
            redact_output,
        )
    
    async def get_audit_log(self) -> List[Dict[str, Any]]:
        """Get audit log (async)."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.sync_client.get_audit_log)
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.disconnect()

