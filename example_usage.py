"""
Example usage of CORTEX SDK.
"""

from cortex import CortexClient, CortexConfig, Policy

# Example 1: Using configuration file
def example_with_config():
    """Example using YAML configuration."""
    config = CortexConfig.from_yaml("cortex.yaml")
    
    with CortexClient(config=config, server_name="my_server") as client:
        # List tools
        tools = client.list_tools()
        print(f"Available tools: {[t['name'] for t in tools]}")
        
        # Call a tool
        result = client.call_tool("read_file", {"path": "example.txt"})
        print(f"Result: {result}")


# Example 2: Using custom policy
def example_with_custom_policy():
    """Example using a custom policy."""
    policy = Policy(
        allowed_tools={"read_file", "list_directory"},
        denied_tools={"delete_file", "write_file"},
        rate_limit_per_minute=30,
        redaction_patterns=[
            r"\b\d{3}-\d{2}-\d{4}\b",  # SSN
        ],
    )
    
    client = CortexClient(policy=policy)
    client.connect("my_server")
    
    try:
        tools = client.list_tools()
        print(f"Available tools: {[t['name'] for t in tools]}")
    finally:
        client.disconnect()


# Example 3: Async usage
async def example_async():
    """Example using async API."""
    from cortex import AsyncCortexClient, CortexConfig
    
    config = CortexConfig.from_yaml("cortex.yaml")
    
    async with AsyncCortexClient(config=config, server_name="my_server") as client:
        tools = await client.list_tools()
        result = await client.call_tool("read_file", {"path": "example.txt"})
        print(f"Result: {result}")


# Example 4: Audit logging
def example_audit_log():
    """Example accessing audit log."""
    config = CortexConfig.from_yaml("cortex.yaml")
    
    with CortexClient(config=config, server_name="my_server") as client:
        # Perform some operations
        client.list_tools()
        client.list_resources()
        
        # Get audit log
        audit_log = client.get_audit_log()
        for entry in audit_log:
            print(f"{entry['timestamp']}: {entry['action']} - {entry['resource']} - {'ALLOWED' if entry['allowed'] else 'DENIED'}")


if __name__ == "__main__":
    print("CORTEX SDK Examples")
    print("=" * 50)
    print("\nNote: These examples require a configured MCP server.")
    print("Run 'cortex init-config' to create a configuration file.")

