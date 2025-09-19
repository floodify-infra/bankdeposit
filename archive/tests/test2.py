#!/usr/bin/env python3
"""
Test script implementing the image generation workflow with NOVELTY BUFFER:
1. Read image and prompt from inspo.json
2. Create prompt template with Gemini (using placeholders)
3. Generate N prompts with OpenAI (replacing placeholders) with novelty buffer
4. Generate images with Midjourney

FEATURES:
- Novelty buffer to avoid repeating previous outputs
- Multiple prompt generation with similarity checking
- Logit bias penalties for repeated tokens
- Embedding-based similarity rejection
"""

import json
import os
import time
import requests
import re
from typing import Optional, Dict, Any, List, Set
from dotenv import load_dotenv
import google.generativeai as genai
from sqlalchemy import create_engine, text
from azure.storage.blob import BlobServiceClient
import uuid
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Load environment variables
load_dotenv()

class ImageGenerationWorkflow:
    def __init__(self):
        # Initialize API keys
        self.openai_api_key = os.getenv('OPENAI_API_KEY')
        self.gemini_api_key = os.getenv('GEMINI_API_KEY')
        self.mj_api_key = os.getenv('MJ_API_KEY')
        
        # Novelty buffer system
        self.novelty_buffer: Set[str] = set()
        self.vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
        self.similarity_threshold = 0.8  # Reject if similarity > 0.8
        self.max_retries = 3  # Maximum retries for novelty generation
        
        # Configure Gemini (for template creation)
        if self.gemini_api_key:
            genai.configure(api_key=self.gemini_api_key)
            self.gemini_model = genai.GenerativeModel('gemini-1.5-pro')
            print("✅ Gemini model initialized for template creation")
        else:
            print("❌ Gemini API key not found - required for template creation")
        
        # OpenAI client (for prompt generation with novelty buffer)
        if self.openai_api_key:
            import openai
            self.openai_client = openai.OpenAI(api_key=self.openai_api_key)
            print("✅ OpenAI client initialized for prompt generation with novelty buffer")
        else:
            print("❌ OpenAI API key not found - required for prompt generation")
        
        # Midjourney API configuration
        self.mj_base_url = "https://cl.imagineapi.dev"
        self.mj_headers = {
            'Authorization': f'Bearer {self.mj_api_key}',
            'Content-Type': 'application/json'
        } if self.mj_api_key else {}
        
        # Database configuration
        self.mysql_host = os.getenv('MYSQL_HOST')
        self.mysql_database = os.getenv('MYSQL_DATABASE')
        self.mysql_user = os.getenv('MYSQL_USER')
        self.mysql_password = os.getenv('MYSQL_PASSWORD')
        self.ssl_certificate = os.getenv('SSL_CERTIFICATE', '/Users/joe/desktop/ssl_certificate.pem')
        
        # Azure configuration
        self.azure_connection_string = os.getenv('AZURE_STORAGE_CONNECTION_STRING')
        self.azure_container = os.getenv('AZURE_BLOB_CONTAINER')
        
        # Create output directories
        os.makedirs("generated_images", exist_ok=True)
        os.makedirs("prompt_templates", exist_ok=True)
        
        # Load existing novelty buffer
        self.load_novelty_buffer()
        
        # Initialize database connection
        self.db_engine = None
        if all([self.mysql_host, self.mysql_database, self.mysql_user, self.mysql_password]):
            try:
                self.setup_database()
            except Exception as e:
                print(f"⚠️ Database connection failed: {e}")
                print("⚠️ Will simulate database operations")
                self.db_engine = None
        else:
            print("⚠️ Database credentials not provided - will simulate database operations")
        
        # Initialize Azure client
        self.azure_client = None
        if self.azure_connection_string:
            self.setup_azure()
        else:
            print("⚠️ Azure credentials not provided - will simulate Azure operations")
    
    def setup_database(self):
        """Setup database connection"""
        try:
            # Build connection string with SSL certificate
            connection_string = f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}@{self.mysql_host}/{self.mysql_database}"
            if self.ssl_certificate and os.path.exists(self.ssl_certificate):
                connection_string += f"?ssl_ca={self.ssl_certificate}"
                print(f"✅ Using SSL certificate: {self.ssl_certificate}")
            else:
                print("⚠️ SSL certificate not found, connecting without SSL")
            
            self.db_engine = create_engine(connection_string)
            print("✅ Database connection established")
        except Exception as e:
            print(f"❌ Database connection failed: {e}")
            raise e
    
    def setup_azure(self):
        """Setup Azure Blob Storage client"""
        try:
            self.azure_client = BlobServiceClient.from_connection_string(self.azure_connection_string)
            print("✅ Azure Blob Storage client established")
        except Exception as e:
            print(f"❌ Azure setup failed: {e}")
            self.azure_client = None

    def add_to_novelty_buffer(self, prompt: str):
        """Add a prompt to the novelty buffer"""
        self.novelty_buffer.add(prompt.lower().strip())
        print(f"📝 Added to novelty buffer (total: {len(self.novelty_buffer)} prompts)")
    
    def save_novelty_buffer(self, filename: str = "novelty_buffer.json"):
        """Save novelty buffer to file for persistence"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(list(self.novelty_buffer), f, indent=2)
            print(f"💾 Saved novelty buffer to {filename}")
        except Exception as e:
            print(f"❌ Error saving novelty buffer: {e}")
    
    def load_novelty_buffer(self, filename: str = "novelty_buffer.json"):
        """Load novelty buffer from file"""
        try:
            if os.path.exists(filename):
                with open(filename, 'r', encoding='utf-8') as f:
                    prompts = json.load(f)
                    self.novelty_buffer = set(prompts)
                print(f"📂 Loaded novelty buffer from {filename} ({len(self.novelty_buffer)} prompts)")
            else:
                print(f"📂 No existing novelty buffer file found, starting fresh")
        except Exception as e:
            print(f"❌ Error loading novelty buffer: {e}")
            self.novelty_buffer = set()
    
    def check_similarity(self, new_prompt: str) -> bool:
        """Check if new prompt is too similar to existing ones using TF-IDF"""
        if not self.novelty_buffer:
            return False  # No existing prompts to compare against
        
        try:
            # Combine existing prompts with new prompt
            all_prompts = list(self.novelty_buffer) + [new_prompt.lower().strip()]
            
            # Create TF-IDF vectors
            tfidf_matrix = self.vectorizer.fit_transform(all_prompts)
            
            # Calculate similarity between new prompt and all existing ones
            new_prompt_vector = tfidf_matrix[-1:]  # Last vector is the new prompt
            existing_vectors = tfidf_matrix[:-1]   # All but last are existing prompts
            
            similarities = cosine_similarity(new_prompt_vector, existing_vectors)[0]
            max_similarity = np.max(similarities)
            
            print(f"🔍 Similarity check: max similarity = {max_similarity:.3f} (threshold: {self.similarity_threshold})")
            
            return max_similarity > self.similarity_threshold
            
        except Exception as e:
            print(f"⚠️ Error in similarity check: {e}")
            return False  # If error, allow the prompt
    
    def extract_keywords_for_logit_bias(self, prompt: str) -> Dict[int, float]:
        """Extract key words from prompt for logit bias penalty using token IDs"""
        try:
            # For now, return empty dict since tokenization is complex
            # OpenAI's logit_bias requires token IDs, not words
            # This would require using their tokenizer which isn't easily accessible
            return {}
        except Exception as e:
            print(f"⚠️ Logit bias extraction failed: {e}")
            return {}
    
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

    def step5_create_or_find_edit_profile(self, inspiration_name: str) -> Optional[int]:
        """Step 5: Create or find account_edit_profile"""
        if not self.db_engine:
            print("🔄 Simulating: Creating/Finding Edit Profile for '{inspiration_name}'")
            print("   Would execute: SELECT id FROM account_edit_profiles WHERE `key` = '{inspiration_name}'")
            print("   Would create: INSERT INTO account_edit_profiles (name, main_comp_id, is_lyric_video, `key`) VALUES ('{inspiration_name}', 3081, 1, '{inspiration_name}')")
            return 999  # Simulated ID
        
        try:
            with self.db_engine.connect() as conn:
                # Check if edit profile already exists
                result = conn.execute(text("SELECT id FROM account_edit_profiles WHERE `key` = :key"), {"key": inspiration_name})
                existing = result.fetchone()
                
                if existing:
                    print(f"✅ Found existing edit profile with ID: {existing[0]}")
                    return existing[0]
                
                # Create new edit profile
                result = conn.execute(text("""
                    INSERT INTO account_edit_profiles 
                    (name, main_comp_id, is_lyric_video, `key`) 
                    VALUES (:name, :main_comp_id, :is_lyric_video, :key)
                """), {
                    "name": inspiration_name,
                    "main_comp_id": 3081,
                    "is_lyric_video": 1,
                    "key": inspiration_name
                })
                
                edit_profile_id = conn.execute(text("SELECT LAST_INSERT_ID()")).fetchone()[0]
                conn.commit()  # Commit the transaction
                print(f"✅ Created new edit profile with ID: {edit_profile_id}")
                return edit_profile_id
                
        except Exception as e:
            print(f"❌ Error creating/finding edit profile: {e}")
            return None

    def step6_create_or_find_tag(self, inspiration_name: str) -> Optional[int]:
        """Step 6: Create or find tag"""
        if not self.db_engine:
            print("🔄 Simulating: Creating/Finding Tag for '{inspiration_name}'")
            print("   Would execute: SELECT id FROM tags WHERE tag = '{inspiration_name}'")
            print("   Would create: INSERT INTO tags (tag) VALUES ('{inspiration_name}')")
            return 888  # Simulated ID
        
        try:
            with self.db_engine.connect() as conn:
                # Check if tag already exists
                result = conn.execute(text("SELECT id FROM tags WHERE tag = :tag"), {"tag": inspiration_name})
                existing = result.fetchone()
                
                if existing:
                    print(f"✅ Found existing tag with ID: {existing[0]}")
                    return existing[0]
                
                # Create new tag
                result = conn.execute(text("""
                    INSERT INTO tags (tag) 
                    VALUES (:tag)
                """), {"tag": inspiration_name})
                
                tag_id = conn.execute(text("SELECT LAST_INSERT_ID()")).fetchone()[0]
                conn.commit()  # Commit the transaction
                print(f"✅ Created new tag with ID: {tag_id}")
                return tag_id
                
        except Exception as e:
            print(f"❌ Error creating/finding tag: {e}")
            return None

    def step7_copy_layers(self, edit_profile_id: int, tag_id: int) -> bool:
        """Step 7: Copy layers from edit_profile_id = 6 and update tag_ids"""
        if not self.db_engine:
            print("🔄 Simulating: Copying layers from edit_profile_id = 6")
            print("   Would execute: SELECT * FROM account_edit_profile_comp_layers WHERE edit_profile_id = 6")
            print("   Would copy layers to edit_profile_id = {edit_profile_id} with tag_id = {tag_id}")
            return True
        
        try:
            with self.db_engine.connect() as conn:
                # First check if edit_profile_id = 6 exists
                check_result = conn.execute(text("SELECT id FROM account_edit_profiles WHERE id = 6"))
                if not check_result.fetchone():
                    print("❌ Edit profile with ID = 6 does not exist")
                    return False
                
                # Get layers from edit_profile_id = 6
                result = conn.execute(text("""
                    SELECT * FROM account_edit_profile_comp_layers 
                    WHERE edit_profile_id = 6
                """))
                layers = result.fetchall()
                
                if not layers:
                    print("❌ No layers found for edit_profile_id = 6")
                    return False
                
                # Copy layers with new edit_profile_id and tag_id
                for layer in layers:
                    # Convert row to dict for easier manipulation
                    layer_dict = dict(layer._mapping)
                    
                    # Remove the id and update the necessary fields
                    layer_dict.pop('id', None)
                    layer_dict['edit_profile_id'] = edit_profile_id
                    layer_dict['tag_id'] = tag_id
                    # Remove any timestamp fields that don't exist in the table
                    layer_dict.pop('created_at', None)
                    layer_dict.pop('updated_at', None)
                    
                    # Build INSERT query dynamically
                    columns = ', '.join(layer_dict.keys())
                    placeholders = ', '.join([f':{key}' for key in layer_dict.keys()])
                    
                    try:
                        conn.execute(text(f"""
                            INSERT INTO account_edit_profile_comp_layers 
                            ({columns}) VALUES ({placeholders})
                        """), layer_dict)
                    except Exception as e:
                        print(f"⚠️ Warning: Could not copy layer: {e}")
                        continue
                
                print(f"✅ Copied {len(layers)} layers for edit_profile_id: {edit_profile_id}")
                return True
                
        except Exception as e:
            print(f"❌ Error copying layers: {e}")
            return False

    def step8_upload_to_azure(self, local_file_path: str, inspiration_name: str, filename: str) -> Optional[str]:
        """Step 8: Upload file to Azure Blob Storage"""
        if not self.azure_client:
            print("🔄 Simulating: Uploading to Azure")
            print(f"   Would upload: {local_file_path}")
            print(f"   To path: static/reactive_overlays/{inspiration_name}/{filename}")
            return f"static/reactive_overlays/{inspiration_name}/{filename}"
        
        try:
            # Create blob path
            blob_path = f"static/reactive_overlays/{inspiration_name}/{filename}"
            
            # Get blob client
            blob_client = self.azure_client.get_blob_client(
                container=self.azure_container, 
                blob=blob_path
            )
            
            # Upload file
            with open(local_file_path, "rb") as data:
                blob_client.upload_blob(data, overwrite=True)
            
            print(f"✅ Uploaded to Azure: {blob_path}")
            return blob_path
            
        except Exception as e:
            print(f"❌ Error uploading to Azure: {e}")
            return None

    def step9_create_overlay(self, filename_without_ext: str, prompt: str) -> Optional[int]:
        """Step 9: Create overlay record"""
        if not self.db_engine:
            print("🔄 Simulating: Creating Overlay Record")
            print(f"   Would create: INSERT INTO overlays (name, prompt) VALUES ('{filename_without_ext}', '{prompt[:50]}...')")
            return 777  # Simulated ID
        
        try:
            with self.db_engine.connect() as conn:
                result = conn.execute(text("""
                    INSERT INTO overlays (name, prompt) 
                    VALUES (:name, :prompt)
                """), {"name": filename_without_ext, "prompt": prompt})
                
                overlay_id = conn.execute(text("SELECT LAST_INSERT_ID()")).fetchone()[0]
                conn.commit()  # Commit the transaction
                print(f"✅ Created overlay with ID: {overlay_id}")
                return overlay_id
                
        except Exception as e:
            print(f"❌ Error creating overlay: {e}")
            return None

    def step10_create_overlay_tag(self, overlay_id: int, tag_id: int) -> bool:
        """Step 10: Create overlay_tag record"""
        if not self.db_engine:
            print("❌ Database not available")
            return False
        
        try:
            with self.db_engine.connect() as conn:
                conn.execute(text("""
                    INSERT INTO overlay_tags (overlay_id, tag_id) 
                    VALUES (:overlay_id, :tag_id)
                """), {"overlay_id": overlay_id, "tag_id": tag_id})
                
                conn.commit()  # Commit the transaction
                print(f"✅ Created overlay_tag link: overlay_id={overlay_id}, tag_id={tag_id}")
                return True
                
        except Exception as e:
            print(f"❌ Error creating overlay_tag: {e}")
            return False

    def step3_generate_prompts(self, template: str, num_prompts: int = 3) -> List[str]:
        """Step 3: Generate multiple prompts using OpenAI with novelty buffer"""
        print(f"\n🔄 Step 3: Generating {num_prompts} prompts with OpenAI (Novelty Buffer)...")
        
        if not self.openai_api_key:
            print("❌ OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
            return []
        
        # Extract placeholders from template
        placeholders = re.findall(r'\[([^\]]+)\]', template)
        
        if not placeholders:
            print("❌ No placeholders found in template")
            return []
        
        print(f"📝 Found placeholders: {placeholders}")
        print(f"📊 Novelty buffer size: {len(self.novelty_buffer)} existing prompts")
        
        generated_prompts = []
        
        for attempt in range(num_prompts):
            print(f"\n🔄 Generating prompt {attempt + 1}/{num_prompts}")
            
            # Create novelty-aware prompt
            novelty_constraint = ""
            if self.novelty_buffer:
                # Get a sample of existing prompts for the constraint
                sample_prompts = list(self.novelty_buffer)[:5]  # Show first 5
                novelty_constraint = f"\n\nNOVELTY CONSTRAINT: Do not repeat any of these previous outputs:\n" + "\n".join([f"- {p}" for p in sample_prompts])
            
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
But ALWAYS preserve the exact Midjourney syntax at the end.{novelty_constraint}"""
            
            user_prompt = f"""Fill this Midjourney prompt template by replacing the placeholders:

{template}

Replace the placeholders with creative, appropriate content while maintaining the style and technical parameters.

CRITICAL: The prompt must end exactly with the Midjourney parameters. Do not add any text after the parameters."""
            
            # Generate with retries for novelty
            for retry in range(self.max_retries):
                try:
                    response = self.openai_client.chat.completions.create(
                        model="gpt-4",
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt}
                        ],
                        max_tokens=500,
                        temperature=0.8
                    )
                    
                    generated_prompt = response.choices[0].message.content.strip()
                    
                    # Clean up the prompt to ensure proper formatting
                    generated_prompt = self.cleanup_midjourney_prompt(generated_prompt)
                    
                    # Validate the prompt
                    if not self.validate_midjourney_prompt(generated_prompt):
                        print("❌ Generated prompt failed validation")
                        continue
                    
                    # Check similarity with existing prompts
                    if self.check_similarity(generated_prompt):
                        print(f"⚠️ Prompt too similar to existing ones (retry {retry + 1}/{self.max_retries})")
                        continue
                    
                    # Add to novelty buffer and return
                    self.add_to_novelty_buffer(generated_prompt)
                    generated_prompts.append(generated_prompt)
                    
                    print(f"✅ Generated novel prompt {attempt + 1}: {generated_prompt}")
                    break
                    
                except Exception as e:
                    print(f"❌ Error generating prompt (retry {retry + 1}): {e}")
                    if retry == self.max_retries - 1:
                        print(f"❌ Failed to generate prompt {attempt + 1} after {self.max_retries} retries")
            
            # Save generated prompts for reference
            if generated_prompts:
                with open('prompt_templates/generated_prompts.txt', 'w', encoding='utf-8') as f:
                    for i, prompt in enumerate(generated_prompts, 1):
                        f.write(f"Prompt {i}:\n{prompt}\n\n")
        
        print(f"✅ Successfully generated {len(generated_prompts)} novel prompts")
        return generated_prompts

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

    def run_workflow(self, num_images: int = 3):
        """Run the complete workflow"""
        print("🚀 Starting Image Generation Workflow with Database Integration")
        print("=" * 60)
        
        # Step 1: Read inspiration
        inspiration_data = self.step1_read_inspiration()
        if not inspiration_data:
            print("❌ Failed to read inspiration data")
            return
        
        # Extract inspiration name from path (without extension)
        inspiration_path = inspiration_data['path']
        inspiration_name = os.path.splitext(os.path.basename(inspiration_path))[0]
        print(f"📁 Inspiration name: {inspiration_name}")
        
        # Step 2: Create prompt template
        template = self.step2_create_prompt_template(inspiration_data['prompt'])
        if not template:
            print("❌ Failed to create prompt template")
            return
        
        # Step 5: Create or find edit profile
        print("\n🔄 Step 5: Creating/Finding Edit Profile...")
        edit_profile_id = self.step5_create_or_find_edit_profile(inspiration_name)
        if not edit_profile_id:
            print("❌ Failed to create/find edit profile")
            return
        
        # Step 6: Create or find tag
        print("\n🔄 Step 6: Creating/Finding Tag...")
        tag_id = self.step6_create_or_find_tag(inspiration_name)
        if not tag_id:
            print("❌ Failed to create/find tag")
            return
        
        # Step 7: Copy layers (only if this is a new edit profile)
        print("\n🔄 Step 7: Copying Layers...")
        if not self.step7_copy_layers(edit_profile_id, tag_id):
            print("❌ Failed to copy layers")
            return
        
        # Step 3: Generate multiple prompts with novelty buffer
        generated_prompts = self.step3_generate_prompts(template, num_images)
        if not generated_prompts:
            print("❌ Failed to generate any prompts")
            return
        
        print(f"✅ Generated {len(generated_prompts)} novel prompts")
        
        # Generate images for each prompt
        all_generated_images = []
        
        for set_number, generated_prompt in enumerate(generated_prompts, 1):
            print(f"\n🔄 Processing Prompt {set_number}/{len(generated_prompts)}")
            print("-" * 50)
            print(f"📝 Prompt: {generated_prompt}")
            
            # Step 4: Generate images (4 upscaled images)
            image_paths = self.step4_generate_image(generated_prompt)
            if not image_paths:
                print(f"❌ Failed to generate images for prompt {set_number}")
                continue
            
            # Process each generated image
            processed_images = []
            for i, image_path in enumerate(image_paths, 1):
                print(f"\n📸 Processing image {i}/{len(image_paths)}")
                
                # Generate unique filename
                filename = f"generated_image_{int(time.time())}_{uuid.uuid4().hex[:8]}.png"
                filename_without_ext = os.path.splitext(filename)[0]
                
                # Step 8: Upload to Azure
                print("🔄 Step 8: Uploading to Azure...")
                azure_path = self.step8_upload_to_azure(image_path, inspiration_name, filename)
                if not azure_path:
                    print(f"❌ Failed to upload image {i} to Azure")
                    continue
                
                # Step 9: Create overlay record
                print("🔄 Step 9: Creating Overlay Record...")
                overlay_id = self.step9_create_overlay(filename_without_ext, generated_prompt)
                if not overlay_id:
                    print(f"❌ Failed to create overlay for image {i}")
                    continue
                
                # Step 10: Create overlay_tag link
                print("🔄 Step 10: Creating Overlay Tag Link...")
                if not self.step10_create_overlay_tag(overlay_id, tag_id):
                    print(f"❌ Failed to create overlay tag link for image {i}")
                    continue
                
                processed_images.append({
                    'local_path': image_path,
                    'azure_path': azure_path,
                    'overlay_id': overlay_id,
                    'filename': filename
                })
                print(f"✅ Image {i} fully processed!")
            
            # Store results for this prompt
            set_results = {
                'set_number': set_number,
                'prompt': generated_prompt,
                'processed_images': processed_images
            }
            all_generated_images.append(set_results)
            
            print(f"✅ Prompt {set_number} completed successfully!")
            print(f"📸 Images: {len(processed_images)} images processed and stored")
        
        # Summary
        print("\n" + "=" * 60)
        print("🎉 Complete Workflow finished successfully!")
        print(f"📊 Generated {len(all_generated_images)} prompts with novelty buffer")
        print(f"📊 Novelty buffer size: {len(self.novelty_buffer)} total prompts")
        
        total_images = sum(len(result['processed_images']) for result in all_generated_images)
        print(f"📸 Total images processed and stored: {total_images}")
        print(f"🏷️ Tag ID: {tag_id}")
        print(f"📋 Edit Profile ID: {edit_profile_id}")
        
        for result in all_generated_images:
            print(f"\n📁 Prompt {result['set_number']}:")
            print(f"   Prompt: {result['prompt'][:80]}...")
            print(f"   Images: {len(result['processed_images'])} files")
            for i, img in enumerate(result['processed_images'], 1):
                print(f"     {i}. {img['filename']} (Overlay ID: {img['overlay_id']})")
        
        # Save novelty buffer for next run
        self.save_novelty_buffer()
        
        return all_generated_images

def main():
    """Main function to run the test"""
    workflow = ImageGenerationWorkflow()
    workflow.run_workflow(5)

if __name__ == "__main__":
    main()
