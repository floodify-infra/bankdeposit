#!/usr/bin/env python3
"""
Test script implementing the image generation workflow:
1. Read image and prompt from inspo.json
2. Create prompt template with Gemini (using placeholders)
3. Generate prompt with OpenAI (replacing placeholders)
4. Generate image with Midjourney
"""

import json
import os
import time
import requests
from typing import Optional, Dict, Any
from dotenv import load_dotenv
import google.generativeai as genai

# Load environment variables
load_dotenv()

class ImageGenerationWorkflow:
    def __init__(self):
        # Initialize API keys
        self.openai_api_key = os.getenv('OPENAI_API_KEY')
        self.gemini_api_key = os.getenv('GEMINI_API_KEY')
        self.mj_api_key = os.getenv('MJ_API_KEY')
        
        # Configure Gemini
        if self.gemini_api_key:
            genai.configure(api_key=self.gemini_api_key)
            self.gemini_model = genai.GenerativeModel('gemini-1.5-pro')
        
        # Configure OpenAI
        if self.openai_api_key:
            import openai
            self.openai_client = openai.OpenAI(api_key=self.openai_api_key)
        
        # Midjourney API configuration
        self.mj_base_url = "https://cl.imagineapi.dev"
        self.mj_headers = {
            'Authorization': f'Bearer {self.mj_api_key}',
            'Content-Type': 'application/json'
        } if self.mj_api_key else {}
        
        # Create output directories
        os.makedirs("generated_images", exist_ok=True)
        os.makedirs("prompt_templates", exist_ok=True)

    def step1_read_inspiration(self) -> Optional[Dict[str, Any]]:
        """Step 1: Read the image and prompt from inspo.json"""
        print("🔄 Step 1: Reading inspiration from inspo.json...")
        
        try:
            with open('inspo.json', 'r', encoding='utf-8') as file:
                data = json.load(file)
                print(f"✅ Loaded inspiration prompt: {data['prompt'][:100]}...")
                print(f"✅ Image path: {data['path']}")
                return data
        except Exception as e:
            print(f"❌ Error reading inspo.json: {e}")
            return None

    def step2_create_prompt_template(self, inspiration_prompt: str) -> Optional[str]:
        """Step 2: Create a prompt template using Gemini with placeholders"""
        print("\n🔄 Step 2: Creating prompt template with Gemini...")
        
        if not self.gemini_api_key:
            print("❌ Gemini API key not found. Please set GEMINI_API_KEY environment variable.")
            return None
        
        system_prompt = """You are an expert at creating Midjourney prompt templates. Your job is to create a template with placeholders that can be used to generate similar prompts with different subjects.

IMPORTANT RULES:
1. Replace the main subject and its specific features with placeholders like [SUBJECT], [SPECIFIC_FEATURES], [BODY_PART], etc.
2. Keep the style, mood, and technical parameters exactly the same
3. Maintain the exact Midjourney parameters (--ar, --v, etc.) exactly as they appear
4. Don't change the overall structure or flow of the prompt
5. Keep the same level of detail and specificity
6. Only reference one or two placeholders max and keep everything else the same or similar to the original

Return ONLY the template with placeholders, no explanations."""
        
        user_prompt = f"""Create a Midjourney prompt template from this inspiration prompt:

{inspiration_prompt}

Replace the subject and its features with placeholders while maintaining the exact style, technical parameters, and Midjourney syntax."""
        
        try:
            response = self.gemini_model.generate_content([system_prompt, user_prompt])
            template = response.text.strip()
            
            # Save template for reference
            with open('prompt_templates/generated_template.txt', 'w', encoding='utf-8') as f:
                f.write(template)
            
            print(f"✅ Generated template: {template}")
            return template
            
        except Exception as e:
            print(f"❌ Error creating template with Gemini: {e}")
            return None

    def validate_midjourney_prompt(self, prompt: str) -> bool:
        """Validate that a prompt is properly formatted for Midjourney"""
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
            print("⚠️ Prompt length is outside reasonable bounds")
            return False
        
        # Check that parameters are at the end
        if has_ar or has_v:
            # Find the last parameter
            import re
            param_pattern = r'--[a-z]+\s+[^\s]+'
            params = re.findall(param_pattern, prompt)
            if params:
                last_param = params[-1]
                if not prompt.strip().endswith(last_param.strip()):
                    print("⚠️ Midjourney parameters should be at the end of the prompt")
                    return False
        
        return True

    def cleanup_midjourney_prompt(self, prompt: str) -> str:
        """Clean up a Midjourney prompt to ensure proper formatting"""
        if not prompt:
            return prompt
        
        # Remove any quotes or extra formatting
        prompt = prompt.strip()
        if prompt.startswith('"') and prompt.endswith('"'):
            prompt = prompt[1:-1]
        if prompt.startswith("'") and prompt.endswith("'"):
            prompt = prompt[1:-1]
        
        # Remove any trailing punctuation that might interfere with parameters
        import re
        # Remove trailing periods, commas, etc. but keep Midjourney parameters
        prompt = re.sub(r'[.,;!?]+(?=\s*--[a-z])', '', prompt)
        
        # Ensure proper spacing around parameters
        prompt = re.sub(r'\s+', ' ', prompt)  # Normalize whitespace
        prompt = prompt.strip()
        
        # Ensure there's a period before Midjourney parameters if there isn't one
        # Look for the pattern: word --ar or word --v
        prompt = re.sub(r'(\w)\s+--ar', r'\1. --ar', prompt)
        prompt = re.sub(r'(\w)\s+--v', r'\1. --v', prompt)
        
        # Fix common Midjourney parameter issues
        prompt = re.sub(r'--ar\s+(\d+:\d+)\.\s+--v', r'--ar \1 --v', prompt)  # Remove extra period between --ar and --v
        prompt = re.sub(r'--ar\s+(\d+:\d+)\s+\.\s+--v', r'--ar \1 --v', prompt)  # Remove extra period between --ar and --v
        
        return prompt

    def step3_generate_prompt(self, template: str) -> Optional[str]:
        """Step 3: Generate a prompt using OpenAI by replacing placeholders"""
        print("\n🔄 Step 3: Generating prompt with OpenAI...")
        
        if not self.openai_api_key:
            print("❌ OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
            return None
        
        # Extract placeholders from template
        import re
        placeholders = re.findall(r'\[([^\]]+)\]', template)
        
        if not placeholders:
            print("❌ No placeholders found in template")
            return None
        
        print(f"📝 Found placeholders: {placeholders}")
        
        # Create a generalized prompt for OpenAI to fill placeholders
        system_prompt = f"""You are an expert at filling Midjourney prompt templates. You will be given a template with placeholders and you need to replace them with appropriate content.

The template has these placeholders: {', '.join(placeholders)}

CRITICAL RULES FOR MIDJOURNEY PROMPTS:
1. Replace each placeholder with appropriate, creative content
2. Maintain the exact same style, mood, and structure as the original
3. NEVER modify, add, or remove any Midjourney parameters (--ar, --v, etc.)
4. NEVER add extra text after the Midjourney parameters
5. NEVER add explanations, quotes, or additional formatting
6. The prompt must end exactly with the Midjourney parameters
7. Return ONLY the completed prompt text, nothing else

MIDJOURNEY PARAMETER RULES:
- Keep all --ar, --v, --s, --c, --q, --niji, --style, --chaos, --tile, --weird, --repeat parameters exactly as they appear
- Never add new parameters unless they were in the original template
- Parameters must be at the very end of the prompt
- No text should come after the parameters

For example, if you see [SUBJECT], replace it with something like "baby elephant" or "tiny robot"
If you see [BODY_PART], replace it with something like "trunk" or "mechanical hand"
But ALWAYS preserve the exact Midjourney syntax at the end."""
        
        user_prompt = f"""Fill this Midjourney prompt template by replacing the placeholders:

{template}

Replace the placeholders with creative, appropriate content while maintaining the style and technical parameters.

CRITICAL: The prompt must end exactly with the Midjourney parameters. Do not add any text after --ar 9:16 --v 6.1"""
        
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=500,
                temperature=0.7
            )
            
            generated_prompt = response.choices[0].message.content.strip()
            
            # Clean up the prompt to ensure proper formatting
            generated_prompt = self.cleanup_midjourney_prompt(generated_prompt)
            
            # Validate the prompt
            if not self.validate_midjourney_prompt(generated_prompt):
                print("❌ Generated prompt failed validation")
                return None
            
            # Save generated prompt for reference
            with open('prompt_templates/generated_prompt.txt', 'w', encoding='utf-8') as f:
                f.write(generated_prompt)
            
            print(f"✅ Generated prompt: {generated_prompt}")
            return generated_prompt
            
        except Exception as e:
            print(f"❌ Error generating prompt with OpenAI: {e}")
            return None

    def step4_generate_image(self, prompt: str) -> Optional[str]:
        """Step 4: Generate image using Midjourney"""
        print("\n🔄 Step 4: Generating image with Midjourney...")
        
        if not self.mj_api_key:
            print("❌ Midjourney API key not found. Please set MJ_API_KEY environment variable.")
            return None
        
        print(f"📝 Sending prompt to Midjourney: {prompt}")
        
        # Submit image generation request
        data = {"prompt": prompt}
        
        try:
            response = requests.post(
                f"{self.mj_base_url}/items/images/",
                json=data,
                headers=self.mj_headers,
                verify=True,
                timeout=30
            )
            
            print(f"📊 Response status: {response.status_code}")
            
            if response.status_code in [200, 201]:
                response_data = response.json()
                job_id = response_data['data']['id']
                print(f"✅ Image generation job submitted: {job_id}")
                
                # Wait for completion
                return self.wait_for_image_completion(job_id)
            else:
                print(f"❌ Error submitting job: {response.status_code}")
                print(f"📄 Response content: {response.text}")
                return None
                
        except Exception as e:
            print(f"❌ Error submitting image generation: {e}")
            return None

    def wait_for_image_completion(self, job_id: str, max_wait_time: int = 300) -> Optional[str]:
        """Wait for image generation to complete and download the result"""
        print(f"⏳ Waiting for image generation to complete...")
        
        start_time = time.time()
        
        while time.time() - start_time < max_wait_time:
            try:
                response = requests.get(
                    f"{self.mj_base_url}/items/images/{job_id}",
                    headers=self.mj_headers,
                    verify=True,
                    timeout=30
                )
                
                if response.status_code == 200:
                    status_data = response.json()['data']
                    status = status_data['status']
                    
                    if status == 'completed':
                        print("✅ Image generation completed!")
                        
                        # Download all 4 upscaled images
                        if 'upscaled_urls' in status_data and status_data['upscaled_urls']:
                            image_urls = status_data['upscaled_urls']
                            print(f"📸 Found {len(image_urls)} upscaled images to download")
                            
                            downloaded_paths = []
                            for i, image_url in enumerate(image_urls, 1):
                                filename = f"generated_image_{int(time.time())}_upscaled_{i}.png"
                                filepath = self.download_image(image_url, filename)
                                if filepath:
                                    downloaded_paths.append(filepath)
                                    print(f"✅ Downloaded upscaled image {i}: {filepath}")
                                else:
                                    print(f"❌ Failed to download upscaled image {i}")
                            
                            if downloaded_paths:
                                print(f"🎉 Successfully downloaded {len(downloaded_paths)} upscaled images")
                                return downloaded_paths  # Return all downloaded paths
                            else:
                                print("❌ Failed to download any upscaled images")
                                return None
                        else:
                            # Fallback to base image if no upscaled images
                            image_url = None
                            if 'url' in status_data:
                                image_url = status_data['url']
                            elif 'images' in status_data and status_data['images']:
                                image_url = status_data['images'][0]['url']
                            
                            if image_url:
                                filename = f"generated_image_{int(time.time())}.png"
                                return self.download_image(image_url, filename)
                            else:
                                print("❌ No image URL found in response")
                                print(f"📄 Full response: {status_data}")
                                return None
                            
                    elif status == 'failed':
                        print("❌ Image generation failed")
                        if 'error' in status_data:
                            print(f"📄 Error details: {status_data['error']}")
                        return None
                    elif status == 'pending':
                        print("⏳ Still processing...")
                    else:
                        print(f"📊 Status: {status}")
                else:
                    print(f"❌ Error checking status: {response.status_code}")
                    print(f"📄 Response content: {response.text}")
                
                time.sleep(10)  # Wait 10 seconds before checking again
                
            except Exception as e:
                print(f"❌ Error checking status: {e}")
                time.sleep(10)
        
        print("❌ Timeout waiting for image generation")
        return None

    def download_image(self, url: str, filename: str) -> Optional[str]:
        """Download and save an image"""
        try:
            response = requests.get(url, verify=True, timeout=30)
            if response.status_code == 200:
                filepath = os.path.join("generated_images", filename)
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                print(f"✅ Image saved: {filepath}")
                return filepath
            else:
                print(f"❌ Error downloading image: {response.status_code}")
                return None
        except Exception as e:
            print(f"❌ Error downloading image: {e}")
            return None

    def run_workflow(self):
        """Run the complete workflow"""
        print("🚀 Starting Image Generation Workflow")
        print("=" * 50)
        
        # Step 1: Read inspiration
        inspiration_data = self.step1_read_inspiration()
        if not inspiration_data:
            print("❌ Failed to read inspiration data")
            return
        
        # Step 2: Create prompt template
        template = self.step2_create_prompt_template(inspiration_data['prompt'])
        if not template:
            print("❌ Failed to create prompt template")
            return
        
        # Generate 3 different sets of images
        all_generated_images = []
        
        for set_number in range(1, 4):
            print(f"\n🔄 Generating Set {set_number}/3")
            print("-" * 30)
            
            # Step 3: Generate prompt (different each time)
            generated_prompt = self.step3_generate_prompt(template)
            if not generated_prompt:
                print(f"❌ Failed to generate prompt for set {set_number}")
                continue
            
            # Step 4: Generate images (4 upscaled images)
            image_paths = self.step4_generate_image(generated_prompt)
            if not image_paths:
                print(f"❌ Failed to generate images for set {set_number}")
                continue
            
            # Store results for this set
            set_results = {
                'set_number': set_number,
                'prompt': generated_prompt,
                'image_paths': image_paths if isinstance(image_paths, list) else [image_paths]
            }
            all_generated_images.append(set_results)
            
            print(f"✅ Set {set_number} completed successfully!")
            print(f"📝 Prompt: {generated_prompt[:100]}...")
            print(f"📸 Images: {len(set_results['image_paths'])} images generated")
        
        # Summary
        print("\n" + "=" * 50)
        print("🎉 Workflow completed successfully!")
        print(f"📊 Generated {len(all_generated_images)} sets of images")
        
        total_images = sum(len(result['image_paths']) for result in all_generated_images)
        print(f"📸 Total images generated: {total_images}")
        
        for result in all_generated_images:
            print(f"\n📁 Set {result['set_number']}:")
            print(f"   Prompt: {result['prompt'][:80]}...")
            print(f"   Images: {len(result['image_paths'])} files")
            for i, path in enumerate(result['image_paths'], 1):
                print(f"     {i}. {os.path.basename(path)}")
        
        return all_generated_images

def main():
    """Main function to run the test"""
    workflow = ImageGenerationWorkflow()
    workflow.run_workflow()

if __name__ == "__main__":
    main()
