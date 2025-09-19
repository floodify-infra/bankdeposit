#!/usr/bin/env python3
"""
Test script implementing the image generation workflow with NOVELTY BUFFER for multiple inspirations:
1. Read multiple inspirations from inspo_list.json
2. For each inspiration:
   - Create prompt template with Gemini (using placeholders)
   - Generate N prompts with OpenAI (replacing placeholders) with novelty buffer
   - Generate images with Midjourney
   - Process and store results

FEATURES:
- Novelty buffer to avoid repeating previous outputs
- Multiple prompt generation with similarity checking
- Support for multiple inspirations with different N values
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
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

# Load environment variables
load_dotenv()

class MultiInspirationWorkflow:
    def __init__(self):
        # Initialize API keys
        self.openai_api_key = os.getenv('OPENAI_API_KEY')
        self.gemini_api_key = os.getenv('GEMINI_API_KEY')
        self.apiframe_api_key = os.getenv('APIFRAME_API_KEY')
        
        # Novelty buffer system with thread safety
        self.novelty_buffer: Set[str] = set()
        self.novelty_buffer_lock = threading.Lock()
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
        
        # Apiframe API configuration
        self.apiframe_base_url = "https://api.apiframe.pro"
        self.apiframe_headers = {
            'Authorization': self.apiframe_api_key,
            'Content-Type': 'application/json'
        } if self.apiframe_api_key else {}
        
        # Database configuration
        self.mysql_host = os.getenv('MYSQL_HOST')
        self.mysql_database = os.getenv('MYSQL_DATABASE')
        self.mysql_user = os.getenv('MYSQL_USER')
        self.mysql_password = os.getenv('MYSQL_PASSWORD')
        self.ssl_certificate = os.getenv('SSL_CERTIFICATE', '/Users/joe/desktop/ssl_certificate.pem')
        
        # Azure configuration
        self.azure_connection_string = os.getenv('AZURE_STORAGE_CONNECTION_STRING')
        self.azure_container = os.getenv('AZURE_BLOB_CONTAINER')
        
        # Create output directories with subdirectories
        os.makedirs("generated_images", exist_ok=True)
        os.makedirs("prompt_templates", exist_ok=True)
        os.makedirs("prompt_templates/templates", exist_ok=True)
        os.makedirs("prompt_templates/analysis", exist_ok=True)
        os.makedirs("prompt_templates/generated_prompts", exist_ok=True)
        os.makedirs("prompt_templates/semantic_placeholders", exist_ok=True)
        os.makedirs("prompt_templates/novelty_buffer", exist_ok=True)
        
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
    
    def add_to_novelty_buffer(self, prompt: str):
        """Add a prompt to the novelty buffer (thread-safe)"""
        with self.novelty_buffer_lock:
            self.novelty_buffer.add(prompt.lower().strip())
            print(f"📝 Added to novelty buffer (total: {len(self.novelty_buffer)} prompts)")
    
    def save_novelty_buffer(self, filename: str = "novelty_buffer.json"):
        """Save novelty buffer to file for persistence"""
        try:
            # Save to prompt_templates/novelty_buffer directory
            filepath = os.path.join("prompt_templates", "novelty_buffer", filename)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(list(self.novelty_buffer), f, indent=2)
            print(f"💾 Saved novelty buffer to {filepath}")
        except Exception as e:
            print(f"❌ Error saving novelty buffer: {e}")
    
    def load_novelty_buffer(self, filename: str = "novelty_buffer.json"):
        """Load novelty buffer from file"""
        try:
            # Try to load from prompt_templates/novelty_buffer directory first
            filepath = os.path.join("prompt_templates", "novelty_buffer", filename)
            if os.path.exists(filepath):
                with open(filepath, 'r', encoding='utf-8') as f:
                    prompts = json.load(f)
                    self.novelty_buffer = set(prompts)
                print(f"📂 Loaded novelty buffer from {filepath} ({len(self.novelty_buffer)} prompts)")
            else:
                # Fallback to root directory for backward compatibility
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
    
    def get_existing_overlay_prompts(self, tag_id: int) -> List[str]:
        """Get prompts from existing overlays that are tagged with the given tag_id"""
        if not self.db_engine:
            print("🔄 Simulating: Getting existing overlay prompts for tag_id {tag_id}")
            print("   Would execute: SELECT o.prompt FROM overlays o JOIN overlay_tags ot ON o.id = ot.overlay_id WHERE ot.tag_id = {tag_id}")
            return []
        
        try:
            with self.db_engine.connect() as conn:
                # Get prompts from overlays that are tagged with this tag_id
                result = conn.execute(text("""
                    SELECT o.prompt 
                    FROM overlays o 
                    JOIN overlay_tags ot ON o.id = ot.overlay_id 
                    WHERE ot.tag_id = :tag_id
                """), {"tag_id": tag_id})
                
                existing_prompts = [row[0] for row in result.fetchall()]
                print(f"📋 Found {len(existing_prompts)} existing overlay prompts for tag_id {tag_id}")
                return existing_prompts
                
        except Exception as e:
            print(f"❌ Error getting existing overlay prompts: {e}")
            return []

    def check_similarity_with_threshold(self, new_prompt: str, tag_id: int = None, threshold: float = None) -> bool:
        """Check if new prompt is too similar to existing ones using TF-IDF with custom threshold (thread-safe)"""
        # Use provided threshold or default to self.similarity_threshold
        if threshold is None:
            threshold = self.similarity_threshold
            
        # Get prompts to compare against (thread-safe)
        with self.novelty_buffer_lock:
            comparison_prompts = list(self.novelty_buffer)
        
        # Add existing overlay prompts if tag_id is provided
        if tag_id:
            overlay_prompts = self.get_existing_overlay_prompts(tag_id)
            comparison_prompts.extend(overlay_prompts)
        
        if not comparison_prompts:
            return False  # No existing prompts to compare against
        
        try:
            # Combine existing prompts with new prompt
            all_prompts = comparison_prompts + [new_prompt.lower().strip()]
            
            # Create TF-IDF vectors
            tfidf_matrix = self.vectorizer.fit_transform(all_prompts)
            
            # Calculate similarity between new prompt and all existing ones
            new_prompt_vector = tfidf_matrix[-1:]  # Last vector is the new prompt
            existing_vectors = tfidf_matrix[:-1]   # All but last are existing prompts
            
            similarities = cosine_similarity(new_prompt_vector, existing_vectors)[0]
            max_similarity = np.max(similarities)
            
            print(f"🔍 Similarity check: max similarity = {max_similarity:.3f} (threshold: {threshold:.3f})")
            print(f"📊 Comparing against {len(comparison_prompts)} existing prompts ({len(self.novelty_buffer)} novelty buffer + {len(overlay_prompts) if tag_id else 0} overlay prompts)")
            
            return max_similarity > threshold
            
        except Exception as e:
            print(f"⚠️ Error in similarity check: {e}")
            return False  # If error, allow the prompt

    def check_similarity(self, new_prompt: str, tag_id: int = None) -> bool:
        """Check if new prompt is too similar to existing ones using TF-IDF, including overlay prompts"""
        return self.check_similarity_with_threshold(new_prompt, tag_id, self.similarity_threshold)
    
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

    def step1_read_inspiration_list(self) -> Optional[Dict[str, Any]]:
        """Step 1: Read multiple inspirations from inspo_list.json"""
        print("🔄 Step 1: Reading inspiration list from inspo_list.json...")
        
        try:
            with open('inspo_list.json', 'r', encoding='utf-8') as file:
                data = json.load(file)
                print(f"✅ Loaded {len(data)} inspirations:")
                for key, value in data.items():
                    print(f"   - {key}: {value['prompt'][:50]}... (N={value['N']})")
                return data
        except Exception as e:
            print(f"❌ Error reading inspo_list.json: {e}")
            return None

    def detect_image_format(self, inspiration_path: str) -> str:
        """Detect the image format from the inspiration path and return appropriate extension"""
        print(f"🔍 Detecting image format from: {inspiration_path}")
        
        # Always return PNG format for output
        return "png"

    def generate_filename_with_format(self, base_name: str, format_ext: str) -> str:
        """Generate a filename with the detected format extension"""
        return f"{base_name}.{format_ext}"

    def detect_and_preserve_aspect_ratio(self, inspiration_prompt: str, inspiration_path: str = "") -> str:
        """Detect the original aspect ratio from the actual image file and convert it to either 1:1 or 9:16 based on what's closest"""
        print("🔍 Detecting and preserving aspect ratio...")
        
        # First try to get aspect ratio from the actual image file
        if inspiration_path and os.path.exists(inspiration_path):
            try:
                from PIL import Image
                with Image.open(inspiration_path) as img:
                    width, height = img.size
                    original_ratio = width / height
                    print(f"📐 Image file dimensions: {width}x{height} (ratio: {original_ratio:.2f})")
                    
                    # Determine which standard ratio is closest (only 1:1 or 9:16 allowed)
                    ratio_9_16 = 9 / 16  # ≈ 0.56
                    ratio_1_1 = 1 / 1    # = 1.0
                    
                    # Calculate which is closer
                    diff_9_16 = abs(original_ratio - ratio_9_16)
                    diff_1_1 = abs(original_ratio - ratio_1_1)
                    
                    if diff_9_16 <= diff_1_1:
                        preserved_ratio = "9:16"
                        print(f"✅ Converting to 9:16 (closer to image dimensions {width}x{height})")
                    else:
                        preserved_ratio = "1:1"
                        print(f"✅ Converting to 1:1 (closer to image dimensions {width}x{height})")
                    
                    return preserved_ratio
                    
            except Exception as e:
                print(f"⚠️ Could not analyze image file {inspiration_path}: {e}")
                print("🔄 Falling back to prompt analysis...")
        
        # Fallback: Extract aspect ratio from the original prompt
        import re
        ar_pattern = r'--ar\s+(\d+):(\d+)'
        match = re.search(ar_pattern, inspiration_prompt)
        
        if not match:
            print("⚠️ No aspect ratio found in original prompt, defaulting to 9:16")
            return "9:16"
        
        original_width = int(match.group(1))
        original_height = int(match.group(2))
        original_ratio = original_width / original_height
        
        print(f"📐 Original aspect ratio from prompt: {original_width}:{original_height} (ratio: {original_ratio:.2f})")
        
        # Determine which standard ratio is closest (only 1:1 or 9:16 allowed)
        ratio_9_16 = 9 / 16  # ≈ 0.56
        ratio_1_1 = 1 / 1    # = 1.0
        
        # Calculate which is closer
        diff_9_16 = abs(original_ratio - ratio_9_16)
        diff_1_1 = abs(original_ratio - ratio_1_1)
        
        if diff_9_16 <= diff_1_1:
            preserved_ratio = "9:16"
            print(f"✅ Converting to 9:16 (closer to original {original_width}:{original_height})")
        else:
            preserved_ratio = "1:1"
            print(f"✅ Converting to 1:1 (closer to original {original_width}:{original_height})")
        
        return preserved_ratio

    def extract_visual_style_elements(self, inspiration_prompt: str) -> Dict[str, str]:
        """Extract mood, vibe, colors, filters, and other visual style elements from the original prompt"""
        print("🎨 Extracting visual style elements...")
        
        if not self.openai_api_key:
            print("❌ OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
            return {"mood": "", "colors": "", "filters": "", "style_notes": ""}
        
        system_prompt = """You are an expert at analyzing Midjourney prompts and extracting visual style elements.

Your job is to analyze a prompt and extract the key visual style elements that define the mood, vibe, colors, and filters. Look for:

1. MOOD/VIBE: Emotional tone, atmosphere, feeling (e.g., "joyful", "mysterious", "cozy", "dramatic")
2. COLORS: Color palette, lighting, color schemes (e.g., "warm tones", "blue lighting", "golden hour")
3. FILTERS: Visual effects, post-processing, style modifiers (e.g., "grainy texture", "soft focus", "high contrast")
4. STYLE NOTES: Any other visual elements that should be preserved (e.g., "studio lighting", "shallow depth of field")

Return ONLY a JSON object with this structure:
{
  "mood": "extracted mood/vibe elements",
  "colors": "extracted color/lighting elements", 
  "filters": "extracted filter/effect elements",
  "style_notes": "other important visual style elements to preserve"
}"""
        
        user_prompt = f"""Analyze this Midjourney prompt and extract the visual style elements:

PROMPT:
{inspiration_prompt}

Extract the mood, colors, filters, and other visual style elements that should be preserved when creating variations."""
        
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=300,
                temperature=0.1
            )
            
            json_text = response.choices[0].message.content.strip()
            
            # Try to parse the JSON response
            try:
                style_elements = json.loads(json_text)
                mood = style_elements.get('mood', '')
                colors = style_elements.get('colors', '')
                filters = style_elements.get('filters', '')
                style_notes = style_elements.get('style_notes', '')
                
                result = {
                    'mood': mood,
                    'colors': colors,
                    'filters': filters,
                    'style_notes': style_notes
                }
                
                # Save the analysis
                analysis_data = {
                    'inspiration_prompt': inspiration_prompt,
                    'style_analysis': result,
                    'timestamp': time.time()
                }
                
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"style_analysis_{timestamp}.json"
                with open(f'prompt_templates/analysis/{filename}', 'w') as f:
                    json.dump(analysis_data, f, indent=2)
                
                print(f"✅ Extracted style elements:")
                if mood: print(f"   🎭 Mood: {mood}")
                if colors: print(f"   🌈 Colors: {colors}")
                if filters: print(f"   🎨 Filters: {filters}")
                if style_notes: print(f"   📝 Style notes: {style_notes}")
                
                return result
                
            except json.JSONDecodeError as e:
                print(f"❌ Failed to parse style analysis JSON: {e}")
                print(f"📄 Raw response: {json_text}")
                return {"mood": "", "colors": "", "filters": "", "style_notes": ""}
                
        except Exception as e:
            print(f"❌ Error extracting style elements: {e}")
            return {"mood": "", "colors": "", "filters": "", "style_notes": ""}

    def analyze_inspiration_type(self, inspiration_prompt: str) -> Dict[str, str]:
        """Analyze the inspiration prompt to determine the type of subject using AI"""
        print("🔍 Analyzing inspiration type with AI...")
        
        if not self.openai_api_key:
            print("❌ OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
            return {"subject_type": "generic_subject", "confidence": 0}
        
        system_prompt = """You are an expert at analyzing Midjourney prompts and categorizing the main subject type.

Your job is to analyze a prompt and determine what type of subject it contains. Common subject types include:

1. famous_character - Recognizable characters from movies, comics, literature, pop culture
2. furry_animal - Cute animals, especially baby or miniature versions
3. insect_creature - Small insects, bugs, or tiny creatures
4. mythical_creature - Fantasy creatures, dragons, unicorns, etc.
5. human_person - Real people, portraits, human subjects
6. object_item - Inanimate objects, tools, items
7. landscape_scene - Nature scenes, environments, settings
8. abstract_concept - Abstract ideas, emotions, concepts
9. vehicle_machine - Cars, planes, robots, machinery
10. food_drink - Edible items, beverages, culinary subjects
11. generic_subject - General subjects that don't fit other categories

Return ONLY a JSON object with this structure:
{
  "subject_type": "the_category_name",
  "confidence": 0.95,
  "reasoning": "brief explanation of why this category was chosen"
}"""
        
        user_prompt = f"""Analyze this Midjourney prompt and determine the subject type:

PROMPT:
{inspiration_prompt}

What type of subject does this prompt contain? Choose the most appropriate category and provide your reasoning."""
        
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=200,
                temperature=0.1
            )
            
            json_text = response.choices[0].message.content.strip()
            
            # Try to parse the JSON response
            try:
                analysis = json.loads(json_text)
                subject_type = analysis.get('subject_type', 'generic_subject')
                confidence = analysis.get('confidence', 0.5)
                reasoning = analysis.get('reasoning', 'No reasoning provided')
                
                result = {
                    'subject_type': subject_type,
                    'confidence': confidence,
                    'reasoning': reasoning
                }
                
                print(f"✅ AI detected subject type: {subject_type} (confidence: {confidence})")
                print(f"💡 Reasoning: {reasoning}")
                
                # Save analysis for reference
                analysis_data = {
                    'inspiration_prompt': inspiration_prompt[:200] + "..." if len(inspiration_prompt) > 200 else inspiration_prompt,
                    'analysis': result,
                    'timestamp': time.time()
                }
                
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"subject_analysis_{timestamp}.json"
                with open(f'prompt_templates/analysis/{filename}', 'w', encoding='utf-8') as f:
                    json.dump(analysis_data, f, indent=2)
                
                return result
                
            except json.JSONDecodeError as e:
                print(f"❌ Error parsing JSON response: {e}")
                print(f"📄 Raw response: {json_text}")
                return {"subject_type": "generic_subject", "confidence": 0, "reasoning": "JSON parsing failed"}
            
        except Exception as e:
            print(f"❌ Error analyzing inspiration type: {e}")
            return {"subject_type": "generic_subject", "confidence": 0, "reasoning": f"Error: {str(e)}"}

    def generate_semantic_placeholders_json(self, template: str, inspiration_prompt: str) -> Dict[str, Dict[str, str]]:
        """Generate semantic placeholders JSON based on the actual placeholders found in the template"""
        print("🤖 Generating semantic placeholders JSON from template...")
        
        if not self.openai_api_key:
            print("❌ OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
            return {}
        
        # Extract placeholders from template
        placeholders = re.findall(r'\[([^\]]+)\]', template)
        
        if not placeholders:
            print("❌ No placeholders found in template")
            return {}
        
        system_prompt = """You are an expert at analyzing Midjourney prompt templates and creating semantic descriptions for placeholders.

Your job is to analyze each placeholder in a template and create a JSON structure that describes:
1. What each placeholder represents semantically
2. What type of content should replace it
3. Examples of appropriate replacements
4. The category or theme it represents

This is for creating image sequences or collages where each image maintains the same essence and feel while varying specific elements.

Return ONLY a valid JSON object with this structure:
{
  "PLACEHOLDER_NAME": {
    "description": "clear description of what this placeholder represents",
    "category": "semantic category (e.g., 'subject', 'object', 'feature', 'setting', 'style')",
    "examples": ["example1", "example2", "example3"],
    "guidance": "specific guidance on how to fill this placeholder"
  }
}"""
        
        user_prompt = f"""Analyze this Midjourney prompt template and create semantic descriptions for each placeholder:

ORIGINAL INSPIRATION PROMPT:
{inspiration_prompt}

TEMPLATE WITH PLACEHOLDERS:
{template}

PLACEHOLDERS FOUND: {', '.join(placeholders)}

Create a JSON object that describes what each placeholder represents and how it should be filled to maintain the same essence and feel as the original inspiration. Focus on maintaining visual impact, recognizability, and emotional consistency."""
        
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=800,
                temperature=0.3
            )
            
            json_text = response.choices[0].message.content.strip()
            
            # Try to parse the JSON response
            try:
                semantic_placeholders = json.loads(json_text)
                print(f"✅ Generated semantic placeholders JSON: {json.dumps(semantic_placeholders, indent=2)}")
                
                # Save to file for reference
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"semantic_placeholders_{timestamp}.json"
                with open(f'prompt_templates/semantic_placeholders/{filename}', 'w', encoding='utf-8') as f:
                    json.dump(semantic_placeholders, f, indent=2)
                
                return semantic_placeholders
                
            except json.JSONDecodeError as e:
                print(f"❌ Error parsing JSON response: {e}")
                print(f"📄 Raw response: {json_text}")
                return {}
            
        except Exception as e:
            print(f"❌ Error generating semantic placeholders JSON: {e}")
            return {}

    def generate_dynamic_placeholder_meaning(self, placeholder: str, template: str, inspiration_prompt: str) -> str:
        """Use OpenAI to dynamically determine what a placeholder means in the context of maintaining the same essence and feel"""
        print(f"�� Generating dynamic meaning for placeholder: {placeholder}")
        
        if not self.openai_api_key:
            print("❌ OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
            return f"Replace {placeholder} with appropriate content"
        
        system_prompt = """You are an expert at analyzing Midjourney prompts and understanding the semantic meaning of placeholders in the context of creating image sequences or collages.

Your job is to analyze what a placeholder like [XXX] means in the context of:
1. The original inspiration prompt
2. The template that was created from it
3. The goal of maintaining the same essence and feel while creating variety

You should determine:
- What type of content should replace this placeholder
- What characteristics it should have to maintain the original's impact
- Examples of appropriate replacements
- The semantic category or theme it represents

Return a clear, concise description of what this placeholder represents and how it should be filled to maintain the original's essence and feel."""
        
        user_prompt = f"""Analyze this placeholder in the context of creating a prompt template for image generation:

ORIGINAL INSPIRATION PROMPT:
{inspiration_prompt}

TEMPLATE WITH PLACEHOLDER:
{template}

PLACEHOLDER TO ANALYZE: {placeholder}

What does this placeholder represent? What type of content should replace it to maintain the same essence and feel as the original inspiration? Provide:
1. A clear description of what this placeholder means
2. The type of content that should replace it
3. Examples of appropriate replacements
4. The semantic category it represents

Focus on maintaining the visual impact, recognizability, and emotional feel of the original inspiration."""
        
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=300,
                temperature=0.3
            )
            
            meaning = response.choices[0].message.content.strip()
            print(f"✅ Generated dynamic meaning: {meaning}")
            return meaning
            
        except Exception as e:
            print(f"❌ Error generating dynamic placeholder meaning: {e}")
            return f"Replace {placeholder} with appropriate content that maintains the original style and mood"

    def step2_create_prompt_template(self, inspiration_prompt: str, inspiration_path: str = "") -> Optional[str]:
        """Step 2: Create a prompt template using Gemini with simple placeholders"""
        print("\n🔄 Step 2: Creating prompt template with Gemini...")
        
        if not self.gemini_api_key:
            print("❌ Gemini API key not found. Please set GEMINI_API_KEY environment variable.")
            return None
        
        # Detect and preserve the aspect ratio
        preserved_ar = self.detect_and_preserve_aspect_ratio(inspiration_prompt, inspiration_path)
        
        # Extract visual style elements
        style_elements = self.extract_visual_style_elements(inspiration_prompt)
        
        system_prompt = f"""You are an expert at creating Midjourney prompt templates. Your job is to create a template with simple placeholders that can be used to generate similar prompts with different subjects while maintaining the same essence and feel.

CRITICAL MIDJOURNEY PARAMETER RULES:
1. Use the preserved aspect ratio: --ar {preserved_ar}
2. Keep ALL other Midjourney parameters exactly as they appear in the original prompt
3. Common valid parameters:
   - --ar (aspect ratio): --ar 9:16, --ar 1:1 (use {preserved_ar})
   - --v (version): --v 6, --v 5.2, --v 5, --v 4, --v 3, --v 2, --v 1
   - --s (stylize): --s 0 to --s 1000
   - --c (chaos): --c 0 to --c 100
   - --q (quality): --q 0.25, --q 0.5, --q 1, --q 2
   - --niji (anime style): --niji 5, --niji 6
   - --style (style): --style raw, --style 4a, --style 4b, --style 4c
4. Parameters must be at the very end of the prompt
5. No text should come after the parameters

VISUAL STYLE PRESERVATION:
- MOOD/VIBE: {style_elements.get('mood', 'Preserve the original mood and atmosphere')}
- COLORS: {style_elements.get('colors', 'Preserve the original color palette and lighting')}
- FILTERS: {style_elements.get('filters', 'Preserve the original visual effects and filters')}
- STYLE NOTES: {style_elements.get('style_notes', 'Preserve other important visual elements')}

TEMPLATE RULES:
1. Replace the main subject and its key features with simple placeholders like [SUBJECT], [FEATURE], [OBJECT], etc.
2. Keep the style, mood, and technical parameters exactly the same
3. Don't change the overall structure or flow of the prompt
4. Keep the same level of detail and specificity
5. Use 2-4 placeholders maximum to keep it manageable
6. Focus on the most important elements that define the essence and feel of the image
7. IMPORTANT: Use --ar {preserved_ar} for the aspect ratio
8. CRITICAL: Preserve all visual style elements (mood, colors, filters, lighting) exactly as they appear in the original

Return ONLY the template with simple placeholders, no explanations."""
        
        user_prompt = f"""Create a Midjourney prompt template from this inspiration prompt:

{inspiration_prompt}

Replace the main subject and key features with simple placeholders while maintaining the exact style, technical parameters, and Midjourney syntax. Focus on maintaining the essence and feel of the original.

IMPORTANT: Use --ar {preserved_ar} for the aspect ratio (preserved from original)."""
        
        try:
            response = self.gemini_model.generate_content([system_prompt, user_prompt])
            template = response.text.strip()
            
            # Save template for reference
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"generated_template_{timestamp}.txt"
            with open(f'prompt_templates/templates/{filename}', 'w', encoding='utf-8') as f:
                f.write(f"Template:\n{template}")
            
            print(f"✅ Generated template with simple placeholders: {template}")
            return template
            
        except Exception as e:
            print(f"❌ Error creating template with Gemini: {e}")
            return None

    def validate_midjourney_prompt(self, prompt: str) -> bool:
        """Validate that a prompt is properly formatted for Midjourney"""
        if not prompt:
            return False
        
        import re
        
        # Check for reasonable length
        if len(prompt) < 20 or len(prompt) > 2000:
            print("⚠️ Prompt length is outside reasonable bounds")
            return False
        
        # Extract all Midjourney parameters
        param_pattern = r'--([a-z]+)\s+([^\s]+)'
        params = re.findall(param_pattern, prompt)
        
        if not params:
            print("⚠️ No Midjourney parameters found")
            return False
        
        # Validate each parameter
        valid_params = {
            'ar': r'^(9:16|1:1)$',  # only allow 9:16 or 1:1 aspect ratios
            'v': r'^[1-6](\.\d+)?$',  # version like 6, 5.2, 4, 3, 2, 1
            's': r'^\d+$',  # stylize 0-1000
            'c': r'^\d+$',  # chaos 0-100
            'q': r'^(0\.25|0\.5|1|2)$',  # quality 0.25, 0.5, 1, 2
            'niji': r'^[5-6]$',  # niji 5 or 6
            'style': r'^(raw|4a|4b|4c)$',  # style raw, 4a, 4b, 4c
            'tile': r'^$',  # tile (no value)
            'weird': r'^\d+$',  # weird 0-3000
            'repeat': r'^\d+$',  # repeat 1-40
        }
        
        for param_name, param_value in params:
            if param_name not in valid_params:
                print(f"⚠️ Unknown Midjourney parameter: --{param_name}")
                return False
            
            pattern = valid_params[param_name]
            if not re.match(pattern, param_value):
                print(f"⚠️ Invalid value for --{param_name}: {param_value}")
                return False
        
        # Check that parameters are at the end
        last_param = params[-1]
        last_param_text = f"--{last_param[0]} {last_param[1]}"
        if not prompt.strip().endswith(last_param_text.strip()):
            print("⚠️ Midjourney parameters should be at the end of the prompt")
            return False
        
        return True

    def cleanup_midjourney_prompt(self, prompt: str) -> str:
        """Clean up a Midjourney prompt to ensure proper formatting"""
        if not prompt:
            return prompt
        
        import re
        
        # Remove any quotes or extra formatting
        prompt = prompt.strip()
        if prompt.startswith('"') and prompt.endswith('"'):
            prompt = prompt[1:-1]
        if prompt.startswith("'") and prompt.endswith("'"):
            prompt = prompt[1:-1]
        
        # Remove any trailing punctuation that might interfere with parameters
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
        
        # Fix invalid version numbers (common mistakes)
        prompt = re.sub(r'--v\s+4\.2', '--v 4', prompt)  # Fix invalid 4.2 to 4
        prompt = re.sub(r'--v\s+6\.1', '--v 6', prompt)  # Fix invalid 6.1 to 6
        prompt = re.sub(r'--v\s+(\d+)\.(\d{2,})', r'--v \1', prompt)  # Fix any invalid decimal versions
        
        # Ensure parameters are properly formatted
        prompt = re.sub(r'--ar\s+(\d+)\s*:\s*(\d+)', r'--ar \1:\2', prompt)  # Fix aspect ratio spacing
        prompt = re.sub(r'--v\s+(\d+)', r'--v \1', prompt)  # Fix version spacing
        
        return prompt

    def step3_generate_prompts(self, template: str, num_prompts: int = 3, inspiration_prompt: str = "", inspiration_path: str = "", tag_id: int = None) -> List[str]:
        """Step 3: Generate multiple prompts using OpenAI with novelty buffer and dynamic placeholder meaning"""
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
        
        # Detect and preserve the aspect ratio
        preserved_ar = self.detect_and_preserve_aspect_ratio(inspiration_prompt, inspiration_path)
        
        # Extract visual style elements
        style_elements = self.extract_visual_style_elements(inspiration_prompt)
        
        # Generate semantic placeholders JSON
        semantic_placeholders = self.generate_semantic_placeholders_json(template, inspiration_prompt)
        
        generated_prompts = []
        
        for attempt in range(num_prompts):
            print(f"\n🔄 Generating prompt {attempt + 1}/{num_prompts}")
            
            # Dynamic threshold adjustment - start with original threshold and lower it with each failed attempt
            current_threshold = self.similarity_threshold
            threshold_reduction = 0.05  # Reduce by 0.05 each time
            
            # Create novelty-aware prompt
            novelty_constraint = ""
            if self.novelty_buffer:
                # Get a sample of existing prompts for the constraint
                sample_prompts = list(self.novelty_buffer)[:5]  # Show first 5
                novelty_constraint = f"\n\nNOVELTY CONSTRAINT: Do not repeat any of these previous outputs:\n" + "\n".join([f"- {p}" for p in sample_prompts])
            
            # Create replacement instructions from semantic placeholders JSON
            replacement_instructions = []
            for placeholder, details in semantic_placeholders.items():
                if isinstance(details, dict):
                    description = details.get('description', 'Replace with appropriate content')
                    examples = details.get('examples', [])
                    guidance = details.get('guidance', '')
                    
                    instruction = f"• [{placeholder}]: {description}"
                    if examples:
                        instruction += f"\n  Examples: {', '.join(examples[:3])}"
                    if guidance:
                        instruction += f"\n  Guidance: {guidance}"
                    
                    replacement_instructions.append(instruction)
                else:
                    replacement_instructions.append(f"• [{placeholder}]: {details}")
            
            replacement_instructions_text = "\n".join(replacement_instructions)
            
            system_prompt = f"""You are an expert at filling Midjourney prompt templates with dynamic placeholder replacement. You will be given a template with placeholders and you need to replace them with appropriate content that maintains the same essence and feel as the original inspiration.

The template has these placeholders: {', '.join(placeholders)}

DYNAMIC REPLACEMENT INSTRUCTIONS:
{replacement_instructions_text}

VISUAL STYLE PRESERVATION (CRITICAL):
- MOOD/VIBE: {style_elements.get('mood', 'Preserve the original mood and atmosphere')}
- COLORS: {style_elements.get('colors', 'Preserve the original color palette and lighting')}
- FILTERS: {style_elements.get('filters', 'Preserve the original visual effects and filters')}
- STYLE NOTES: {style_elements.get('style_notes', 'Preserve other important visual elements')}

CRITICAL MIDJOURNEY PARAMETER RULES:
1. Use the preserved aspect ratio: --ar {preserved_ar}
2. Keep ALL other Midjourney parameters exactly as they appear in the template
3. Common valid parameters:
   - --ar (aspect ratio): --ar 9:16, --ar 1:1 (use {preserved_ar})
   - --v (version): --v 6, --v 5.2, --v 5, --v 4, --v 3, --v 2, --v 1
   - --s (stylize): --s 0 to --s 1000
   - --c (chaos): --c 0 to --c 100
   - --q (quality): --q 0.25, --q 0.5, --q 1, --q 2
   - --niji (anime style): --niji 5, --niji 6
   - --style (style): --style raw, --style 4a, --style 4b, --style 4c
4. Parameters must be at the very end of the prompt
5. No text should come after the parameters

CONTENT RULES:
1. Replace each placeholder with appropriate, creative content that matches the dynamic replacement instructions
2. Maintain the exact same style, mood, and structure as the original
3. NEVER add extra text after the Midjourney parameters
4. NEVER add explanations, quotes, or additional formatting
5. The prompt must end exactly with the Midjourney parameters
6. Return ONLY the completed prompt text, nothing else
7. Ensure the replacement maintains the same essence and feel as the original inspiration
8. IMPORTANT: Use --ar {preserved_ar} for the aspect ratio
9. CRITICAL: Preserve all visual style elements (mood, colors, filters, lighting) exactly as they appear in the original{novelty_constraint}"""
            
            user_prompt = f"""Fill this Midjourney prompt template by replacing the placeholders:

{template}

Replace the placeholders with creative, appropriate content while maintaining the style and technical parameters.

CRITICAL: The prompt must end exactly with the Midjourney parameters. Do not add any text after the parameters.
IMPORTANT: Use --ar {preserved_ar} for the aspect ratio."""
            
            # Generate with retries for novelty and dynamic threshold adjustment
            for retry in range(self.max_retries):
                # Adjust threshold based on retry number
                adjusted_threshold = current_threshold - (retry * threshold_reduction)
                adjusted_threshold = max(0.3, adjusted_threshold)  # Don't go below 0.3
                
                if retry > 0:
                    print(f"🔄 Retry {retry + 1}/{self.max_retries} - Lowering similarity threshold to {adjusted_threshold:.3f}")
                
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
                    
                    # Clean up the prompt
                    generated_prompt = self.cleanup_midjourney_prompt(generated_prompt)
                    
                    # Validate the prompt
                    if not self.validate_midjourney_prompt(generated_prompt):
                        print("❌ Generated prompt failed validation")
                        continue
                    
                    # Check similarity with existing prompts using adjusted threshold
                    if self.check_similarity_with_threshold(generated_prompt, tag_id, adjusted_threshold):
                        print(f"⚠️ Prompt too similar to existing ones (retry {retry + 1}/{self.max_retries}, threshold: {adjusted_threshold:.3f})")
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
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"generated_prompts_{timestamp}.txt"
                with open(f'prompt_templates/generated_prompts/{filename}', 'w', encoding='utf-8') as f:
                    for i, prompt in enumerate(generated_prompts, 1):
                        f.write(f"Prompt {i}:\n{prompt}\n\n")
        
        print(f"✅ Successfully generated {len(generated_prompts)} novel prompts")
        return generated_prompts

    def step4_generate_image(self, prompt: str, inspiration_path: str = "") -> Optional[List[str]]:
        """Step 4: Generate image using Apiframe"""
        print("\n🔄 Step 4: Generating image with Apiframe...")
        
        if not self.apiframe_api_key:
            print("❌ Apiframe API key not found. Please set APIFRAME_API_KEY environment variable.")
            return None
        
        print(f"📝 Sending prompt to Apiframe: {prompt}")
        
        # Extract aspect ratio from prompt for apiframe
        aspect_ratio = "3:2"  # Default aspect ratio
        import re
        ar_match = re.search(r'--ar\s+(\d+:\d+)', prompt)
        if ar_match:
            aspect_ratio = ar_match.group(1)
        
        # Submit image generation request to apiframe
        payload = {
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
        }
        
        try:
            response = requests.post(
                f"{self.apiframe_base_url}/imagine",
                json=payload,
                headers=self.apiframe_headers,
                verify=True,
                timeout=30
            )
            
            print(f"📊 Response status: {response.status_code}")
            print(f"📄 Response text: {response.text}")
            
            if response.status_code in [200, 201]:
                response_data = response.json()
                parent_task_id = response_data['task_id']
                print(f"✅ Image generation job submitted: {parent_task_id}")
                
                # Wait for completion
                return self.wait_for_image_completion(parent_task_id, inspiration_path)
            else:
                print(f"❌ Error submitting job: {response.status_code}")
                print(f"📄 Response content: {response.text}")
                return None
                
        except Exception as e:
            print(f"❌ Error submitting image generation: {e}")
            return None

    def wait_for_image_completion(self, parent_task_id: str, inspiration_path: str = "", max_wait_time: int = 300) -> Optional[List[str]]:
        """Wait for image generation to complete and download the result"""
        print(f"⏳ Waiting for image generation to complete...")
        
        start_time = time.time()
        
        while time.time() - start_time < max_wait_time:
            try:
                # Check status using apiframe fetch endpoint
                payload = {
                    "task_id": parent_task_id
                }
                
                response = requests.post(
                    f"{self.apiframe_base_url}/fetch",
                    json=payload,
                    headers=self.apiframe_headers,
                    verify=True,
                    timeout=30
                )
                
                print(f"📄 Fetch response: {response.text}")
                
                if response.status_code == 200:
                    status_data = response.json()
                    status = status_data.get('status', 'unknown')
                    
                    if status == 'finished':
                        print("✅ Image generation completed!")
                        
                        # Get the image URLs from the response (apiframe returns image_urls array)
                        image_urls = status_data.get('image_urls', [])
                        
                        if image_urls:
                            print(f"📸 Found {len(image_urls)} images to download")
                            
                            downloaded_paths = []
                            for i, image_url in enumerate(image_urls, 1):
                                # Detect image format from inspiration path
                                detected_format = self.detect_image_format(inspiration_path) if inspiration_path else "png"
                                filename = self.generate_filename_with_format(f"generated_image_{int(time.time())}_{i}", detected_format)
                                filepath = self.download_image(image_url, filename)
                                if filepath:
                                    downloaded_paths.append(filepath)
                                    print(f"✅ Downloaded image {i}: {filepath}")
                                else:
                                    print(f"❌ Failed to download image {i}")
                            
                            if downloaded_paths:
                                print(f"🎉 Successfully downloaded {len(downloaded_paths)} images")
                                return downloaded_paths  # Return all downloaded paths
                            else:
                                print("❌ Failed to download any images")
                                return None
                        else:
                            print("❌ No image URLs found in response")
                            print(f"📄 Full response: {status_data}")
                            return None
                            
                    elif status == 'failed':
                        print("❌ Image generation failed")
                        if 'error' in status_data:
                            print(f"📄 Error details: {status_data['error']}")
                        return None
                    elif status == 'pending' or status == 'processing' or status == 'staged':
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

    def process_single_prompt(self, prompt: str, prompt_number: int, total_prompts: int, inspiration_name: str, inspiration_path: str, tag_id: int) -> Dict[str, Any]:
        """Process a single prompt with image generation and database operations"""
        print(f"\n🔄 Processing Prompt {prompt_number}/{total_prompts}")
        print("-" * 50)
        print(f"📝 Prompt: {prompt}")
        
        # Step 4: Generate images (4 images from apiframe)
        image_paths = self.step4_generate_image(prompt, inspiration_path)
        if not image_paths:
            print(f"❌ Failed to generate images for prompt {prompt_number}")
            return {"prompt_number": prompt_number, "success": False, "processed_images": []}
        
        # Process each generated image
        processed_images = []
        for i, image_path in enumerate(image_paths, 1):
            print(f"\n📸 Processing image {i}/{len(image_paths)}")
            
            # Detect image format from inspiration path
            detected_format = self.detect_image_format(inspiration_path)
            
            # Generate unique filename with detected format
            filename = self.generate_filename_with_format(f"generated_image_{int(time.time())}_{uuid.uuid4().hex[:8]}", detected_format)
            filename_without_ext = os.path.splitext(filename)[0]
            
            # Step 8: Upload to Azure
            print("🔄 Step 8: Uploading to Azure...")
            azure_path = self.step8_upload_to_azure(image_path, inspiration_name, filename)
            if not azure_path:
                print(f"❌ Failed to upload image {i} to Azure")
                continue
            
            # Step 9: Create overlay record
            print("🔄 Step 9: Creating Overlay Record...")
            overlay_id = self.step9_create_overlay(filename_without_ext, prompt)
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
        
        return {
            'prompt_number': prompt_number,
            'success': True,
            'prompt': prompt,
            'processed_images': processed_images
        }

    def process_single_inspiration(self, inspiration_name: str, inspiration_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a single inspiration with its N prompts"""
        print(f"\n{'='*60}")
        print(f"🎯 Processing Inspiration: {inspiration_name}")
        print(f"{'='*60}")
        
        # Extract data
        inspiration_prompt = inspiration_data['prompt']
        inspiration_path = inspiration_data['path']
        num_prompts = inspiration_data.get('N', 1)
        
        print(f"📝 Original prompt: {inspiration_prompt[:100]}...")
        print(f"📁 Image path: {inspiration_path}")
        print(f"🎯 Target prompts: {num_prompts}")
        
        # Step 2: Create prompt template with intelligent analysis
        template = self.step2_create_prompt_template(inspiration_prompt, inspiration_path)
        if not template:
            print("❌ Failed to create prompt template")
            return {"inspiration_name": inspiration_name, "success": False}
        
        # Step 5: Create or find edit profile
        print("\n🔄 Step 5: Creating/Finding Edit Profile...")
        edit_profile_id = self.step5_create_or_find_edit_profile(inspiration_name)
        if not edit_profile_id:
            print("❌ Failed to create/find edit profile")
            return {"inspiration_name": inspiration_name, "success": False}
        
        # Step 6: Create or find tag
        print("\n🔄 Step 6: Creating/Finding Tag...")
        tag_id = self.step6_create_or_find_tag(inspiration_name)
        if not tag_id:
            print("❌ Failed to create/find tag")
            return {"inspiration_name": inspiration_name, "success": False}
        
        # Step 7: Copy layers (only if this is a new edit profile)
        print("\n🔄 Step 7: Copying Layers...")
        if not self.step7_copy_layers(edit_profile_id, tag_id):
            print("❌ Failed to copy layers")
            return {"inspiration_name": inspiration_name, "success": False}
        
        # Step 3: Generate multiple prompts with novelty buffer and dynamic placeholder meaning
        generated_prompts = self.step3_generate_prompts(template, num_prompts, inspiration_prompt, inspiration_path, tag_id)
        if not generated_prompts:
            print("❌ Failed to generate any prompts")
            return {"inspiration_name": inspiration_name, "success": False}
        
        print(f"✅ Generated {len(generated_prompts)} novel prompts")
        
        # Generate images for each prompt using multithreading
        all_generated_images = []
        
        # Use ThreadPoolExecutor for concurrent processing
        max_workers = min(len(generated_prompts), 4)  # Limit to 4 concurrent threads
        print(f"🚀 Starting multithreaded processing with {max_workers} workers")
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all prompt processing tasks
            future_to_prompt = {
                executor.submit(
                    self.process_single_prompt, 
                    prompt, 
                    prompt_number, 
                    len(generated_prompts), 
                    inspiration_name, 
                    inspiration_path, 
                    tag_id
                ): prompt_number 
                for prompt_number, prompt in enumerate(generated_prompts, 1)
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_prompt):
                prompt_number = future_to_prompt[future]
                try:
                    result = future.result()
                    if result['success']:
                        all_generated_images.append(result)
                        print(f"✅ Prompt {prompt_number} completed successfully!")
                        print(f"📸 Images: {len(result['processed_images'])} images processed and stored")
                    else:
                        print(f"❌ Prompt {prompt_number} failed")
                except Exception as e:
                    print(f"❌ Exception in prompt {prompt_number}: {e}")
        
        # Sort results by prompt number for consistent output
        all_generated_images.sort(key=lambda x: x['prompt_number'])
        
        return {
            "inspiration_name": inspiration_name,
            "success": True,
            "edit_profile_id": edit_profile_id,
            "tag_id": tag_id,
            "prompts_generated": len(generated_prompts),
            "total_images": sum(len(result['processed_images']) for result in all_generated_images),
            "prompt_results": all_generated_images
        }

    def run_workflow(self):
        """Run the complete workflow for all inspirations using multithreading"""
        print("🚀 Starting Multi-Inspiration Image Generation Workflow (Multithreaded)")
        print("=" * 80)
        
        # Step 1: Read inspiration list
        inspiration_list = self.step1_read_inspiration_list()
        if not inspiration_list:
            print("❌ Failed to read inspiration list")
            return
        
        # Process inspirations using multithreading
        all_results = []
        
        # Use ThreadPoolExecutor for concurrent inspiration processing
        max_workers = min(len(inspiration_list), 2)  # Limit to 2 concurrent inspirations
        print(f"🚀 Starting multithreaded inspiration processing with {max_workers} workers")
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all inspiration processing tasks
            future_to_inspiration = {
                executor.submit(self.process_single_inspiration, inspiration_name, inspiration_data): inspiration_name
                for inspiration_name, inspiration_data in inspiration_list.items()
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_inspiration):
                inspiration_name = future_to_inspiration[future]
                try:
                    result = future.result()
                    all_results.append(result)
                    
                    if not result['success']:
                        print(f"❌ Failed to process inspiration: {inspiration_name}")
                    else:
                        print(f"✅ Completed processing inspiration: {inspiration_name}")
                        
                except Exception as e:
                    print(f"❌ Exception in inspiration {inspiration_name}: {e}")
                    all_results.append({"inspiration_name": inspiration_name, "success": False})
        
        # Summary
        print("\n" + "=" * 80)
        print("🎉 Multi-Inspiration Workflow finished!")
        print(f"📊 Processed {len(all_results)} inspirations")
        print(f"📊 Novelty buffer size: {len(self.novelty_buffer)} total prompts")
        
        successful_results = [r for r in all_results if r['success']]
        total_images = sum(r['total_images'] for r in successful_results)
        total_prompts = sum(r['prompts_generated'] for r in successful_results)
        
        print(f"📸 Total images processed and stored: {total_images}")
        print(f"📝 Total prompts generated: {total_prompts}")
        
        for result in successful_results:
            print(f"\n📁 Inspiration: {result['inspiration_name']}")
            print(f"   🏷️ Tag ID: {result['tag_id']}")
            print(f"   📋 Edit Profile ID: {result['edit_profile_id']}")
            print(f"   📝 Prompts: {result['prompts_generated']}")
            print(f"   📸 Images: {result['total_images']}")
            
            for prompt_result in result['prompt_results']:
                print(f"     📝 Prompt {prompt_result['prompt_number']}: {prompt_result['prompt'][:60]}...")
                print(f"       📸 Images: {len(prompt_result['processed_images'])} files")
        
        # Save novelty buffer for next run
        self.save_novelty_buffer()
        
        return all_results

def main():
    """Main function to run the test"""
    workflow = MultiInspirationWorkflow()
    workflow.run_workflow()

if __name__ == "__main__":
    main()
