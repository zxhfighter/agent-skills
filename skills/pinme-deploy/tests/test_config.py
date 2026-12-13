"""Test configuration module."""

import os
import sys
import tempfile
from pathlib import Path

# Add the scripts directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))

from pinme_deploy.config import Config, load_config

def test_config_defaults():
    """Test default configuration values."""
    config = Config()
    assert config.get("build_command") is None
    assert config.get("static_dir") is None
    assert config.get("app_key") is None
    assert config.get("timeout") == 300
    assert config.get("verbose") is False

def test_config_from_file():
    """Test loading configuration from a file."""
    # Create a temporary config file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        f.write('''
        {
            "build_command": "npm run build:prod",
            "static_dir": "dist",
            "app_key": "test-app-key",
            "timeout": 600,
            "verbose": true
        }
        ''')
        config_path = Path(f.name)
    
    try:
        config = Config(config_path)
        assert config.get("build_command") == "npm run build:prod"
        assert config.get("static_dir") == "dist"
        assert config.get("app_key") == "test-app-key"
        assert config.get("timeout") == 600
        assert config.get("verbose") is True
    finally:
        os.unlink(config_path)

def test_config_from_env():
    """Test loading configuration from environment variables."""
    # Set environment variables
    os.environ["PINME_APP_KEY"] = "env-app-key"
    os.environ["PINME_BUILD_COMMAND"] = "yarn build"
    os.environ["PINME_STATIC_DIR"] = "build"
    os.environ["PINME_VERBOSE"] = "true"
    
    try:
        config = Config()
        assert config.get("app_key") == "env-app-key"
        assert config.get("build_command") == "yarn build"
        assert config.get("static_dir") == "build"
        assert config.get("verbose") is True
    finally:
        # Clean up environment variables
        if "PINME_APP_KEY" in os.environ:
            del os.environ["PINME_APP_KEY"]
        if "PINME_BUILD_COMMAND" in os.environ:
            del os.environ["PINME_BUILD_COMMAND"]
        if "PINME_STATIC_DIR" in os.environ:
            del os.environ["PINME_STATIC_DIR"]
        if "PINME_VERBOSE" in os.environ:
            del os.environ["PINME_VERBOSE"]

def test_load_config():
    """Test loading configuration from project directory."""
    # Create a temporary directory
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        
        # Create a .pinme.json file
        config_file = temp_path / ".pinme.json"
        config_file.write_text('''
        {
            "build_command": "npm run build",
            "static_dir": "dist"
        }
        ''')
        
        config = load_config(temp_path)
        assert config.get("build_command") == "npm run build"
        assert config.get("static_dir") == "dist"
