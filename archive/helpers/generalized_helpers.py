import json
import os
import openai
import time
import requests
import base64
from typing import List, Dict, Optional, Union
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure OpenAI client
client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

# ============================================================================
# PROMPT GENERATION HELPERS
# ============================================================================

def create_template_from_inspiration(inspiration_prompt: str) -> Optional[str]:
    """
    Use OpenAI to create a template from an inspiration prompt string.
    
    Args:
        inspiration_prompt (str): The inspiration prompt to create template from
        
    Returns:
        str: The generated template, or None if failed
    """
    if not client.api_key:
        print("❌ OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
        return None
    
    system_prompt = """You are an expert at creating Midjourney prompt templates. You will be given an inspiration prompt and your job is to create a template with placeholders that can be used to generate similar prompts with different subjects.

IMPORTANT RULES:
1. Replace the main subject and its specific features with placeholders like [SUBJECT], [SPECIFIC_FEATURES], [BODY_PART], etc.
2. Keep the style, mood, and technical parameters exactly the same
3. Maintain the exact Midjourney parameters (--ar, --v, etc.) exactly as they appear
4. Don't change the overall structure or flow of the prompt
5. Keep the same level of detail and specificity

Return ONLY the template with placeholders, no explanations."""
    
    user_prompt = f"""Create a Midjourney prompt template from this inspiration prompt:

{inspiration_prompt}

Replace the subject and its features with placeholders while maintaining the exact style, technical parameters, and Midjourney syntax."""
    
    try:
        response = client.chat.completions.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            max_tokens=500,
            temperature=0.3
        )
        
        return response.choices[0].message.content.strip()
        
    except Exception as e:
        print(f"❌ Error creating template: {e}")
        return None

def is_valid_midjourney_prompt(prompt: str) -> bool:
    """Basic validation to check if a prompt looks like a valid Midjourney prompt"""
    if not prompt:
        return False
    
    # Check for basic Midjourney parameters
    has_ar = "--ar" in prompt
    has_v = "--v" in prompt
    
    # Check for proper version format (--v 6.1 not --v 6. 1)
    if has_v:
        import re
        v_pattern = r'--v\s+(\d+\.\d+)'
        v_match = re.search(v_pattern, prompt)
        if not v_match:
            print("⚠️ Invalid --v parameter format")
            return False
    
    # Check for reasonable length
    if len(prompt) < 20 or len(prompt) > 2000:
        return False
    
    # Check for basic structure (should have a main subject description)
    if not any(word in prompt.lower() for word in ["shot", "photo", "image", "portrait", "macro", "close-up"]):
        return False
    
    return has_ar and has_v

def fix_midjourney_parameters(prompt: str) -> str:
    """Fix common Midjourney parameter formatting issues"""
    import re
    
    # Fix --v parameter spacing (--v 6. 1 -> --v 6.1)
    prompt = re.sub(r'--v\s+(\d+)\.\s+(\d+)', r'--v \1.\2', prompt)
    
    # Fix --ar parameter spacing
    prompt = re.sub(r'--ar\s+(\d+):\s*(\d+)', r'--ar \1:\2', prompt)
    
    return prompt

