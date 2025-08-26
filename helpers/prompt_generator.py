import json
import os
import openai
import time
from typing import List, Dict, Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure OpenAI client
client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

def load_inspiration_prompt() -> Optional[str]:
    """Load the inspiration prompt from inspo.json"""
    try:
        with open('inspo.json', 'r', encoding='utf-8') as file:
            data = json.load(file)
            return data['prompt']
    except Exception as e:
        print(f"❌ Error loading inspiration prompt: {e}")
        return None

def load_prompt_template(template_path: str = "prompt_template.txt") -> Optional[str]:
    """Load the prompt template from file (fallback method)"""
    try:
        with open(template_path, "r", encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        print(f"❌ {template_path} not found")
        return None

def create_template_from_inspiration() -> Optional[str]:
    """Use OpenAI to create a template from the inspiration prompt"""
    if not client.api_key:
        print("❌ OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
        return None
    
    inspiration = load_inspiration_prompt()
    if not inspiration:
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

{inspiration}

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

def generate_customized_prompt(subject_type: str = "random", template_path: str = None, use_dynamic_template: bool = True) -> Optional[str]:
    """
    Generate a customized prompt using either dynamic template creation or static template.
    
    Args:
        subject_type (str): Type of subject to generate (e.g., "insect", "bird", "mammal", "random")
        template_path (str): Path to static template file (used if use_dynamic_template=False)
        use_dynamic_template (bool): Whether to create template dynamically from inspiration
        
    Returns:
        str: The customized prompt, or None if failed
    """
    if not client.api_key:
        print("❌ OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
        return None
    
    # Get template - either dynamic or static
    if use_dynamic_template:
        template = create_template_from_inspiration()
        if not template:
            print("⚠️ Dynamic template creation failed, falling back to static template...")
            template = load_prompt_template(template_path or "prompt_template.txt")
    else:
        template = load_prompt_template(template_path or "prompt_template.txt")
    
    if not template:
        print("❌ No template available")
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
        # Static template approach (from original prompt_generator.py)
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
            return generate_customized_prompt(subject_type, template_path, use_dynamic_template)  # Retry once
        
        return generated_prompt
        
    except Exception as e:
        print(f"❌ Error generating prompt: {e}")
        return None

def generate_multiple_prompts(count: int = 5, subject_types: List[str] = None, template_path: str = None, use_dynamic_template: bool = True) -> List[Dict]:
    """
    Generate multiple customized prompts with rate limiting and verbose logging.
    
    Args:
        count (int): Number of prompts to generate
        subject_types (List[str]): List of subject types to use
        template_path (str): Path to static template file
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
        
        prompt_text = generate_customized_prompt(subject_type, template_path, use_dynamic_template)
        if prompt_text:
            prompts.append({
                "number": i + 1,
                "subject_type": subject_type,
                "prompt": prompt_text
            })
            print(f"✅ Generated: {prompt_text[:100]}...")
        else:
            print(f"❌ Failed to generate prompt {i+1}")
        
        # Rate limiting between requests (from original prompt_generator.py)
        if i < count - 1:  # Don't sleep after the last request
            time.sleep(1)
    
    return prompts

def save_prompts(prompts: List[Dict], filename: str = "customized_prompts.txt"):
    """Save prompts to a text file with enhanced formatting."""
    try:
        with open(filename, 'w', encoding='utf-8') as file:
            for prompt_data in prompts:
                file.write(f"=== Prompt {prompt_data['number']} ({prompt_data['subject_type']}) ===\n")
                file.write(f"{prompt_data['prompt']}\n\n")
        
        print(f"✅ Customized prompts saved to {filename}")
        return True
    except Exception as e:
        print(f"❌ Error saving prompts: {e}")
        return False

def generate_prompt_batch(count: int = 5, subject_types: List[str] = None, template_path: str = None, 
                         output_file: str = "customized_prompts.txt", use_dynamic_template: bool = True) -> List[Dict]:
    """
    Generate a batch of prompts and optionally save them with enhanced logging.
    
    Args:
        count (int): Number of prompts to generate
        subject_types (List[str]): List of subject types to use
        template_path (str): Path to static template file
        output_file (str): Optional file to save prompts to
        use_dynamic_template (bool): Whether to use dynamic template creation
        
    Returns:
        List[Dict]: List of prompt dictionaries
    """
    print(f"🎨 Generating {count} customized prompts...")
    print(f"📝 Template mode: {'Dynamic' if use_dynamic_template else 'Static'}")
    print("=" * 60)
    
    prompts = generate_multiple_prompts(count, subject_types, template_path, use_dynamic_template)
    
    if prompts:
        save_prompts(prompts, output_file)
        
        print(f"\n📊 Generated {len(prompts)} customized prompts:")
        for prompt_data in prompts:
            print(f"   {prompt_data['number']}. {prompt_data['subject_type']}: {prompt_data['prompt'][:80]}...")
        
        print(f"\n✅ All prompts saved to {output_file}")
        
        return prompts
    else:
        print("❌ Failed to generate any prompts")
        return []

def generate_single_prompt(subject_type: str = "random", template_path: str = None, use_dynamic_template: bool = True) -> Optional[str]:
    """
    Generate a single customized prompt.
    
    Args:
        subject_type (str): Type of subject to generate
        template_path (str): Path to static template file
        use_dynamic_template (bool): Whether to use dynamic template creation
        
    Returns:
        str: The customized prompt, or None if failed
    """
    return generate_customized_prompt(subject_type, template_path, use_dynamic_template)
