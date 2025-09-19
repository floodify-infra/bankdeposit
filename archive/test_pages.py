#!/usr/bin/env python3
"""
Test script to process just the first 2 pages of results
to verify the complete pipeline works correctly
"""
import os
import sys
import time

# Add the current directory to Python path so we can import from find_inspirations
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the functions from the main script
from find_inspirations import download_video, extract_first_frame, process_video

def test_first_two_pages():
    """Test processing videos from the first 2 pages"""
    print("=== Testing First 2 Pages ===")
    print("This will process videos from the first 2 pages of results")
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
    
    keyword = "core"
    cursor = 0
    search_id = 0
    total_processed = 0
    
    try:
        for page in range(1, 3):  # Process pages 1 and 2
            print(f"\n--- Processing Page {page} ---")
            
            url = f"/api/search/video?keyword={keyword.replace(' ', '%20')}&cursor={cursor}&search_id={search_id}"
            print(f"Search URL: {url}")
            
            conn.request("GET", url, headers=headers)
            res = conn.getresponse()
            
            if res.status != 200:
                print(f"Search API failed with status: {res.status}")
                break
            
            data = res.read()
            print(f"Response status: {res.status}")
            print(f"Response headers: {dict(res.getheaders())}")
            
            try:
                json_data = json.loads(data.decode('utf-8'))
                print(f"Response keys: {list(json_data.keys())}")
                
                if 'item_list' in json_data:
                    items = json_data['item_list']
                    print(f"Found {len(items)} items on page {page}")
                    
                    if not items:
                        print(f"No more items found on page {page}")
                        break
                    
                    # Process each item on this page
                    for i, item in enumerate(items):
                        video_id = item.get('id', f"unknown_{i}")
                        print(f"\nProcessing item {i+1}/{len(items)}: {video_id}")
                        
                        # Process the video
                        result = process_video(item, keyword, video_id)
                        if result:
                            total_processed += 1
                            print(f"✓ Successfully processed video {video_id}")
                        else:
                            print(f"✗ Failed to process video {video_id}")
                        
                        # Add small delay between items
                        time.sleep(0.5)
                    
                    # Update cursor for next page
                    if 'cursor' in json_data:
                        cursor = json_data['cursor']
                        print(f"Next cursor: {cursor}")
                    else:
                        print("No cursor found for next page")
                        break
                        
                    # Add delay between pages
                    if page < 2:
                        print("Waiting 2 seconds before next page...")
                        time.sleep(2)
                        
                else:
                    print(f"No item_list found in response on page {page}")
                    break
                    
            except json.JSONDecodeError:
                print(f"Invalid JSON response on page {page}")
                break
                
    except Exception as e:
        print(f"Error during testing: {e}")
        
    finally:
        conn.close()
    
    print(f"\n=== Test Complete ===")
    print(f"Total videos processed: {total_processed}")
    print(f"Screenshots saved to: static/inspirations/")
    
    if total_processed > 0:
        print("✓ Pipeline is working correctly!")
        print("Check the static/inspirations folder for your screenshots.")
    else:
        print("✗ No videos were processed. Check the logs above for errors.")

if __name__ == "__main__":
    test_first_two_pages()
