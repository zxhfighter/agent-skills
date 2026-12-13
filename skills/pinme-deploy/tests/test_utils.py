"""Test utility functions."""

import os
import sys
import tempfile
from pathlib import Path

# Add the scripts directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))

from pinme_deploy.utils import find_static_dir

def test_find_static_dir():
    """Test finding static directory."""
    # Create a temporary directory
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        
        # Test case 1: No static directory
        assert find_static_dir(temp_path) is None
        
        # Test case 2: dist directory with index.html
        dist_dir = temp_path / "dist"
        dist_dir.mkdir()
        (dist_dir / "index.html").write_text("<html></html>")
        assert find_static_dir(temp_path) == "dist"
        
        # Test case 3: build directory with index.html (should prioritize dist)
        build_dir = temp_path / "build"
        build_dir.mkdir()
        (build_dir / "index.html").write_text("<html></html>")
        assert find_static_dir(temp_path) == "dist"
        
        # Test case 4: out directory with index.html (should prioritize dist)
        out_dir = temp_path / "out"
        out_dir.mkdir()
        (out_dir / "index.html").write_text("<html></html>")
        assert find_static_dir(temp_path) == "dist"
        
        # Test case 5: public directory with index.html (should prioritize dist)
        public_dir = temp_path / "public"
        public_dir.mkdir()
        (public_dir / "index.html").write_text("<html></html>")
        assert find_static_dir(temp_path) == "dist"
        
        # Test case 6: Remove dist, should find build
        import shutil
        shutil.rmtree(dist_dir)
        assert find_static_dir(temp_path) == "build"