def generate_customized_prompt(
    subject_type: str = "random", 
    template: str = None, 
    inspiration_prompt: str = None,
    use_dynamic_template: bool = True
) -> Optional[str]:
    """
    Generate a customized prompt using either dynamic template creation or static template.
    
    Args:
        subject_type (str): Type of subject to generate (e.g., "insect", "bird", "mammal", "random")
        template (str): Static template string (used if use_dynamic_template=False)
        inspiration_prompt (str): Inspiration prompt for dynamic template creation
        use_dynamic_template (bool): Whether to create template dynamically from inspiration
        
    Returns:
        str: The customized prompt, or None if failed
    """
    if not client.api_key:
        print("❌ OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
        return None
    
    # Get template - either dynamic or static
    if use_dynamic_template:
        if not inspiration_prompt:
            print("❌ Inspiration prompt required for dynamic template creation")
            return None
        template = create_template_from_inspiration(inspiration_prompt)
        if not template:
            print("❌ Failed to create dynamic template")
            return None
    elif not template:
        print("❌ Template required when use_dynamic_template=False")
        return None
    
    # Choose system prompt based on template type
    if use_dynamic_template and "[SUBJECT]" in template:
        # Dynamic template with placeholders
        system_prompt = """You are an expert at creating valid Midjourney prompts. You will be given a template with placeholders and a subject type. Your job is to fill in the placeholders with specific, detailed descriptions that match the subject type while maintaining the style and mood of the original template.

CRITICAL RULES FOR VALID MIDJOURNEY PROMPTS:
1. Keep the exact same Midjourney parameters (--ar, --v, etc.) exactly as they appear in the template
2. Don't add or remove any Midjourney parameters
3. Maintain the same prompt structure and flow
4. Use realistic, specific descriptions that would work well for image generation
5. Avoid overly complex or contradictory descriptions
6. Keep the same level of detail as the original
7. Ensure the subject makes sense in the context (e.g., if it's on a human thumb, make sure the subject is small enough)
8. IMPORTANT: Keep Midjourney parameters exactly as they appear (e.g., --v 6.1 not --v 6. 1)

Return ONLY the final customized prompt string. Do not include any explanations, JSON formatting, or additional text."""
        
        user_prompt = f"""Template: {template}

Subject type: {subject_type}

Fill in the placeholders with specific details for a {subject_type}. Make sure the descriptions are vivid, detailed, and maintain the photorealistic macro style of the original template. Ensure the prompt is valid for Midjourney image generation.

Return the complete customized prompt:"""
    else:
        # Static template approach
        system_prompt = """You are an expert in AI image generation prompts. You take a prompt template and customize it by replacing placeholders with appropriate content that maintains the style and intent of the original template. You return ONLY the final customized prompt, nothing else."""
        
        user_prompt = f"""Take this prompt template and customize it by replacing the placeholders with appropriate content:

TEMPLATE:
{template}

Requirements:
1. Replace [SUBJECT] with a small animal/creature that would realistically fit on a human thumb
2. Replace [SPECIFIC FEATURES] with detailed description of the animal's distinctive features
3. Replace [BODY PART] with the specific body part that would cling to the thumb
4. Maintain the "gentle and endearing" mood
5. Keep the photorealistic, macro photography aesthetic
6. Ensure it works with the 9:16 vertical aspect ratio
7. Focus on subjects that have interesting textures and details

Subject preference: {subject_type}

Return ONLY the final customized prompt, no explanations or additional text."""
    
    try:
        response = client.chat.completions.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            max_tokens=1000,
            temperature=0.7
        )
        
        generated_prompt = response.choices[0].message.content.strip()
        
        # Fix any parameter formatting issues
        generated_prompt = fix_midjourney_parameters(generated_prompt)
        
        # Basic validation to ensure it's a valid Midjourney prompt
        if not is_valid_midjourney_prompt(generated_prompt):
            print("⚠️ Generated prompt may have issues, regenerating...")
            return generate_customized_prompt(subject_type, template, inspiration_prompt, use_dynamic_template)  # Retry once
        
        return generated_prompt
        
    except Exception as e:
        print(f"❌ Error generating prompt: {e}")
        return None

def generate_multiple_prompts(
    count: int = 5, 
    subject_types: List[str] = None, 
    template: str = None,
    inspiration_prompt: str = None,
    use_dynamic_template: bool = True
) -> List[Dict]:
    """
    Generate multiple customized prompts with rate limiting and verbose logging.
    
    Args:
        count (int): Number of prompts to generate
        subject_types (List[str]): List of subject types to use
        template (str): Static template string
        inspiration_prompt (str): Inspiration prompt for dynamic template creation
        use_dynamic_template (bool): Whether to use dynamic template creation
        
    Returns:
        List[Dict]: List of prompt dictionaries with number, subject_type, and prompt
    """
    if subject_types is None:
        subject_types = ["insect", "bird", "mammal", "reptile", "amphibian"]
    
    prompts = []
    
    for i in range(count):
        subject_type = subject_types[i % len(subject_types)]
        print(f"🔄 Generating prompt {i+1}/{count} ({subject_type})...")
        
        prompt_text = generate_customized_prompt(subject_type, template, inspiration_prompt, use_dynamic_template)
        if prompt_text:
            prompts.append({
                "number": i + 1,
                "subject_type": subject_type,
                "prompt": prompt_text
            })
            print(f"✅ Generated: {prompt_text[:100]}...")
        else:
            print(f"❌ Failed to generate prompt {i+1}")
        
        # Rate limiting between requests
        if i < count - 1:  # Don't sleep after the last request
            time.sleep(1)
    
    return prompts

def generate_prompt_batch(
    count: int = 5, 
    subject_types: List[str] = None, 
    template: str = None,
    inspiration_prompt: str = None,
    use_dynamic_template: bool = True
) -> List[Dict]:
    """
    Generate a batch of prompts with enhanced logging.
    
    Args:
        count (int): Number of prompts to generate
        subject_types (List[str]): List of subject types to use
        template (str): Static template string
        inspiration_prompt (str): Inspiration prompt for dynamic template creation
        use_dynamic_template (bool): Whether to use dynamic template creation
        
    Returns:
        List[Dict]: List of prompt dictionaries
    """
    print(f"🎨 Generating {count} customized prompts...")
    print(f"📝 Template mode: {'Dynamic' if use_dynamic_template else 'Static'}")
    print("=" * 60)
    
    prompts = generate_multiple_prompts(count, subject_types, template, inspiration_prompt, use_dynamic_template)
    
    if prompts:
        print(f"\n📊 Generated {len(prompts)} customized prompts:")
        for prompt_data in prompts:
            print(f"   {prompt_data['number']}. {prompt_data['subject_type']}: {prompt_data['prompt'][:80]}...")
        
        return prompts
    else:
        print("❌ Failed to generate any prompts")
        return []

