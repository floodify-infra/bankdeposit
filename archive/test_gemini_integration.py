#!/usr/bin/env python3
"""
Test script to verify Gemini integration with existing screenshots
"""
import os
import sys

# Add the current directory to Python path so we can import from find_inspirations
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_gemini_with_existing_screenshots():
    """Test Gemini integration with existing screenshots"""
    print("=== Testing Gemini Integration ===")
    print("This will test prompt generation with existing screenshots")
    print("=" * 50)
    
    # Check if screenshots exist
    screenshots_dir = "static/inspirations"
    if not os.path.exists(screenshots_dir):
        print(f"❌ Screenshots directory not found: {screenshots_dir}")
        return
    
    screenshots = [f for f in os.listdir(screenshots_dir) if f.endswith('.jpg')]
    if not screenshots:
        print(f"❌ No screenshots found in {screenshots_dir}")
        return
    
    print(f"Found {len(screenshots)} screenshots")
    
    # Test with the first screenshot
    test_screenshot = screenshots[0]
    test_path = os.path.join(screenshots_dir, test_screenshot)
    
    print(f"\nTesting with: {test_screenshot}")
    
    # Import the function (this will fail if Gemini API key is not set)
    try:
        from find_inspirations import generate_prompt_from_image
        
        # Extract keyword and video_id from filename
        parts = test_screenshot.replace('.jpg', '').split('_')
        if len(parts) >= 3:
            keyword = parts[0]
            video_id = parts[1]
            
            print(f"Keyword: {keyword}")
            print(f"Video ID: {video_id}")
            
            # Test prompt generation
            print("\nGenerating prompt...")
            prompt = generate_prompt_from_image(test_path, keyword, video_id)
            
            if prompt:
                print(f"✅ Prompt generated successfully!")
                print(f"Prompt: {prompt[:200]}...")
                
                # Test Nano Banana placeholder
                from find_inspirations import generate_image_with_nano_banana
                print("\nTesting Nano Banana placeholder...")
                result = generate_image_with_nano_banana(prompt, keyword, video_id)
                
                if result:
                    print(f"✅ Nano Banana placeholder created: {os.path.basename(result)}")
                else:
                    print("❌ Nano Banana placeholder creation failed")
            else:
                print("❌ Prompt generation failed")
        else:
            print(f"❌ Could not parse filename: {test_screenshot}")
            
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Make sure all dependencies are installed")
    except Exception as e:
        print(f"❌ Error during testing: {e}")
    
    print(f"\n=== Test Complete ===")

if __name__ == "__main__":
    test_gemini_with_existing_screenshots()
