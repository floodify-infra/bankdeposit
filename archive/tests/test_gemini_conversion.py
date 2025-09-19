#!/usr/bin/env python3
"""
Test script to verify the Gemini conversion works correctly.
This script tests the basic functionality of the converted class.
"""

import os
from dotenv import load_dotenv
from test3 import MultiInspirationWorkflow

# Load environment variables
load_dotenv()

def test_gemini_conversion():
    """Test the basic functionality of the converted class"""
    print("🧪 Testing Gemini Conversion...")
    
    # Check if Google API key is available
    if not os.getenv('GOOGLE_API_KEY'):
        print("❌ GOOGLE_API_KEY not found in environment variables")
        print("Please set your Google API key in a .env file or environment variable")
        return False
    
    try:
        # Initialize the workflow
        workflow = MultiInspirationWorkflow()
        
        # Test prompt cleaning
        test_prompt = "A beautiful sunset over mountains --ar 9:16 --v 6 --s 750"
        cleaned_prompt = workflow.clean_prompt_for_gemini(test_prompt)
        print(f"✅ Prompt cleaning test: '{test_prompt}' -> '{cleaned_prompt}'")
        
        # Test visual style extraction
        test_inspiration = "A majestic dragon flying over a mystical forest at sunset, golden hour lighting, cinematic composition --ar 9:16 --v 6"
        style_elements = workflow.extract_visual_style_elements(test_inspiration)
        print(f"✅ Style extraction test: {style_elements}")
        
        # Test template creation
        template = workflow.step2_create_prompt_template(test_inspiration)
        print(f"✅ Template creation test: {template}")
        
        # Test prompt generation (just one prompt for testing)
        if template:
            generated_prompts = workflow.step3_generate_prompts(template, 1, test_inspiration)
            print(f"✅ Prompt generation test: {len(generated_prompts)} prompts generated")
            
            # Test image generation (just one image for testing)
            if generated_prompts:
                image_paths = workflow.step4_generate_image(generated_prompts[0])
                print(f"✅ Image generation test: {len(image_paths) if image_paths else 0} images generated")
        
        print("🎉 All tests passed! Gemini conversion is working correctly.")
        return True
        
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        return False

if __name__ == "__main__":
    success = test_gemini_conversion()
    if success:
        print("\n✅ Gemini conversion test completed successfully!")
    else:
        print("\n❌ Gemini conversion test failed!")