def generate_single_prompt(
    subject_type: str = "random", 
    template: str = None,
    inspiration_prompt: str = None,
    use_dynamic_template: bool = True
) -> Optional[str]:
    """
    Generate a single customized prompt.
    
    Args:
        subject_type (str): Type of subject to generate
        template (str): Static template string
        inspiration_prompt (str): Inspiration prompt for dynamic template creation
        use_dynamic_template (bool): Whether to use dynamic template creation
        
    Returns:
        str: The customized prompt, or None if failed
    """
    return generate_customized_prompt(subject_type, template, inspiration_prompt, use_dynamic_template)

# ============================================================================
# IMAGE GENERATION HELPERS
# ============================================================================

class GeneralizedImageGenerator:
    def __init__(self):
        self.api_key = os.getenv("MJ_API_KEY")
        self.base_url = "https://cl.imagineapi.dev"
        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }

    def generate_image(self, prompt: str) -> Optional[str]:
        """Generate an image using ImagineAPI - returns job ID"""
        data = {"prompt": prompt}

        try:
            response = requests.post(
                f"{self.base_url}/items/images/",
                json=data,
                headers=self.headers,
                verify=True,
                timeout=30
            )
            
            if response.status_code in [200, 201]:
                response_data = response.json()
                return response_data['data']['id']
            else:
                print(f"❌ Error: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"❌ Request failed: {e}")
            return None

    def check_image_status(self, job_id: str) -> Optional[Dict]:
        """Check the status of an image generation job"""
        try:
            response = requests.get(
                f"{self.base_url}/items/images/{job_id}",
                headers=self.headers,
                verify=True,
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()['data']
            else:
                return None
                
        except Exception as e:
            return None

    def wait_for_completion(self, job_id: str, max_wait_time: int = 300) -> Optional[Dict]:
        """Wait for image generation to complete"""
        start_time = time.time()
        
        while time.time() - start_time < max_wait_time:
            status_data = self.check_image_status(job_id)
            
            if status_data:
                status = status_data['status']
                
                if status == 'completed':
                    return status_data
                elif status == 'failed':
                    return None
                elif status == 'pending':
                    pass
                else:
                    pass
            
            time.sleep(10)  # Wait 10 seconds before checking again
        
        return None

    def generate_images_from_prompt(self, prompt: str) -> Optional[List[str]]:
        """Generate 4 images from a prompt and return their URLs"""
        # Generate the images
        job_id = self.generate_image(prompt)
        if not job_id:
            return None
        
        # Wait for completion
        result = self.wait_for_completion(job_id)
        if not result:
            return None
        
        # Check for images in upscaled_urls
        if 'upscaled_urls' in result and result['upscaled_urls']:
            return result['upscaled_urls']
        
        return None

def generate_images(prompt: str) -> Optional[List[str]]:
    """
    Generate 4 images from a prompt and return their URLs.
    
    Args:
        prompt (str): The prompt to generate images from
        
    Returns:
        list: List of 4 image URLs, or None if failed
    """
    generator = GeneralizedImageGenerator()
    return generator.generate_images_from_prompt(prompt)

# ============================================================================
# IMAGE ANALYSIS HELPERS
# ============================================================================

def encode_image_to_base64(image_data: Union[str, bytes]) -> str:
    """Encode image to base64 for Gemini API"""
    if isinstance(image_data, str):
        # Assume it's a file path
        with open(image_data, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')
    elif isinstance(image_data, bytes):
        # Assume it's already image bytes
        return base64.b64encode(image_data).decode('utf-8')
    else:
        raise ValueError("image_data must be a file path (str) or image bytes")

def analyze_image_with_gemini(image_data: Union[str, bytes], prompt: str) -> Optional[str]:
    """Analyze image with Gemini to identify core elements"""
    
    # Get Gemini API key from environment
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key:
        print("❌ GEMINI_API_KEY not found in environment variables")
        return None
    
    # Encode image
    base64_image = encode_image_to_base64(image_data)
    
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

def create_general_prompt_template(analysis: str) -> Optional[str]:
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

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def process_inspiration_data(inspiration_data: Dict) -> Dict:
    """
    Process inspiration data to create analysis and template.
    
    Args:
        inspiration_data (Dict): Dictionary containing 'prompt' and 'path' keys
        
    Returns:
        Dict: Dictionary containing analysis and template
    """
    prompt = inspiration_data["prompt"]
    image_path = inspiration_data["path"]
    
    print("🔍 Analyzing inspiration image with Gemini...")
    print(f"Image: {image_path}")
    print(f"Prompt: {prompt}")
    print("-" * 60)
    
    # Analyze the image
    analysis = analyze_image_with_gemini(image_path, prompt)
    if not analysis:
        return {}
    
    print("📋 Analysis:")
    print(analysis)
    print("\n" + "=" * 60)
    
    # Create general prompt template
    print("🎨 Creating general prompt template...")
    template = create_general_prompt_template(analysis)
    if not template:
        return {}
    
    print("📝 General Prompt Template:")
    print(template)
    
    return {
        "analysis": analysis,
        "template": template,
        "original_prompt": prompt,
        "image_path": image_path
    }
