#!/usr/bin/env python3
"""
Small test script to download just 2 videos to verify the complete pipeline
"""
import os
import sys

# Add the current directory to Python path so we can import from find_inspirations
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the functions from the main script
from find_inspirations import search_and_download_videos

def test_small_download():
    """Test downloading just 2 videos for the 'core' keyword"""
    print("=== Testing Small Download ===")
    print("This will download up to 2 videos for the 'core' keyword")
    print("=" * 50)
    
    # Temporarily modify the max videos for testing
    import find_inspirations
    original_max = find_inspirations.MAX_VIDEOS_PER_KEYWORD
    find_inspirations.MAX_VIDEOS_PER_KEYWORD = 2
    
    try:
        # Test with just one keyword and limited videos
        result = search_and_download_videos("core")
        print(f"\nTest completed! Downloaded {result} videos")
        
        if result > 0:
            print("✓ Pipeline is working! Check the static/inspirations folder for screenshots.")
        else:
            print("✗ No videos were downloaded. Check the logs above for errors.")
            
    finally:
        # Restore original setting
        find_inspirations.MAX_VIDEOS_PER_KEYWORD = original_max

if __name__ == "__main__":
    test_small_download()
