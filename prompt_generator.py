import json
import os
import base64
import requests
from PIL import Image
import dotenv
import io

dotenv.load_dotenv()

def encode_image_to_base64(image_path):
    """Encode image to base64 for Gemini API"""
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

def analyze_image_with_gemini(image_path, prompt):
    """Analyze image with Gemini to identify core elements"""
    
    # Get Gemini API key from environment
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key:
        print("❌ GEMINI_API_KEY not found in environment variables")
        return None
    
    # Encode image
    base64_image = encode_image_to_base64(image_path)
    
    # Prepare the analysis request - using latest Gemini API format
    url = f"https://generativelanguage.googleapis.com/v1/models/gemini-1.5-flash:generateContent?key={gemini_api_key}"
    
    headers = {
        "Content-Type": "application/json"
    }
    
    data = {
        "contents": [{
            "parts": [
                {
                    "text": f"""Analyze this image and the existing prompt. This will be used to generate HUNDREDS of images for a clip bank that will be edited together into themed videos. Style consistency and visual coherence are CRITICAL.

Existing prompt: "{prompt}"

Please identify:
1. **STYLE SIGNATURES**: What specific visual style elements make this image distinctive and would create a cohesive look across hundreds of images?
2. **COMPOSITIONAL FRAMEWORK**: What compositional rules/patterns would work for diverse subjects while maintaining visual consistency?
3. **TECHNICAL PARAMETERS**: What camera/photography settings create this specific aesthetic that should be replicated?
4. **LIGHTING & MOOD**: What lighting setup and mood elements create the emotional impact?
5. **EDITORIAL ELEMENTS**: What details make this image "editable" - good for video transitions, cuts, and thematic grouping?

Focus on elements that will create a UNIFIED STYLE across hundreds of different subjects and settings. The goal is visual consistency for video editing."""
                },
                {
                    "inline_data": {
                        "mime_type": "image/webp",
                        "data": base64_image
                    }
                }
            ]
        }],
        "generationConfig": {
            "temperature": 0.7,
            "topK": 40,
            "topP": 0.95,
            "maxOutputTokens": 2048,
        }
    }
    
    try:
        response = requests.post(url, headers=headers, json=data)
        response.raise_for_status()
        
        result = response.json()
        if 'candidates' in result and len(result['candidates']) > 0:
            return result['candidates'][0]['content']['parts'][0]['text']
        else:
            print("❌ No analysis returned from Gemini")
            print(f"Response: {result}")
            return None
            
    except Exception as e:
        print(f"❌ Error calling Gemini API: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Response content: {e.response.text}")
        return None

def create_general_prompt_template(analysis):
    """Create a general prompt template based on the analysis"""
    
    # Ask Gemini to create the template
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key:
        print("❌ GEMINI_API_KEY not found in environment variables")
        return None
    
    url = f"https://generativelanguage.googleapis.com/v1/models/gemini-1.5-flash:generateContent?key={gemini_api_key}"
    
    headers = {
        "Content-Type": "application/json"
    }
    
    data = {
        "contents": [{
            "parts": [{
                "text": f"""Based on this analysis of a successful image for clip bank generation:

{analysis}

Create a STYLE-CONSISTENT prompt template that will generate hundreds of images with unified visual style for video editing. The template must:

**CRITICAL REQUIREMENTS:**
- Maintain EXACT same visual style across all subjects and settings
- Use placeholders [SUBJECT] and [SETTING] that can be easily replaced
- Keep ALL technical parameters that create the signature look
- Ensure images will work well together in video edits
- Create a cohesive aesthetic that feels like one photographer's work

**TEMPLATE STRUCTURE:**
- Start with the core visual concept
- Include all technical photography parameters
- Add style-specific details that create consistency
- End with Midjourney parameters (--ar, --v, etc.)

**STYLE CONSISTENCY:**
- Same lighting approach for all images
- Same compositional framework
- Same technical quality and aesthetic
- Same emotional mood and impact

Format as a clean, reusable template with clear placeholders that maintains the signature style across hundreds of variations."""
            }]
        }],
        "generationConfig": {
            "temperature": 0.7,
            "topK": 40,
            "topP": 0.95,
            "maxOutputTokens": 2048,
        }
    }
    
    try:
        response = requests.post(url, headers=headers, json=data)
        response.raise_for_status()
        
        result = response.json()
        if 'candidates' in result and len(result['candidates']) > 0:
            return result['candidates'][0]['content']['parts'][0]['text']
        else:
            print("❌ No template generated from Gemini")
            print(f"Response: {result}")
            return None
            
    except Exception as e:
        print(f"❌ Error calling Gemini API: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Response content: {e.response.text}")
        return None

def main():
    """Main function to analyze image and create prompt template"""
    
    # Load the inspiration data
    with open("inspo.json", "r") as f:
        inspo_data = json.load(f)
    
    prompt = inspo_data["prompt"]
    image_path = inspo_data["path"]
    
    print("🔍 Analyzing inspiration image with Gemini...")
    print(f"Image: {image_path}")
    print(f"Prompt: {prompt}")
    print("-" * 60)
    
    # Analyze the image
    analysis = analyze_image_with_gemini(image_path, prompt)
    if not analysis:
        return
    
    print("📋 Analysis:")
    print(analysis)
    print("\n" + "=" * 60)
    
    # Create general prompt template
    print("🎨 Creating general prompt template...")
    template = create_general_prompt_template(analysis)
    if not template:
        return
    
    print("📝 General Prompt Template:")
    print(template)
    
    # Save the template
    with open("prompt_template.txt", "w") as f:
        f.write(template)
    
    print("\n✅ Template saved to prompt_template.txt")

if __name__ == "__main__":
    main()
