"""Setup script for CORTEX."""

from pathlib import Path
from setuptools import setup, find_packages

setup(
    name="cortex-nanda",
    version="0.1.0",
    description="Python SDK for NANDA & MCP Agents with policy enforcement",
    long_description=open("README.md").read_text() if Path("README.md").exists() else "",
    long_description_content_type="text/markdown",
    author="CORTEX Contributors",
    packages=find_packages(),
    python_requires=">=3.8",
    install_requires=[
        "pyyaml>=6.0",
    ],
    extras_require={
        "observability": [
            "opentelemetry-api>=1.20.0",
            "opentelemetry-sdk>=1.20.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "cortex=cortex.cli:main",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
)

