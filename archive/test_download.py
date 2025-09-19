#!/usr/bin/env python3
"""
Test script to verify TikTok API connection and basic functionality
"""
import http.client
import ssl
import json
import requests

# Create SSL context that doesn't verify certificates (for development/testing)
ssl_context = ssl.create_default_context()
ssl_context.check_hostname = False
ssl_context.verify_mode = ssl.CERT_NONE

def test_search_api():
    """Test the search API to see what the response looks like"""
    print("=== Testing TikTok Search API ===")
    
    conn = http.client.HTTPSConnection("tiktok-api23.p.rapidapi.com", context=ssl_context)
    headers = {
        'x-rapidapi-key': "ee0f5d5023msh193e3f1eba6e7ddp1f7af9jsnea59834fea9a",
        'x-rapidapi-host': "tiktok-api23.p.rapidapi.com"
    }
    
    try:
        # Test search with a simple keyword
        keyword = "core"
        url = f"/api/search/video?keyword={keyword}&cursor=0&search_id=0"
        print(f"Testing search URL: {url}")
        
        conn.request("GET", url, headers=headers)
        res = conn.getresponse()
        
        print(f"Status: {res.status}")
        
        if res.status == 200:
            data = res.read()
            try:
                json_data = json.loads(data.decode('utf-8'))
                print("✓ Search API working!")
                print(f"Response keys: {list(json_data.keys())}")
                
                if 'item_list' in json_data:
                    items = json_data['item_list']
                    print(f"Found {len(items)} items")
                    
                    if items:
                        # Show structure of first item
                        first_item = items[0]
                        print(f"\nFirst item structure:")
                        print(f"Keys: {list(first_item.keys())}")
                        
                        # Check for video information
                        if 'video' in first_item:
                            video = first_item['video']
                            print(f"Video keys: {list(video.keys())}")
                            
                            if 'play_addr' in video:
                                play_addr = video['play_addr']
                                print(f"Play addr keys: {list(play_addr.keys())}")
                                
                                if 'url_list' in play_addr:
                                    url_list = play_addr['url_list']
                                    print(f"URL list: {url_list[:2]}...")  # Show first 2 URLs
                            
                            if 'download_addr' in video:
                                download_addr = video['download_addr']
                                print(f"Download addr keys: {list(download_addr.keys())}")
                                
                                if 'url_list' in download_addr:
                                    url_list = download_addr['url_list']
                                    print(f"Download URL list: {url_list[:2]}...")
                        
                        # Show other potential URL fields
                        if 'share_url' in first_item:
                            print(f"Share URL: {first_item['share_url'][:100]}...")
                        
                        if 'desc' in first_item:
                            desc = first_item['desc']
                            print(f"Description: {desc[:100]}...")
                        
                        # Show the full structure for debugging
                        print(f"\nFull first item structure (first level):")
                        for key, value in first_item.items():
                            if isinstance(value, dict):
                                print(f"  {key}: {list(value.keys())}")
                            elif isinstance(value, list):
                                print(f"  {key}: [{len(value)} items]")
                            else:
                                print(f"  {key}: {str(value)[:100]}...")
                    else:
                        print("No items found in response")
                        
            except json.JSONDecodeError as e:
                print(f"✗ Invalid JSON response: {e}")
                print(f"Raw response: {data.decode('utf-8')[:200]}...")
        else:
            print(f"✗ Search API failed with status: {res.status}")
            data = res.read()
            print(f"Error response: {data.decode('utf-8')}")
            
    except Exception as e:
        print(f"✗ Error testing search API: {e}")
        
    finally:
        conn.close()

def test_download_api():
    """Test the download API with a sample TikTok URL"""
    print("\n=== Testing TikTok Download API ===")
    
    # This is a sample TikTok URL - you might need to replace it with a real one
    sample_url = "https://www.tiktok.com/@taylorswift/video/7288965373704064286"
    
    conn = http.client.HTTPSConnection("tiktok-api23.p.rapidapi.com", context=ssl_context)
    headers = {
        'x-rapidapi-key': "ee0f5d5023msh193e3f1eba6e7ddp1f7af9jsnea59834fea9a",
        'x-rapidapi-host': "tiktok-api23.p.rapidapi.com"
    }
    
    try:
        # Encode the URL
        encoded_url = requests.utils.quote(sample_url, safe='')
        download_url = f"/api/download/video?url={encoded_url}"
        
        print(f"Testing download URL: {download_url}")
        
        conn.request("GET", download_url, headers=headers)
        res = conn.getresponse()
        
        print(f"Status: {res.status}")
        
        if res.status == 200:
            data = res.read()
            try:
                json_data = json.loads(data.decode('utf-8'))
                print("✓ Download API working!")
                print(f"Response keys: {list(json_data.keys())}")
                
                if 'data' in json_data:
                    data_keys = list(json_data['data'].keys())
                    print(f"Data keys: {data_keys}")
                    
                    if 'video_data' in json_data['data']:
                        video_data = json_data['data']['video_data']
                        print(f"Video data keys: {list(video_data.keys())}")
                        
                        if 'nwm_video_url' in video_data:
                            nwm_url = video_data['nwm_video_url']
                            print(f"NWM video URL: {nwm_url[:100]}...")
                        else:
                            print("No 'nwm_video_url' found")
                            
            except json.JSONDecodeError as e:
                print(f"✗ Invalid JSON response: {e}")
                print(f"Raw response: {data.decode('utf-8')[:200]}...")
        else:
            print(f"✗ Download API failed with status: {res.status}")
            data = res.read()
            print(f"Error response: {data.decode('utf-8')}")
            
    except Exception as e:
        print(f"✗ Error testing download API: {e}")
        
    finally:
        conn.close()

def test_directories():
    """Test if required directories exist and are writable"""
    print("\n=== Testing Directory Access ===")
    
    import os
    
    directories = [
        "static/inspirations",
        "tmp/tiktok_videos"
    ]
    
    for directory in directories:
        if os.path.exists(directory):
            print(f"✓ Directory exists: {directory}")
            
            # Test if writable
            test_file = os.path.join(directory, "test_write.tmp")
            try:
                with open(test_file, 'w') as f:
                    f.write("test")
                os.remove(test_file)
                print(f"✓ Directory writable: {directory}")
            except Exception as e:
                print(f"✗ Directory not writable: {directory} - {e}")
        else:
            print(f"✗ Directory missing: {directory}")

if __name__ == "__main__":
    print("TikTok API Test Script")
    print("=" * 50)
    
    test_directories()
    test_search_api()
    test_download_api()
    
    print("\n" + "=" * 50)
    print("Test completed!")
