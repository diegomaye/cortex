"""
CLI tools for CORTEX.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

from cortex.client import CortexClient, AsyncCortexClient
from cortex.config import CortexConfig
from cortex.policy import Policy


def cmd_list_tools(args):
    """List available tools from MCP server."""
    config = CortexConfig.from_yaml(args.config) if args.config else CortexConfig()
    
    with CortexClient(config=config, server_name=args.server) as client:
        tools = client.list_tools()
        
        if args.json:
            print(json.dumps(tools, indent=2))
        else:
            print(f"\nAvailable tools ({len(tools)}):")
            for tool in tools:
                print(f"  - {tool.get('name', 'unknown')}")
                if tool.get('description'):
                    print(f"    {tool['description']}")


def cmd_call_tool(args):
    """Call a tool on MCP server."""
    config = CortexConfig.from_yaml(args.config) if args.config else CortexConfig()
    
    # Parse arguments
    tool_args = {}
    if args.args:
        for arg in args.args:
            if "=" in arg:
                key, value = arg.split("=", 1)
                tool_args[key] = value
            else:
                tool_args[arg] = True
    
    with CortexClient(config=config, server_name=args.server) as client:
        try:
            result = client.call_tool(args.tool, tool_args, redact_output=not args.no_redact)
            
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print("\nTool execution result:")
                if result.get("content"):
                    for item in result["content"]:
                        if item.get("text"):
                            print(item["text"])
        except PermissionError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)


def cmd_list_resources(args):
    """List available resources from MCP server."""
    config = CortexConfig.from_yaml(args.config) if args.config else CortexConfig()
    
    with CortexClient(config=config, server_name=args.server) as client:
        resources = client.list_resources()
        
        if args.json:
            print(json.dumps(resources, indent=2))
        else:
            print(f"\nAvailable resources ({len(resources)}):")
            for resource in resources:
                print(f"  - {resource.get('uri', 'unknown')}")
                if resource.get('name'):
                    print(f"    Name: {resource['name']}")


def cmd_read_resource(args):
    """Read a resource from MCP server."""
    config = CortexConfig.from_yaml(args.config) if args.config else CortexConfig()
    
    with CortexClient(config=config, server_name=args.server) as client:
        try:
            result = client.read_resource(args.uri, redact_output=not args.no_redact)
            
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print("\nResource content:")
                if result.get("contents"):
                    for item in result["contents"]:
                        if item.get("text"):
                            print(item["text"])
        except PermissionError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)


def cmd_audit_log(args):
    """Show audit log."""
    config = CortexConfig.from_yaml(args.config) if args.config else CortexConfig()
    
    with CortexClient(config=config, server_name=args.server) as client:
        log = client.get_audit_log()
        
        if args.json:
            print(json.dumps(log, indent=2))
        else:
            print(f"\nAudit log ({len(log)} entries):")
            for entry in log:
                status = "✓" if entry["allowed"] else "✗"
                print(f"  {status} [{entry['timestamp']}] {entry['action']} - {entry['resource']}")
                if entry.get("reason"):
                    print(f"      Reason: {entry['reason']}")


def cmd_init_config(args):
    """Initialize a new configuration file."""
    config_path = Path(args.output)
    
    if config_path.exists() and not args.force:
        print(f"Error: {config_path} already exists. Use --force to overwrite.", file=sys.stderr)
        sys.exit(1)
    
    # Create default config
    config = CortexConfig()
    config.default_policy = Policy(
        allowed_tools=set(),
        denied_tools=set(),
        rate_limit_per_minute=60,
        rate_limit_per_hour=1000,
        redaction_patterns=[
            r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",  # Credit card
            r"\b\d{3}-\d{2}-\d{4}\b",  # SSN
        ],
    )
    
    config.to_yaml(str(config_path))
    print(f"Created configuration file: {config_path}")


def main():
    parser = argparse.ArgumentParser(description="CORTEX - Python SDK for NANDA & MCP Agents")
    parser.add_argument(
        "--config",
        type=str,
        help="Path to configuration YAML file",
    )
    parser.add_argument(
        "--server",
        type=str,
        required=True,
        help="Name of MCP server to connect to",
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Command to execute")
    
    # List tools
    parser_list_tools = subparsers.add_parser("list-tools", help="List available tools")
    parser_list_tools.add_argument("--json", action="store_true", help="Output as JSON")
    parser_list_tools.set_defaults(func=cmd_list_tools)
    
    # Call tool
    parser_call_tool = subparsers.add_parser("call-tool", help="Call a tool")
    parser_call_tool.add_argument("tool", help="Tool name to call")
    parser_call_tool.add_argument("--args", nargs="*", help="Tool arguments (key=value or key)")
    parser_call_tool.add_argument("--json", action="store_true", help="Output as JSON")
    parser_call_tool.add_argument("--no-redact", action="store_true", help="Disable output redaction")
    parser_call_tool.set_defaults(func=cmd_call_tool)
    
    # List resources
    parser_list_resources = subparsers.add_parser("list-resources", help="List available resources")
    parser_list_resources.add_argument("--json", action="store_true", help="Output as JSON")
    parser_list_resources.set_defaults(func=cmd_list_resources)
    
    # Read resource
    parser_read_resource = subparsers.add_parser("read-resource", help="Read a resource")
    parser_read_resource.add_argument("uri", help="Resource URI to read")
    parser_read_resource.add_argument("--json", action="store_true", help="Output as JSON")
    parser_read_resource.add_argument("--no-redact", action="store_true", help="Disable output redaction")
    parser_read_resource.set_defaults(func=cmd_read_resource)
    
    # Audit log
    parser_audit = subparsers.add_parser("audit-log", help="Show audit log")
    parser_audit.add_argument("--json", action="store_true", help="Output as JSON")
    parser_audit.set_defaults(func=cmd_audit_log)
    
    # Init config
    parser_init = subparsers.add_parser("init-config", help="Initialize configuration file")
    parser_init.add_argument(
        "--output",
        type=str,
        default="cortex.yaml",
        help="Output path for configuration file",
    )
    parser_init.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing file",
    )
    parser_init.set_defaults(func=cmd_init_config)
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    if hasattr(args, "func"):
        args.func(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()

