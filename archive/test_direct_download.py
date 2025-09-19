#!/usr/bin/env python3
"""
Test script to try direct download of just 2 videos
"""
import os
import sys

# Add the current directory to Python path so we can import from find_inspirations
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the functions from the main script
from find_inspirations import process_video

def test_direct_download():
    """Test direct download of just 2 videos"""
    print("=== Testing Direct Download ===")
    print("This will try to download just 2 videos directly")
    print("=" * 50)
    
    import http.client
    import ssl
    import json
    
    # Create SSL context
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE
    
    conn = http.client.HTTPSConnection("tiktok-api23.p.rapidapi.com", context=ssl_context)
    headers = {
        'x-rapidapi-key': "ee0f5d5023msh193e3f1eba6e7ddp1f7af9jsnea59834fea9a",
        'x-rapidapi-host': "tiktok-api23.p.rapidapi.com"
    }
    
    try:
        # Search for videos
        keyword = "core"
        url = f"/api/search/video?keyword={keyword.replace(' ', '%20')}&cursor=0&search_id=0"
        
        conn.request("GET", url, headers=headers)
        res = conn.getresponse()
        
        if res.status == 200:
            data = res.read()
            json_data = json.loads(data.decode('utf-8'))
            
            if 'item_list' in json_data and json_data['item_list']:
                items = json_data['item_list']
                print(f"Found {len(items)} items, testing first 2")
                
                # Test just the first 2 videos
                for i in range(min(2, len(items))):
                    item = items[i]
                    video_id = item.get('id', f"unknown_{i}")
                    print(f"\n--- Testing Video {i+1}/2: {video_id} ---")
                    
                    # Process the video
                    result = process_video(item, keyword, video_id)
                    if result:
                        print(f"✓ Successfully processed video {video_id}")
                    else:
                        print(f"✗ Failed to process video {video_id}")
                    
                    # Add delay between videos
                    if i < 1:  # Don't sleep after the last video
                        print("Waiting 3 seconds before next video...")
                        import time
                        time.sleep(3)
            else:
                print("No items found in response")
                
    except Exception as e:
        print(f"Error during testing: {e}")
        
    finally:
        conn.close()
    
    print(f"\n=== Test Complete ===")
    print("Check the static/inspirations folder for screenshots.")

if __name__ == "__main__":
    test_direct_download()
