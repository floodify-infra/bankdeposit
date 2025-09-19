#!/usr/bin/env python3
import json
import os
import time
import uuid
import re
import threading
import numpy as np
import hashlib
from typing import Optional, Dict, Any, List, Set
from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image
from io import BytesIO
import sqlalchemy
from sqlalchemy import create_engine, text
from azure.storage.blob import BlobServiceClient
import pathlib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

# Semantic embeddings
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    print("⚠️ sentence-transformers not available, falling back to TF-IDF only")

# Load environment variables
load_dotenv()

class NanoBananaWorkflow:
    def __init__(self):
        # Initialize API keys
        self.gemini_api_key = os.getenv('GOOGLE_API_KEY')
        self.openai_api_key = os.getenv('OPENAI_API_KEY')
        
        # Novelty buffer system with thread safety
        self.novelty_buffer: Set[str] = set()
        self.novelty_buffer_lock = threading.Lock()
        self.vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
        self.similarity_threshold = 0.8  # Reject if similarity > 0.8
        self.max_retries = 3  # Maximum retries for novelty generation
        
        if not self.gemini_api_key:
            print("❌ Error: GOOGLE_API_KEY not found in environment variables")
            print("Please set your Google API key in a .env file or environment variable")
            exit(1)
        
        if not self.openai_api_key:
            print("❌ Error: OPENAI_API_KEY not found in environment variables")
            print("Please set your OpenAI API key in a .env file or environment variable")
            exit(1)
        
        # Initialize clients
        self.gemini_client = genai.Client(api_key=self.gemini_api_key)
        import openai
        self.openai_client = openai.OpenAI(api_key=self.openai_api_key)
        
        print("✅ Gemini client initialized for image generation")
        print("✅ OpenAI client initialized for template creation")
        
        # Initialize database connection
        self.init_database()
        
        # Initialize Azure storage
        self.init_azure_storage()
        
        # Create output directories
        os.makedirs("generated_images", exist_ok=True)
        os.makedirs("nano_banana_results", exist_ok=True)
        os.makedirs("nano_banana_templates", exist_ok=True)
        
        # Load existing novelty buffer and clean it up
        self.load_novelty_buffer()
        self.cleanup_novelty_buffer()
        
        # Initialize caching system
        self.cache = {}
        self.cache_timestamps = {}
        self.cache_ttl = 300  # 5 minutes default TTL
        self.similarity_cache = {}
        self.overlay_cache = {}
        self.overlay_cache_timestamp = 0
        self.overlay_cache_ttl = 60  # 1 minute for overlay cache
        
        # Initialize semantic embedding model
        self.embedding_model = None
        self.semantic_cache = {}
        if SENTENCE_TRANSFORMERS_AVAILABLE:
            try:
                self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
                print("✅ Semantic embedding model loaded: all-MiniLM-L6-v2")
            except Exception as e:
                print(f"⚠️ Failed to load embedding model: {e}")
                self.embedding_model = None
    
    def init_database(self):
        """Initialize database connection"""
        try:
            # Database configuration
            self.mysql_host = os.getenv('MYSQL_HOST')
            self.mysql_database = os.getenv('MYSQL_DATABASE')
            self.mysql_user = os.getenv('MYSQL_USER')
            self.mysql_password = os.getenv('MYSQL_PASSWORD')
            self.ssl_certificate = os.getenv('MYSQL_SSL', '/Users/joe/desktop/ssl_certificate.pem')
            

            if not all([self.mysql_host, self.mysql_database, self.mysql_user, self.mysql_password]):
                print("⚠️ Database environment variables not found, database operations will be skipped")
                self.db_engine = None
                return
            
            # Create database connection string
            connection_string = f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}@{self.mysql_host}/{self.mysql_database}"
            if self.ssl_certificate and os.path.exists(self.ssl_certificate):
                connection_string += f"?ssl_ca={self.ssl_certificate}"
                print(f"✅ Using SSL certificate: {self.ssl_certificate}")
            else:
                print("⚠️ SSL certificate not found, connecting without SSL")
            
            self.db_engine = create_engine(connection_string)
            
            # Test connection
            with self.db_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            
            print("✅ Database connection initialized")
            
        except Exception as e:
            print(f"❌ Database connection failed: {e}")
            self.db_engine = None
    
    def init_azure_storage(self):
        """Initialize Azure Blob Storage client"""
        try:
            connection_string = os.getenv('AZURE_STORAGE_CONNECTION_STRING')
            container_name = os.getenv('AZURE_BLOB_CONTAINER')
            
            if not connection_string or not container_name:
                print("⚠️ Azure storage environment variables not found, Azure operations will be skipped")
                self.blob_service_client = None
                self.container_name = None
                return
            
            self.blob_service_client = BlobServiceClient.from_connection_string(connection_string)
            self.container_name = container_name
            
            # Test connection
            self.blob_service_client.get_container_client(container_name).get_container_properties()
            
            print("✅ Azure Blob Storage initialized")
            
        except Exception as e:
            print(f"❌ Azure storage initialization failed: {e}")
            self.blob_service_client = None
            self.container_name = None
    
    def add_to_novelty_buffer(self, prompt: str):
        """Add a prompt to the novelty buffer (thread-safe)"""
        with self.novelty_buffer_lock:
            self.novelty_buffer.add(prompt.lower().strip())
            print(f"📝 Added to novelty buffer (total: {len(self.novelty_buffer)} prompts)")
    
    def invalidate_overlay_cache(self):
        """Invalidate overlay cache when new overlays are added"""
        self.overlay_cache.clear()
        self.overlay_cache_timestamp = 0
        print("🔄 Overlay cache invalidated")
    
    def save_novelty_buffer(self, filename: str = "novelty_buffer.json"):
        """Save novelty buffer to file for persistence"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(list(self.novelty_buffer), f, indent=2)
            print(f"💾 Saved novelty buffer to {filename}")
        except Exception as e:
            print(f"❌ Error saving novelty buffer: {e}")
    
    def cleanup_novelty_buffer(self):
        """Clean up the novelty buffer by removing duplicates and very similar prompts"""
        print("🧹 Cleaning up novelty buffer...")
        
        with self.novelty_buffer_lock:
            original_size = len(self.novelty_buffer)
            prompts = list(self.novelty_buffer)
            
            # Remove exact duplicates
            unique_prompts = list(set(prompts))
            print(f"📊 Removed {original_size - len(unique_prompts)} exact duplicates")
            
            # Remove very similar prompts (similarity > 0.95)
            if len(unique_prompts) > 1:
                try:
                    # Create TF-IDF vectors
                    tfidf_matrix = self.vectorizer.fit_transform(unique_prompts)
                    similarities = cosine_similarity(tfidf_matrix)
                    
                    # Find pairs with very high similarity
                    to_remove = set()
                    for i in range(len(unique_prompts)):
                        for j in range(i+1, len(unique_prompts)):
                            similarity = similarities[i][j]
                            if similarity > 0.95:  # Very high similarity threshold
                                # Keep the shorter prompt, remove the longer one
                                if len(unique_prompts[i]) <= len(unique_prompts[j]):
                                    to_remove.add(j)
                                else:
                                    to_remove.add(i)
                    
                    # Remove the similar prompts
                    cleaned_prompts = [p for i, p in enumerate(unique_prompts) if i not in to_remove]
                    print(f"📊 Removed {len(unique_prompts) - len(cleaned_prompts)} very similar prompts")
                    
                    # Update the novelty buffer
                    self.novelty_buffer = set(cleaned_prompts)
                    
                except Exception as e:
                    print(f"⚠️ Error in similarity-based cleanup: {e}")
                    # Fallback to just removing exact duplicates
                    self.novelty_buffer = set(unique_prompts)
            else:
                self.novelty_buffer = set(unique_prompts)
            
            final_size = len(self.novelty_buffer)
            print(f"✅ Cleanup complete: {original_size} → {final_size} prompts")
    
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
    
    def get_existing_overlay_prompts(self, tag_id: int) -> List[Dict[str, Any]]:
        """Get existing overlay prompts for a specific tag with metadata"""
        if not self.db_engine:
            print("⚠️ Database not available, skipping overlay prompt retrieval")
            return []
        
        try:
            with self.db_engine.connect() as conn:
                # Get prompts from overlays that are tagged with this tag_id
                result = conn.execute(text("""
                    SELECT o.prompt, o.name, o.similarity_buffer, ot.tag_id
                    FROM overlays o 
                    JOIN overlay_tags ot ON o.id = ot.overlay_id 
                    WHERE ot.tag_id = :tag_id AND o.prompt IS NOT NULL AND o.prompt != ''
                    ORDER BY o.created_at DESC
                    LIMIT 100
                """), {"tag_id": tag_id})
                
                overlays = []
                for row in result.fetchall():
                    overlays.append({
                        'prompt': row[0],
                        'name': row[1],
                        'similarity_buffer': row[2] or 0.7,
                        'tag_id': row[3],
                        'source': 'database'
                    })
                
                print(f"📋 Found {len(overlays)} existing overlay prompts for tag_id {tag_id}")
                return overlays
                
        except Exception as e:
            print(f"❌ Error getting existing overlay prompts: {e}")
            return []
    
    def get_novelty_buffer_prompts_with_tags(self, tag_id: int) -> List[Dict[str, Any]]:
        """Get novelty buffer prompts with tag information for weighted comparison"""
        try:
            with self.novelty_buffer_lock:
                novelty_prompts = []
                for prompt in self.novelty_buffer:
                    # For novelty buffer prompts, we don't have tag info, so we'll treat them as different tag
                    # unless we can infer from the prompt content or store tag info in the future
                    novelty_prompts.append({
                        'prompt': prompt,
                        'name': 'novelty_buffer_prompt',
                        'similarity_buffer': 0.7,  # Default buffer for novelty buffer prompts
                        'tag_id': None,  # No tag info for novelty buffer prompts
                        'source': 'novelty_buffer'
                    })
                
                return novelty_prompts
                
        except Exception as e:
            print(f"⚠️ Error getting novelty buffer prompts: {e}")
            return []
    
    def get_overlays_with_tags_and_buffers(self) -> List[Dict[str, Any]]:
        """Get overlays with their tags and similarity buffers
        
        Note: Requires database schema change:
        ALTER TABLE overlays ADD COLUMN similarity_buffer FLOAT DEFAULT 0.5;
        """
        if not self.db_engine:
            print("⚠️ Database not available, returning empty overlay list")
            return []
        
        try:
            with self.db_engine.connect() as conn:
                result = conn.execute(text("""
                    SELECT o.id, o.name, o.prompt, o.similarity_buffer, ot.tag_id
                    FROM overlays o
                    LEFT JOIN overlay_tags ot ON o.id = ot.overlay_id
                    WHERE o.prompt IS NOT NULL AND o.similarity_buffer IS NOT NULL
                """))
                
                overlays = []
                for row in result.fetchall():
                    overlay_id, name, prompt, similarity_buffer, tag_id = row
                    overlays.append({
                        'id': overlay_id,
                        'name': name,
                        'prompt': prompt,
                        'similarity_buffer': similarity_buffer,
                        'tag_id': tag_id
                    })
                
                print(f"📊 Loaded {len(overlays)} overlays with tags and similarity buffers")
                return overlays
                
        except Exception as e:
            print(f"❌ Error loading overlays with tags and similarity buffers: {e}")
            return []
    
    def check_similarity_with_individual_buffers(self, new_prompt: str, tag_id: int = None) -> bool:
        """Enhanced similarity check using individual similarity buffers and semantic embeddings"""
        if not self.db_engine:
            print("⚠️ Database not available, allowing prompt")
            return True
        
        # Get overlays with their individual similarity buffers
        overlays = self.get_cached_overlays()
        
        # Get novelty buffer prompts with tag information
        novelty_prompts = self.get_novelty_buffer_prompts_with_tags(tag_id)
        
        # Combine database overlays and novelty buffer prompts
        all_prompts_to_check = overlays + novelty_prompts
        
        if not all_prompts_to_check:
            print("📊 No prompts to check against, allowing prompt")
            return True
        
        print(f"🔍 Enhanced similarity check against {len(overlays)} overlays and {len(novelty_prompts)} novelty buffer prompts:")
        
        # Prioritize same-tag overlays first, then limit total checks to prevent memory issues
        same_tag_prompts = []
        diff_tag_prompts = []
        
        for prompt_data in all_prompts_to_check:
            if not prompt_data['prompt']:
                continue
            
            prompt_tag_id = prompt_data.get('tag_id')
            is_same_tag = tag_id and prompt_tag_id and prompt_tag_id == tag_id
            
            if is_same_tag:
                same_tag_prompts.append(prompt_data)
            else:
                diff_tag_prompts.append(prompt_data)
        
        # Limit the number of prompts to check to prevent memory issues
        max_same_tag_checks = 50
        max_diff_tag_checks = 100
        
        same_tag_prompts = same_tag_prompts[:max_same_tag_checks]
        diff_tag_prompts = diff_tag_prompts[:max_diff_tag_checks]
        
        all_prompts_to_check = same_tag_prompts + diff_tag_prompts
        print(f"📊 Checking {len(same_tag_prompts)} same-tag and {len(diff_tag_prompts)} diff-tag prompts (limited for performance)")
        
        rejected_prompts = []
        
        for prompt_data in all_prompts_to_check:
            # Calculate enhanced similarity
            similarities = self.calculate_enhanced_similarity(new_prompt, prompt_data['prompt'])
            combined_score = self.calculate_combined_similarity(similarities)
            
            # Get individual similarity buffer for this prompt
            individual_buffer = prompt_data.get('similarity_buffer', 0.7)
            
            # Determine if this is same tag or different tag for weighting
            prompt_tag_id = prompt_data.get('tag_id')
            is_same_tag = tag_id and prompt_tag_id and prompt_tag_id == tag_id
            
            # Apply tag-based weighting (same factor as database overlays)
            if is_same_tag:
                # Stricter for same tag
                weighted_score = combined_score * 1.0
                weighted_buffer = individual_buffer * 1.0
            else:
                # More lenient for different tags (including novelty buffer prompts)
                weighted_score = combined_score * 0.8
                weighted_buffer = individual_buffer * 0.8
            
            tag_type = "same-tag" if is_same_tag else "diff-tag"
            source_type = prompt_data.get('source', 'unknown')
            
            # Only show detailed output for the first few prompts to avoid spam
            if len(rejected_prompts) < 3:
                print(f"   📊 {prompt_data['name']} ({tag_type}, {source_type}):")
                print(f"      TF-IDF: {similarities.get('tfidf', 0):.3f}")
                print(f"      Semantic: {similarities.get('semantic', 0):.3f}")
                print(f"      Fuzzy: {similarities.get('fuzzy', 0):.3f}")
                print(f"      Keywords: {similarities.get('keyword_overlap', 0):.3f}")
                print(f"      Combined: {combined_score:.3f} (weighted: {weighted_score:.3f})")
                print(f"      Buffer: {individual_buffer:.3f} (weighted: {weighted_buffer:.3f})")
            
            if weighted_score > weighted_buffer:
                rejected_prompts.append({
                    'name': prompt_data['name'],
                    'score': weighted_score,
                    'buffer': weighted_buffer,
                    'tag_type': tag_type,
                    'source': source_type
                })
                
                # Early exit if we find a clear rejection
                if len(rejected_prompts) >= 3:
                    break
        
        if rejected_prompts:
            print(f"   ❌ REJECTED: Too similar to {len(rejected_prompts)} prompt(s):")
            for rejection in rejected_prompts[:3]:  # Show top 3 rejections
                print(f"      - {rejection['name']} ({rejection['tag_type']}, {rejection['source']}): {rejection['score']:.3f} > {rejection['buffer']:.3f}")
            return False
        else:
            print(f"   ✅ ACCEPTED: Passed all individual similarity buffer checks")
            return True
    
    def get_overlays_with_similarity_buffers(self) -> List[Dict[str, Any]]:
        """Legacy method - now uses weighted approach"""
        return self.get_overlays_with_tags_and_buffers()
    
    def check_similarity_with_overlays(self, new_prompt: str, tag_id: int = None) -> bool:
        """Check if new prompt is too similar to any existing overlay based on individual similarity buffers with tag weighting"""
        return self.check_similarity_with_individual_buffers(new_prompt, tag_id)
    
    def check_similarity_with_threshold(self, new_prompt: str, tag_id: int = None, threshold: float = None) -> bool:
        """Enhanced similarity check using individual buffers and semantic embeddings (returns True if TOO SIMILAR)"""
        # This method returns True if the prompt is TOO SIMILAR (should be rejected)
        # The individual buffer check returns False if TOO SIMILAR (should be rejected)
        # So we need to invert the result
        is_acceptable = self.check_similarity_with_individual_buffers(new_prompt, tag_id)
        return not is_acceptable  # Return True if TOO SIMILAR (should be rejected)
    
    def check_similarity(self, new_prompt: str, tag_id: int = None) -> bool:
        """Check if new prompt is too similar to existing overlays using individual similarity buffers"""
        return self.check_similarity_with_individual_buffers(new_prompt, tag_id)
    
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
    
    def get_inspiration_name_from_path(self, inspiration_path: str) -> str:
        """Extract inspiration name from file path (without extension)"""
        return pathlib.Path(inspiration_path).stem
    
    # ==================== CACHING METHODS ====================
    
    def get_cache_key(self, method_name: str, *args) -> str:
        """Generate a cache key for a method call"""
        # Create a hash of the method name and arguments
        key_parts = [method_name] + [str(arg) for arg in args]
        return hashlib.md5('|'.join(key_parts).encode()).hexdigest()
    
    def get_cached_result(self, cache_key: str) -> Optional[Any]:
        """Get a cached result if it exists and is not expired"""
        if cache_key in self.cache:
            timestamp = self.cache_timestamps.get(cache_key, 0)
            if time.time() - timestamp < self.cache_ttl:
                return self.cache[cache_key]
            else:
                # Remove expired cache entry
                del self.cache[cache_key]
                if cache_key in self.cache_timestamps:
                    del self.cache_timestamps[cache_key]
        return None
    
    def set_cached_result(self, cache_key: str, result: Any):
        """Cache a result with current timestamp"""
        self.cache[cache_key] = result
        self.cache_timestamps[cache_key] = time.time()
    
    def clear_cache(self):
        """Clear all caches"""
        self.cache.clear()
        self.cache_timestamps.clear()
        self.similarity_cache.clear()
        self.overlay_cache.clear()
        self.overlay_cache_timestamp = 0
        print("🧹 Cache cleared")
    
    def get_cached_overlays(self) -> List[Dict[str, Any]]:
        """Get overlays from cache or database"""
        current_time = time.time()
        if (current_time - self.overlay_cache_timestamp < self.overlay_cache_ttl and 
            self.overlay_cache):
            print("📊 Using cached overlays")
            return self.overlay_cache
        
        # Fetch from database and cache
        overlays = self.get_overlays_with_tags_and_buffers()
        self.overlay_cache = overlays
        self.overlay_cache_timestamp = current_time
        print("📊 Cached overlays from database")
        return overlays
    
    def get_cached_similarity(self, prompt1: str, prompt2: str) -> float:
        """Get cached similarity or calculate and cache it"""
        # Create a consistent key for the pair (order doesn't matter)
        prompts = sorted([prompt1.lower().strip(), prompt2.lower().strip()])
        cache_key = f"sim_{hashlib.md5('|'.join(prompts).encode()).hexdigest()}"
        
        cached_similarity = self.get_cached_result(cache_key)
        if cached_similarity is not None:
            return cached_similarity
        
        # Calculate similarity
        try:
            all_prompts = prompts + [prompt1.lower().strip(), prompt2.lower().strip()]
            tfidf_matrix = self.vectorizer.fit_transform(all_prompts)
            similarity = cosine_similarity(tfidf_matrix[-2:], tfidf_matrix[-2:])[0][1]
            
            # Cache the result
            self.set_cached_result(cache_key, similarity)
            return similarity
        except Exception as e:
            print(f"⚠️ Error calculating similarity: {e}")
            return 0.0
    
    def calculate_enhanced_similarity(self, prompt1: str, prompt2: str) -> Dict[str, float]:
        """Calculate multiple types of similarity scores"""
        results = {}
        
        # 1. TF-IDF Similarity (existing)
        try:
            processed_prompts = [
                self.preprocess_prompt_for_similarity(prompt1),
                self.preprocess_prompt_for_similarity(prompt2)
            ]
            
            vectorizer = TfidfVectorizer(
                max_features=2000,
                stop_words='english',
                ngram_range=(1, 3),
                min_df=1,
                max_df=0.95
            )
            
            tfidf_matrix = vectorizer.fit_transform(processed_prompts)
            tfidf_similarity = cosine_similarity(tfidf_matrix)[0][1]
            results['tfidf'] = tfidf_similarity
            
        except Exception as e:
            print(f"⚠️ TF-IDF similarity error: {e}")
            results['tfidf'] = 0.0
        
        # 2. Semantic Similarity using embeddings
        if self.embedding_model:
            try:
                cache_key = f"semantic_{hashlib.md5((prompt1 + '|' + prompt2).encode()).hexdigest()}"
                
                if cache_key in self.semantic_cache:
                    results['semantic'] = self.semantic_cache[cache_key]
                else:
                    embeddings = self.embedding_model.encode([prompt1, prompt2])
                    semantic_similarity = cosine_similarity([embeddings[0]], [embeddings[1]])[0][0]
                    results['semantic'] = float(semantic_similarity)
                    self.semantic_cache[cache_key] = results['semantic']
                    
            except Exception as e:
                print(f"⚠️ Semantic similarity error: {e}")
                results['semantic'] = 0.0
        else:
            results['semantic'] = 0.0
        
        # 3. Fuzzy string similarity
        try:
            from difflib import SequenceMatcher
            fuzzy_sim = SequenceMatcher(None, prompt1.lower(), prompt2.lower()).ratio()
            results['fuzzy'] = fuzzy_sim
        except Exception as e:
            print(f"⚠️ Fuzzy similarity error: {e}")
            results['fuzzy'] = 0.0
        
        # 4. Keyword overlap
        try:
            keywords1 = set(self.extract_keywords(prompt1))
            keywords2 = set(self.extract_keywords(prompt2))
            
            if keywords1 and keywords2:
                intersection = len(keywords1.intersection(keywords2))
                union = len(keywords1.union(keywords2))
                jaccard = intersection / union if union > 0 else 0.0
                results['keyword_overlap'] = jaccard
            else:
                results['keyword_overlap'] = 0.0
                
        except Exception as e:
            print(f"⚠️ Keyword overlap error: {e}")
            results['keyword_overlap'] = 0.0
        
        return results
    
    def calculate_combined_similarity(self, similarities: Dict[str, float]) -> float:
        """Calculate weighted combined similarity score"""
        weights = {
            'tfidf': 0.3,           # Traditional text similarity
            'semantic': 0.4,        # Semantic meaning (most important)
            'fuzzy': 0.1,           # Exact string matching
            'keyword_overlap': 0.2  # Important keywords
        }
        
        total_score = 0.0
        total_weight = 0.0
        
        for method, weight in weights.items():
            if method in similarities:
                total_score += similarities[method] * weight
                total_weight += weight
        
        return total_score / total_weight if total_weight > 0 else 0.0
    
    def preprocess_prompt_for_similarity(self, prompt: str) -> str:
        """Enhanced preprocessing for similarity comparison"""
        import re
        
        # Convert to lowercase
        processed = prompt.lower()
        
        # Remove "Change to " prefix if present
        processed = re.sub(r'^change to\s+', '', processed)
        
        # Normalize whitespace
        processed = re.sub(r'\s+', ' ', processed)
        
        # Remove common punctuation that doesn't affect meaning
        processed = re.sub(r'[.,;:!?]', ' ', processed)
        
        # Remove extra whitespace
        processed = processed.strip()
        
        return processed
    
    def extract_keywords(self, prompt: str) -> List[str]:
        """Extract meaningful keywords from prompt"""
        import re
        
        # Remove common words and extract meaningful terms
        stop_words = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by',
            'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did',
            'will', 'would', 'could', 'should', 'may', 'might', 'can', 'this', 'that', 'these', 'those',
            'i', 'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us', 'them'
        }
        
        # Extract words (alphanumeric + some special characters)
        words = re.findall(r'\b[a-zA-Z0-9]+\b', prompt.lower())
        
        # Filter out stop words and short words
        keywords = [word for word in words if word not in stop_words and len(word) > 2]
        
        return keywords
    
    def create_or_get_edit_profile(self, inspiration_name: str) -> Optional[int]:
        """Step 5: Create or get edit_profile in account_edit_profiles table"""
        if not self.db_engine:
            print("⚠️ Database not available, skipping edit_profile creation")
            return None
        
        try:
            with self.db_engine.connect() as conn:
                # Check if edit_profile already exists
                result = conn.execute(text(
                    "SELECT id FROM account_edit_profiles WHERE name = :name"
                ), {"name": inspiration_name})
                
                existing_profile = result.fetchone()
                
                if existing_profile:
                    print(f"✅ Found existing edit_profile: {inspiration_name} (ID: {existing_profile[0]})")
                    return existing_profile[0]
                
                # Create new edit_profile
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
                
                conn.commit()
                profile_id = result.lastrowid
                print(f"✅ Created new edit_profile: {inspiration_name} (ID: {profile_id})")
                return profile_id
                
        except Exception as e:
            print(f"❌ Error creating/getting edit_profile: {e}")
            return None
    
    def create_or_get_tag(self, inspiration_name: str, inspiration_id: int = None) -> Optional[int]:
        """Step 6: Create or get tag with the inspiration name"""
        if not self.db_engine:
            print("⚠️ Database not available, skipping tag creation")
            return None
        
        if not inspiration_id:
            print("❌ inspiration_id is required for tag creation")
            return None
        
        try:
            with self.db_engine.connect() as conn:
                # First, check if a tag already exists for this inspiration_id (using unique constraint)
                result = conn.execute(text(
                    "SELECT id, tag FROM tags WHERE inspiration_id = :inspiration_id"
                ), {"inspiration_id": inspiration_id})
                
                existing_tag = result.fetchone()
                
                if existing_tag:
                    tag_id, existing_tag_name = existing_tag
                    print(f"✅ Found existing tag for inspiration {inspiration_id}: {existing_tag_name} (ID: {tag_id})")
                    
                    # Update the tag name if it's different (in case inspiration name changed)
                    if existing_tag_name != inspiration_name:
                        conn.execute(text("""
                            UPDATE tags SET tag = :name, updated = NOW() 
                            WHERE id = :tag_id
                        """), {"name": inspiration_name, "tag_id": tag_id})
                        print(f"🔄 Updated tag name from '{existing_tag_name}' to '{inspiration_name}'")
                    
                    return tag_id
                
                # Check if a tag with this name already exists (but different inspiration_id)
                result = conn.execute(text(
                    "SELECT id, inspiration_id FROM tags WHERE tag = :name"
                ), {"name": inspiration_name})
                
                existing_tag_by_name = result.fetchone()
                
                if existing_tag_by_name:
                    existing_tag_id, existing_inspiration_id = existing_tag_by_name
                    if existing_inspiration_id is None:
                        # Update existing tag to link it to this inspiration
                        conn.execute(text("""
                            UPDATE tags SET inspiration_id = :inspiration_id, updated = NOW() 
                            WHERE id = :tag_id
                        """), {"inspiration_id": inspiration_id, "tag_id": existing_tag_id})
                        print(f"🔄 Linked existing tag '{inspiration_name}' to inspiration {inspiration_id}")
                        return existing_tag_id
                    else:
                        # Tag exists but is linked to a different inspiration - create new tag
                        print(f"⚠️ Tag '{inspiration_name}' already exists for inspiration {existing_inspiration_id}, creating new tag for inspiration {inspiration_id}")
                
                # Create new tag with inspiration_id
                result = conn.execute(text("""
                    INSERT INTO tags (tag, updated, inspiration_id) 
                    VALUES (:name, NOW(), :inspiration_id)
                """), {"name": inspiration_name, "inspiration_id": inspiration_id})
                
                conn.commit()
                tag_id = result.lastrowid
                print(f"✅ Created new tag: {inspiration_name} (ID: {tag_id}) for inspiration {inspiration_id}")
                return tag_id
                
        except Exception as e:
            print(f"❌ Error creating/getting tag: {e}")
            return None
    
    def create_account_edit_profile_comp_layers(self, edit_profile_id: int, tag_id: int) -> bool:
        """Step 7: Create account_edit_profile_comp_layers copying from edit_profile_id = 6"""
        if not self.db_engine:
            print("⚠️ Database not available, skipping comp_layers creation")
            return False
        
        try:
            with self.db_engine.connect() as conn:
                # Get layers from edit_profile_id = 6
                result = conn.execute(text("""
                    SELECT * FROM account_edit_profile_comp_layers 
                    WHERE edit_profile_id = 6
                """))
                
                layers = result.fetchall()
                
                if not layers:
                    print("❌ No layers found for edit_profile_id = 6")
                    return False
                
                # Insert new layers with updated edit_profile_id and tag_id
                for layer in layers:
                    layer_dict = dict(layer._mapping)
                    layer_dict['edit_profile_id'] = edit_profile_id
                    layer_dict['tag_id'] = tag_id
                    # Remove timestamp fields that don't exist in the schema
                    if 'created_at' in layer_dict:
                        del layer_dict['created_at']
                    if 'updated_at' in layer_dict:
                        del layer_dict['updated_at']
                    
                    # Remove the original id to let it auto-increment
                    if 'id' in layer_dict:
                        del layer_dict['id']
                    
                    # Build dynamic INSERT query
                    columns = ', '.join(layer_dict.keys())
                    placeholders = ', '.join([f':{key}' for key in layer_dict.keys()])
                    
                    conn.execute(text(f"""
                        INSERT INTO account_edit_profile_comp_layers 
                        ({columns}) VALUES ({placeholders})
                    """), layer_dict)
                
                conn.commit()
                print(f"✅ Created {len(layers)} comp_layers for edit_profile_id = {edit_profile_id}")
                return True
                
        except Exception as e:
            print(f"❌ Error creating comp_layers: {e}")
            return False
    
    def upload_to_azure(self, file_path: str, inspiration_name: str, filename: str) -> Optional[str]:
        """Step C: Upload image to Azure Blob Storage"""
        if not self.blob_service_client or not self.container_name:
            print("⚠️ Azure storage not available, skipping upload")
            return None
        
        try:
            # Create blob path
            blob_path = f"static/reactive_overlays/{inspiration_name}/{filename}"
            
            # Upload file
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name, 
                blob=blob_path
            )
            
            with open(file_path, "rb") as data:
                blob_client.upload_blob(data, overwrite=True)
            
            print(f"✅ Uploaded to Azure: {blob_path}")
            return blob_path
            
        except Exception as e:
            print(f"❌ Error uploading to Azure: {e}")
            return None
    
    def create_overlay_record(self, filename: str, prompt: str = None, image_path: str = None) -> Optional[int]:
        """Step D: Create a row in overlays table"""
        if not self.db_engine:
            print("⚠️ Database not available, skipping overlay creation")
            return None
        
        # Default values for images
        duration = 60  # 60 seconds for images
        inflection = -1  # -1 for images
        ext = "png"  # Default extension for generated images
        width = None
        height = None
        
        # Get image dimensions if image_path is provided
        if image_path and os.path.exists(image_path):
            try:
                with Image.open(image_path) as img:
                    width, height = img.size
                    print(f"📐 Image dimensions: {width}x{height}")
            except Exception as e:
                print(f"⚠️ Could not get image dimensions: {e}")
        
        try:
            with self.db_engine.connect() as conn:
                if prompt:
                    # Store the prompt and image properties in the overlays table
                    result = conn.execute(text("""
                        INSERT INTO overlays (name, prompt, uploaded, duration, inflection, ext, width, height, is_image) 
                        VALUES (:name, :prompt, NOW(), :duration, :inflection, :ext, :width, :height, 1)
                    """), {
                        "name": filename, 
                        "prompt": prompt, 
                        "duration": duration, 
                        "inflection": inflection, 
                        "ext": ext, 
                        "width": width, 
                        "height": height
                    })
                else:
                    # Just store the name and image properties without prompt
                    result = conn.execute(text("""
                        INSERT INTO overlays (name, uploaded, duration, inflection, ext, width, height, is_image) 
                        VALUES (:name, NOW(), :duration, :inflection, :ext, :width, :height, 1)
                    """), {
                        "name": filename, 
                        "duration": duration, 
                        "inflection": inflection, 
                        "ext": ext, 
                        "width": width, 
                        "height": height
                    })
                
                conn.commit()
                overlay_id = result.lastrowid
                print(f"✅ Created overlay record: {filename} (ID: {overlay_id}) with duration={duration}, inflection={inflection}, ext={ext}, dimensions={width}x{height}")
                
                # Invalidate overlay cache since we added a new overlay
                self.invalidate_overlay_cache()
                
                return overlay_id
                
        except Exception as e:
            print(f"❌ Error creating overlay record: {e}")
            return None
    
    def create_overlay_tag(self, tag_id: int, overlay_id: int) -> bool:
        """Step E: Create a row in overlay_tags table"""
        if not self.db_engine:
            print("⚠️ Database not available, skipping overlay_tag creation")
            return False
        
        try:
            with self.db_engine.connect() as conn:
                conn.execute(text("""
                    INSERT INTO overlay_tags (tag_id, overlay_id) 
                    VALUES (:tag_id, :overlay_id)
                """), {
                    "tag_id": tag_id,
                    "overlay_id": overlay_id
                })
                
                conn.commit()
                print(f"✅ Created overlay_tag: tag_id={tag_id}, overlay_id={overlay_id}")
                return True
                
        except Exception as e:
            print(f"❌ Error creating overlay_tag: {e}")
            return False

    def calculate_num_images_from_edits(self, edit_profile_id: int, tag_id: int = None) -> int:
        """Calculate number of images based on total posts using account_edit_profile, subtracting existing overlays with same tag"""
        if not self.db_engine:
            print("⚠️ Database not available, using default num_images")
            return 100
        
        try:
            with self.db_engine.connect() as conn:
                # Step 1: Get the account_edit_profile_id
                if not edit_profile_id:
                    print("⚠️ No edit_profile_id provided, using default num_images")
                    return 100
                
                # Step 2: Count total edits for this account_edit_profile
                result = conn.execute(text("""
                    SELECT COUNT(*) as total_edits 
                    FROM edits 
                    WHERE account_edit_profile_id = :edit_profile_id
                """), {"edit_profile_id": edit_profile_id})
                
                total_edits = result.fetchone()[0]
                print(f"📊 Total edits for account_edit_profile {edit_profile_id}: {total_edits}")
                
                # Step 3: Get ct_starting_assets and ct_edits_factor from inspiration_overlay_rules (last rule)
                result = conn.execute(text("""
                    SELECT ct_starting_assets, ct_edits_factor 
                    FROM inspiration_overlay_rules 
                    ORDER BY id DESC 
                    LIMIT 1
                """))
                
                rule = result.fetchone()
                if not rule:
                    print("⚠️ No inspiration_overlay_rules found, using default values")
                    ct_starting_assets = 20
                    ct_edits_factor = 2.0
                else:
                    ct_starting_assets, ct_edits_factor = rule
                    if ct_starting_assets is None:
                        ct_starting_assets = 20
                    if ct_edits_factor is None:
                        ct_edits_factor = 2.0
                
                print(f"📊 Rules: ct_starting_assets={ct_starting_assets}, ct_edits_factor={ct_edits_factor}")
                
                # Step 4: Calculate base num_images
                if total_edits == 0:
                    num_images = ct_starting_assets
                else:
                    num_images = int(ct_starting_assets + (ct_edits_factor * total_edits))
                
                print(f"📊 Base num_images: {num_images} (starting_assets: {ct_starting_assets} + factor: {ct_edits_factor} * edits: {total_edits})")
                
                # Step 5: Count existing overlays with the same tag and subtract them
                if tag_id:
                    result = conn.execute(text("""
                        SELECT COUNT(*) as total_overlays 
                        FROM overlay_tags 
                        WHERE tag_id = :tag_id
                    """), {"tag_id": tag_id})
                    
                    total_overlays = result.fetchone()[0]
                    print(f"📊 Total existing overlays with tag {tag_id}: {total_overlays}")
                    
                    # Subtract existing overlays from num_images
                    num_images = max(1, num_images - total_overlays)  # Ensure at least 1 image
                    print(f"🎯 Final num_images after subtracting overlays: {num_images}")
                else:
                    print("⚠️ No tag_id provided, skipping overlay subtraction")
                
                return num_images
                
        except Exception as e:
            print(f"❌ Error calculating num_images from edits: {e}")
            return 100

    def detect_and_preserve_aspect_ratio(self, inspiration_prompt: str, inspiration_image_path: str = None) -> str:
        """Find the nearest aspect ratio from 9:16, 1:1, and 16:9 based on actual image dimensions"""
        print("🔍 Detecting aspect ratio from image dimensions...")
        
        # First try to get aspect ratio from the actual image file if provided
        if inspiration_image_path and os.path.exists(inspiration_image_path):
            try:
                with Image.open(inspiration_image_path) as img:
                    width, height = img.size
                    original_ratio = width / height
                    print(f"📐 Image file dimensions: {width}x{height} (ratio: {original_ratio:.2f})")
                    
                    # Define the three standard ratios
                    ratio_9_16 = 9 / 16   # ≈ 0.56
                    ratio_1_1 = 1 / 1     # = 1.0
                    ratio_16_9 = 16 / 9   # ≈ 1.78
                    
                    # Calculate differences to each standard ratio
                    diff_9_16 = abs(original_ratio - ratio_9_16)
                    diff_1_1 = abs(original_ratio - ratio_1_1)
                    diff_16_9 = abs(original_ratio - ratio_16_9)
                    
                    # Find the minimum difference
                    min_diff = min(diff_9_16, diff_1_1, diff_16_9)
                    
                    if min_diff == diff_9_16:
                        preserved_ratio = "9:16"
                        print(f"✅ Converting to 9:16 (closest to image dimensions {width}x{height})")
                    elif min_diff == diff_1_1:
                        preserved_ratio = "1:1"
                        print(f"✅ Converting to 1:1 (closest to image dimensions {width}x{height})")
                    else:
                        preserved_ratio = "16:9"
                        print(f"✅ Converting to 16:9 (closest to image dimensions {width}x{height})")
                    
                    return preserved_ratio
                    
            except Exception as e:
                print(f"⚠️ Could not analyze image file {inspiration_image_path}: {e}")
                print("⚠️ No image provided for aspect ratio detection, defaulting to 9:16")
        else:
            print("⚠️ No image file provided for aspect ratio detection, defaulting to 9:16")
        
        # Default to 9:16 if no image is available
        return "9:16"
    
    def extract_visual_style_elements(self, inspiration_prompt: str) -> Dict[str, str]:
        """Extract mood, vibe, colors, filters, and other visual style elements from the original prompt"""
        print("🎨 Extracting visual style elements...")
        
        if not self.gemini_api_key:
            print("❌ Google API key not found. Please set GOOGLE_API_KEY environment variable.")
            return {"mood": "", "colors": "", "filters": "", "style_notes": ""}
        
        system_prompt = """You are an expert at analyzing prompts and extracting visual style elements.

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
        
        user_prompt = f"""Analyze this prompt and extract the visual style elements:

PROMPT:
{inspiration_prompt}

Extract the mood, colors, filters, and other visual style elements that should be preserved when creating variations."""
        
        try:
            response = self.gemini_client.models.generate_content(
                model="gemini-1.5-pro",
                contents=[f"{system_prompt}\n\n{user_prompt}"]
            )
            
            json_text = response.candidates[0].content.parts[0].text.strip()
            
            # Clean up JSON response - remove markdown code blocks if present
            if json_text.startswith('```json'):
                json_text = json_text[7:]  # Remove ```json
            if json_text.endswith('```'):
                json_text = json_text[:-3]  # Remove ```
            json_text = json_text.strip()
            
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
        
        if not self.gemini_api_key:
            print("❌ Google API key not found. Please set GOOGLE_API_KEY environment variable.")
            return {"subject_type": "generic_subject", "confidence": 0}
        
        system_prompt = """You are an expert at analyzing prompts and categorizing the main subject type.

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
        
        user_prompt = f"""Analyze this prompt and determine the subject type:

PROMPT:
{inspiration_prompt}

What type of subject does this prompt contain? Choose the most appropriate category and provide your reasoning."""
        
        try:
            response = self.gemini_client.models.generate_content(
                model="gemini-1.5-pro",
                contents=[f"{system_prompt}\n\n{user_prompt}"]
            )
            
            json_text = response.candidates[0].content.parts[0].text.strip()
            
            # Clean up JSON response - remove markdown code blocks if present
            if json_text.startswith('```json'):
                json_text = json_text[7:]  # Remove ```json
            if json_text.endswith('```'):
                json_text = json_text[:-3]  # Remove ```
            json_text = json_text.strip()
            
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
        
        if not self.gemini_api_key:
            print("❌ Google API key not found. Please set GOOGLE_API_KEY environment variable.")
            return {}
        
        # Extract placeholders from template
        placeholders = re.findall(r'\[([^\]]+)\]', template)
        
        if not placeholders:
            print("❌ No placeholders found in template")
            return {}
        
        system_prompt = """You are an expert at analyzing prompt templates and creating semantic descriptions for placeholders.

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
        
        user_prompt = f"""Analyze this prompt template and create semantic descriptions for each placeholder:

ORIGINAL INSPIRATION PROMPT:
{inspiration_prompt}

TEMPLATE WITH PLACEHOLDERS:
{template}

PLACEHOLDERS FOUND: {', '.join(placeholders)}

Create a JSON object that describes what each placeholder represents and how it should be filled to maintain the same essence and feel as the original inspiration. Focus on maintaining visual impact, recognizability, and emotional consistency."""
        
        try:
            response = self.gemini_client.models.generate_content(
                model="gemini-1.5-pro",
                contents=[f"{system_prompt}\n\n{user_prompt}"]
            )
            
            json_text = response.candidates[0].content.parts[0].text.strip()
            
            # Clean up JSON response - remove markdown code blocks if present
            if json_text.startswith('```json'):
                json_text = json_text[7:]  # Remove ```json
            if json_text.endswith('```'):
                json_text = json_text[:-3]  # Remove ```
            json_text = json_text.strip()
            
            # Try to parse the JSON response
            try:
                semantic_placeholders = json.loads(json_text)
                print(f"✅ Generated semantic placeholders JSON: {json.dumps(semantic_placeholders, indent=2)}")
                
                return semantic_placeholders
                
            except json.JSONDecodeError as e:
                print(f"❌ Error parsing JSON response: {e}")
                print(f"📄 Raw response: {json_text}")
                return {}
            
        except Exception as e:
            print(f"❌ Error generating semantic placeholders JSON: {e}")
            return {}
    
    def generate_dynamic_placeholder_meaning(self, placeholder: str, template: str, inspiration_prompt: str) -> str:
        """Use AI to dynamically determine what a placeholder means in the context of maintaining the same essence and feel"""
        print(f"🤖 Generating dynamic meaning for placeholder: {placeholder}")
        
        if not self.gemini_api_key:
            print("❌ Google API key not found. Please set GOOGLE_API_KEY environment variable.")
            return f"Replace {placeholder} with appropriate content"
        
        system_prompt = """You are an expert at analyzing prompts and understanding the semantic meaning of placeholders in the context of creating image sequences or collages.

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
            response = self.gemini_client.models.generate_content(
                model="gemini-1.5-pro",
                contents=[f"{system_prompt}\n\n{user_prompt}"]
            )
            
            meaning = response.candidates[0].content.parts[0].text.strip()
            print(f"✅ Generated dynamic meaning: {meaning}")
            return meaning
            
        except Exception as e:
            print(f"❌ Error generating dynamic placeholder meaning: {e}")
            return f"Replace {placeholder} with appropriate content that maintains the original style and mood"
    
    def create_prompt_template_with_gemini(self, inspiration_prompt: str, reference_image_path: str = None, constant: str = None) -> Optional[str]:
        """Create a prompt template using Gemini 2.5 Flash Lite with enhanced analysis"""
        print("\n🔄 Creating prompt template with Gemini 2.5 Flash Lite (Enhanced Analysis)...")
        
        # Detect and preserve the aspect ratio using reference image if available
        preserved_ar = self.detect_and_preserve_aspect_ratio(inspiration_prompt, reference_image_path)
        
        # Extract visual style elements
        style_elements = self.extract_visual_style_elements(inspiration_prompt)
        
        # Ensure style_elements is a dictionary
        if not isinstance(style_elements, dict):
            print(f"⚠️ Warning: style_elements is not a dictionary, using default values. Type: {type(style_elements)}")
            style_elements = {"mood": "", "colors": "", "filters": "", "style_notes": ""}
        
        # Build constant preservation instruction
        constant_instruction = ""
        if constant:
            constant_instruction = f"\nCONSTANT PRESERVATION:\n- The element '{constant}' must remain EXACTLY the same in all generated prompts\n- This is the core element that defines the image's identity\n- Do NOT replace '{constant}' with a placeholder - keep it as-is"
        
        system_prompt = f"""You are an expert at creating prompt templates for AI image generation. Your job is to create a template with simple placeholders that can be used to generate similar prompts with different subjects while maintaining the same essence and feel.

VISUAL STYLE PRESERVATION:
- MOOD/VIBE: {style_elements.get('mood', 'Preserve the original mood and atmosphere')}
- COLORS: {style_elements.get('colors', 'Preserve the original color palette and lighting')}
- FILTERS: {style_elements.get('filters', 'Preserve the original visual effects and filters')}
- STYLE NOTES: {style_elements.get('style_notes', 'Preserve other important visual elements')}{constant_instruction}

TEMPLATE CREATION RULES:
1. Replace the main subject and its key features with simple placeholders like [SUBJECT], [FEATURE], [OBJECT], etc.
2. Keep the style, mood, and structure exactly the same
3. Don't change the overall structure or flow of the prompt
4. Keep the same level of detail and specificity
5. Use 2-4 placeholders maximum to keep it manageable
6. Focus on the most important elements that define the essence and feel of the image
7. CRITICAL: Preserve all visual style elements (mood, colors, filters, lighting) exactly as they appear in the original
8. IMPORTANT: Remove any Midjourney parameters (--ar, --v, --s, --c, --q, --niji, --style, etc.) from the end of the prompt
9. If a constant element is specified, keep it exactly as-is without any placeholders

Return ONLY the template with simple placeholders, no explanations or additional text."""
        
        user_prompt = f"""Create a prompt template from this inspiration prompt:

{inspiration_prompt}

Replace the main subject and key features with simple placeholders while maintaining the exact style and structure. Remove any Midjourney parameters from the end of the prompt.

Focus on maintaining the essence and feel of the original."""
        
        try:
            response = self.gemini_client.models.generate_content(
                model="gemini-2.5-flash-lite",
                contents=[f"{system_prompt}\n\n{user_prompt}"]
            )
            
            template = response.candidates[0].content.parts[0].text.strip()
            
            # Save template for reference
            timestamp = int(time.time())
            filename = f"template_gemini_{timestamp}.txt"
            with open(f'nano_banana_templates/{filename}', 'w', encoding='utf-8') as f:
                f.write(f"Original Prompt:\n{inspiration_prompt}\n\nConstant: {constant}\n\nTemplate:\n{template}")
            
            print(f"✅ Generated template with Gemini 2.5 Flash Lite: {template}")
            return template
            
        except Exception as e:
            print(f"❌ Error creating template with Gemini: {e}")
            return None
    
    def create_prompt_template_with_gemini_fallback(self, inspiration_prompt: str, style_elements: Dict[str, str], reference_image_path: str = None) -> Optional[str]:
        """Create a prompt template using Gemini as fallback when OpenAI is rate limited"""
        print("\n🔄 Creating prompt template with Gemini (Fallback)...")
        
        if not self.gemini_api_key:
            print("❌ Gemini API key not available for fallback")
            return None
        
        system_prompt = f"""You are an expert at creating prompt templates. Your job is to create a template with simple placeholders that can be used to generate similar prompts with different subjects while maintaining the same essence and feel.

VISUAL STYLE PRESERVATION:
- MOOD/VIBE: {style_elements.get('mood', 'Preserve the original mood and atmosphere')}
- COLORS: {style_elements.get('colors', 'Preserve the original color palette and lighting')}
- FILTERS: {style_elements.get('filters', 'Preserve the original visual effects and filters')}
- STYLE NOTES: {style_elements.get('style_notes', 'Preserve other important visual elements')}

TEMPLATE RULES:
1. Replace the main subject and its key features with simple placeholders like [SUBJECT], [FEATURE], [OBJECT], etc.
2. Keep the style, mood, and structure exactly the same
3. Don't change the overall structure or flow of the prompt
4. Keep the same level of detail and specificity
5. Use 2-4 placeholders maximum to keep it manageable
6. Focus on the most important elements that define the essence and feel of the image
7. CRITICAL: Preserve all visual style elements (mood, colors, filters, lighting) exactly as they appear in the original
8. IMPORTANT: Remove any Midjourney parameters (--ar, --v, --s, --c, --q, --niji, --style, etc.) from the end of the prompt

Return ONLY the template with simple placeholders, no explanations."""
        
        user_prompt = f"""Create a prompt template from this inspiration prompt:

{inspiration_prompt}

Replace the main subject and key features with simple placeholders while maintaining the exact style and structure. Remove any Midjourney parameters from the end of the prompt.

Focus on maintaining the essence and feel of the original."""
        
        try:
            response = self.gemini_client.models.generate_content(
                model="gemini-1.5-pro",
                contents=[f"{system_prompt}\n\n{user_prompt}"]
            )
            
            template = response.candidates[0].content.parts[0].text.strip()
            
            # Save template for reference
            timestamp = int(time.time())
            filename = f"template_gemini_fallback_{timestamp}.txt"
            with open(f'nano_banana_templates/{filename}', 'w', encoding='utf-8') as f:
                f.write(f"Original Prompt:\n{inspiration_prompt}\n\nTemplate (Gemini Fallback):\n{template}")
            
            print(f"✅ Generated template with Gemini (fallback): {template}")
            return template
            
        except Exception as e:
            print(f"❌ Error creating template with Gemini fallback: {e}")
            return None
    
    def generate_prompts_with_gemini(self, template: str, num_prompts: int, inspiration_prompt: str, tag_id: int = None, inspiration_analysis: Dict[str, Any] = None, constant: str = None) -> List[str]:
        """Generate multiple Gemini-compatible prompts using Gemini 2.5 Flash-Lite with dynamic generation"""
        print(f"\n🔄 Generating {num_prompts} Gemini prompts with Gemini 2.5 Flash-Lite (Dynamic Generation)...")
        
        # Extract placeholders from template
        placeholders = re.findall(r'\[([^\]]+)\]', template)
        
        if not placeholders:
            print("❌ No placeholders found in template")
            return []
        
        print(f"📝 Found placeholders: {placeholders}")
        print(f"📊 Novelty buffer size: {len(self.novelty_buffer)} existing prompts")
        
        # Generate semantic placeholders JSON for better understanding
        semantic_placeholders = self.generate_semantic_placeholders_json(template, inspiration_prompt)
        
        # Extract visual style elements for preservation
        style_elements = self.extract_visual_style_elements(inspiration_prompt)
        
        # Use provided inspiration analysis or create default
        if inspiration_analysis is None:
            inspiration_analysis = {"subject_type": "generic_subject", "confidence": 0, "reasoning": "No analysis provided"}
        
        generated_prompts = []
        failed_attempts = 0
        max_failed_attempts = num_prompts * 3  # Allow 3x attempts before giving up
        
        # No longer using novelty buffer for prompt generation - just create prompts from template
        print(f"📝 Creating prompts directly from template without novelty constraints")
        
        while len(generated_prompts) < num_prompts and failed_attempts < max_failed_attempts:
            print(f"\n🔄 Generating prompt {len(generated_prompts) + 1}/{num_prompts} (attempt {failed_attempts + 1})")
            
            # No novelty constraint - just create prompts from template
            novelty_constraint = ""
            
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
            
            # Build constant preservation instruction
            constant_instruction = ""
            if constant:
                constant_instruction = f"\nCONSTANT PRESERVATION:\n- The element '{constant}' must remain EXACTLY the same in all generated prompts\n- This is the core element that defines the image's identity\n- Do NOT replace '{constant}' with different content - keep it as-is"
            
            system_prompt = f"""You are an expert at creating VARIED and DIVERSE prompts from templates. Your primary goal is to generate DIFFERENT variations while maintaining the core structure.

CRITICAL VARIANCE REQUIREMENTS:
- You MUST create SIGNIFICANTLY DIFFERENT content for each placeholder
- Each generated prompt should be UNIQUE and DISTINCT from others
- Vary the subjects, objects, actions, and descriptions extensively
- Use different adjectives, nouns, and descriptive elements
- Ensure each prompt feels like a completely different image while maintaining the same style

INSPIRATION ANALYSIS:
- SUBJECT TYPE: {inspiration_analysis.get('subject_type', 'generic_subject')} (confidence: {inspiration_analysis.get('confidence', 0)})
- REASONING: {inspiration_analysis.get('reasoning', 'No reasoning provided')}

The template has these placeholders: {', '.join(placeholders)}

DYNAMIC REPLACEMENT INSTRUCTIONS:
{replacement_instructions_text}

VISUAL STYLE PRESERVATION (CRITICAL):
- MOOD/VIBE: {style_elements.get('mood', 'Preserve the original mood and atmosphere')}
- COLORS: {style_elements.get('colors', 'Preserve the original color palette and lighting')}
- FILTERS: {style_elements.get('filters', 'Preserve the original visual effects and filters')}
- STYLE NOTES: {style_elements.get('style_notes', 'Preserve other important visual elements')}{constant_instruction}

VARIANCE AND DIVERSITY RULES:
1. **MAXIMIZE VARIANCE**: Each placeholder should be filled with COMPLETELY DIFFERENT content
2. **DIVERSE SUBJECTS**: Use different animals, objects, people, or concepts for each generation
3. **VARY DESCRIPTIONS**: Use different adjectives, colors, sizes, and characteristics
4. **CHANGE ACTIONS**: Vary the verbs and actions described in the prompt
5. **DIFFERENT SETTINGS**: Modify locations, environments, and contexts
6. **UNIQUE ELEMENTS**: Each prompt should feel like a distinct, separate image
7. **MAINTAIN STYLE**: Keep the same visual style, mood, and technical parameters
8. **CONSTANT PRESERVATION**: If a constant element is specified, keep it exactly as-is
9. **NO REPETITION**: Avoid using the same words, phrases, or concepts across different prompts
10. **CREATIVE VARIATIONS**: Think of each prompt as a completely new image concept

CONTENT RULES:
1. Replace each placeholder with appropriate, creative content that matches the dynamic replacement instructions
2. Maintain the exact same style, mood, and structure as the original
3. Keep the prompt format close to the original - don't adapt it for specific AI models
4. Preserve any technical parameters, style modifiers, or formatting from the original
5. NEVER add explanations, quotes, or additional formatting
6. Return ONLY the completed prompt text, nothing else
7. Ensure the replacement maintains the same essence and feel as the original inspiration
8. CRITICAL: Preserve all visual style elements (mood, colors, filters, lighting) exactly as they appear in the original
9. If a constant element is specified, keep it exactly as-is without any changes{novelty_constraint}"""
            
            user_prompt = f"""Fill this prompt template by replacing the placeholders with MAXIMUM VARIANCE:

{template}

IMPORTANT: Create a COMPLETELY DIFFERENT variation from any previous prompts. Use different subjects, objects, actions, and descriptions. Make this prompt feel like a unique, distinct image while maintaining the same style and structure. Only keep the constant element (if specified) exactly as-is - change everything else significantly."""
            
            try:
                response = self.gemini_client.models.generate_content(
                    model="gemini-2.5-flash-lite",
                    contents=[f"{system_prompt}\n\n{user_prompt}"]
                )
                
                generated_prompt = response.candidates[0].content.parts[0].text.strip()
                
                # Clean up the prompt
                generated_prompt = re.sub(r'\s+', ' ', generated_prompt)
                generated_prompt = generated_prompt.strip()
                
                # Add "Change to " prefix for Gemini
                generated_prompt = f"Change to {generated_prompt}"
                
                # Add to novelty buffer and return (no similarity checking)
                self.add_to_novelty_buffer(generated_prompt)
                generated_prompts.append(generated_prompt)
                
                print(f"✅ Generated novel prompt {len(generated_prompts)}: {generated_prompt}")
                failed_attempts = 0  # Reset failed attempts on success
                
            except Exception as e:
                print(f"❌ Error generating prompt with Gemini: {e}")
                failed_attempts += 1
        
        print(f"\n📊 Generation Summary: Generated {len(generated_prompts)} prompts with {failed_attempts} failed attempts")
        return generated_prompts
    

    
    def process_single_prompt(self, prompt: str, prompt_number: int, total_prompts: int, inspiration_name: str, reference_image_path: str, tag_id: int) -> Dict[str, Any]:
        """Process a single prompt with image generation and database operations using multithreading"""
        print(f"\n🔄 Processing Prompt {prompt_number}/{total_prompts}")
        print("-" * 50)
        print(f"📝 Prompt: {prompt}")
        
        # Generate image with Gemini
        image_path = self.generate_image(prompt, inspiration_name, prompt_number, reference_image_path)
        if not image_path:
            print(f"❌ Failed to generate image for prompt {prompt_number}")
            return {"prompt_number": prompt_number, "success": False, "processed_images": []}
        
        # Get filename without extension for database
        filename_without_ext = pathlib.Path(image_path).stem
        
        # Upload to Azure
        azure_path = self.upload_to_azure(image_path, inspiration_name, f"{filename_without_ext}.png")
        if not azure_path:
            print(f"❌ Failed to upload image to Azure")
            return {"prompt_number": prompt_number, "success": False, "processed_images": []}
        
        # Create overlay record
        overlay_id = self.create_overlay_record(filename_without_ext, prompt, image_path)
        if not overlay_id:
            print(f"❌ Failed to create overlay record")
            return {"prompt_number": prompt_number, "success": False, "processed_images": []}
        
        # Create overlay_tag record
        if not self.create_overlay_tag(tag_id, overlay_id):
            print(f"❌ Failed to create overlay tag link")
            return {"prompt_number": prompt_number, "success": False, "processed_images": []}
        
        processed_images = [{
            'local_path': image_path,
            'azure_path': azure_path,
            'overlay_id': overlay_id,
            'filename': f"{filename_without_ext}.png"
        }]
        
        print(f"✅ Prompt {prompt_number} fully processed!")
        return {
            'prompt_number': prompt_number,
            'success': True,
            'prompt': prompt,
            'processed_images': processed_images
        }
    
    def clean_prompt_for_gemini(self, prompt: str) -> str:
        """Clean a Midjourney prompt for use with Gemini by removing Midjourney parameters"""
        print("🧹 Cleaning prompt for Gemini...")
        
        # Remove all Midjourney parameters (--ar, --v, --s, --c, --q, --niji, --style, etc.)
        cleaned_prompt = re.sub(r'--[a-z]+\s+[^\s]+', '', prompt)
        
        # Clean up extra whitespace
        cleaned_prompt = re.sub(r'\s+', ' ', cleaned_prompt)
        cleaned_prompt = cleaned_prompt.strip()
        
        print(f"✅ Cleaned prompt: {cleaned_prompt}")
        return cleaned_prompt
    
    def generate_image(self, prompt: str, inspiration_name: str, image_number: int, reference_image_path: str = None) -> Optional[str]:
        """Generate an image using Gemini Flash 2.5 with optional reference image"""
        print(f"\n🔄 Generating image {image_number} for {inspiration_name}...")
        print(f"📝 Gemini prompt: {prompt}")
        
        try:
            # Prepare contents for Gemini - keep prompt as is since it now has "Change to " prefix
            contents = [prompt]
            
            # Add reference image if available
            if reference_image_path and os.path.exists(reference_image_path):
                try:
                    image = Image.open(reference_image_path)
                    contents.append(image)
                    print(f"📷 Using reference image: {reference_image_path}")
                    # Add explicit instruction to ensure variance when using reference image
                    variance_instruction = "IMPORTANT: Use the reference image as inspiration but create a SIGNIFICANTLY DIFFERENT image. Change the subject, composition, colors, and details while maintaining the same style and mood. Do NOT simply copy the reference image."
                    contents.insert(0, variance_instruction)
                except Exception as e:
                    print(f"⚠️ Error loading reference image: {e}")
                    # Continue without reference image
            else:
                print("📷 No reference image provided or file not found")
            
            # Generate image using Gemini Flash 2.5
            response = self.gemini_client.models.generate_content(
                model="gemini-2.5-flash-image-preview",
                contents=contents
            )
            
            # Process the response
            for i, part in enumerate(response.candidates[0].content.parts, 1):
                if part.text is not None:
                    print(f"📄 Text response: {part.text}")
                elif part.inline_data is not None:
                    # Save the image with new naming convention (DD-MM-YYYY-HH-MM-SS-MS)
                    timestamp = datetime.now().strftime("%d-%m-%Y-%H-%M-%S-%f")[:-3]
                    filename = f"{timestamp}-{inspiration_name}.png"
                    filepath = os.path.join("nano_banana_results", filename)
                    
                    # Save image from bytes
                    image = Image.open(BytesIO(part.inline_data.data))
                    image.save(filepath)
                    
                    print(f"✅ Generated image: {filepath}")
                    return filepath
            
            print("❌ No image generated")
            return None
                
        except Exception as e:
            print(f"❌ Error generating image: {e}")
            return None
    
    def process_single_inspiration(self, inspiration_name: str, inspiration_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a single inspiration with its N prompts"""
        print(f"\n{'='*60}")
        print(f"🎯 Processing Inspiration: {inspiration_name}")
        print(f"{'='*60}")
        
        # Extract data
        inspiration_prompt = inspiration_data['prompt']
        reference_image_url = inspiration_data.get('reference_image')
        
        print(f"📝 Original prompt: {inspiration_prompt[:100]}...")
        
        # Download reference image if available
        reference_image_path = None
        if reference_image_url:
            print(f"📷 Downloading reference image: {reference_image_url}")
            reference_image_path = self.download_reference_image(reference_image_url, inspiration_name)
        else:
            print("📷 No reference image URL provided")
        
        # Get inspiration name from path (without extension) - use the name directly
        inspiration_name_clean = inspiration_name
        print(f"🏷️ Inspiration name: {inspiration_name_clean}")
        
        # Steps 5-7: Database setup
        print("\n🗄️ Setting up database records...")
        edit_profile_id = self.create_or_get_edit_profile(inspiration_name_clean)
        tag_id = self.create_or_get_tag(inspiration_name_clean, inspiration_data.get('id'))
        
        if edit_profile_id and tag_id:
            self.create_account_edit_profile_comp_layers(edit_profile_id, tag_id)
        
        # Calculate number of images based on total edits for this account_edit_profile
        num_images = self.calculate_num_images_from_edits(edit_profile_id, tag_id)
        print(f"🎯 Target images: {num_images}")
        
        # Analyze inspiration type for better context
        inspiration_analysis = self.analyze_inspiration_type(inspiration_prompt)
        
        # Step 1: Create template with Gemini
        constant = inspiration_data.get('constant')
        template = self.create_prompt_template_with_gemini(inspiration_prompt, reference_image_path, constant)
        if not template:
            print("❌ Failed to create template")
            return {"inspiration_name": inspiration_name, "success": False}
        
        # Step 2: Generate prompts with Gemini (passing constant for context)
        generated_prompts = self.generate_prompts_with_gemini(template, num_images, inspiration_prompt, tag_id, inspiration_analysis, constant)
        if not generated_prompts:
            print("❌ Failed to generate prompts")
            return {"inspiration_name": inspiration_name, "success": False}
        
        print(f"✅ Generated {len(generated_prompts)} prompts")
        
        # Process each prompt using multithreading
        all_generated_images = []
        
        # Use ThreadPoolExecutor for concurrent processing
        max_workers = min(len(generated_prompts), 12)  # Limit to 12 concurrent threads for 100 images
        print(f"🚀 Starting multithreaded processing with {max_workers} workers")
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all prompt processing tasks
            future_to_prompt = {
                executor.submit(
                    self.process_single_prompt, 
                    prompt, 
                    prompt_number, 
                    len(generated_prompts), 
                    inspiration_name_clean, 
                    reference_image_path, 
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
        
        # Extract data for return
        generated_images = []
        uploaded_files = []
        for result in all_generated_images:
            for img in result['processed_images']:
                generated_images.append(img['local_path'])
                uploaded_files.append(img['azure_path'])
        
        return {
            "inspiration_name": inspiration_name,
            "success": len(generated_images) > 0,
            "total_images": len(generated_images),
            "generated_images": generated_images,
            "uploaded_files": uploaded_files,
            "original_prompt": inspiration_prompt,
            "template": template,
            "generated_prompts": generated_prompts,
            "edit_profile_id": edit_profile_id,
            "tag_id": tag_id,
            "reference_image_path": reference_image_path,
            "prompt_results": all_generated_images,
            "inspiration_analysis": inspiration_analysis
        }
    
    def read_inspiration_list(self) -> Optional[Dict[str, Any]]:
        """Read inspirations from inspirations table in database"""
        print("🔄 Reading inspiration list from inspirations table...")
        
        if not self.db_engine:
            print("❌ Database not available, cannot read inspirations")
            return None
        
        try:
            with self.db_engine.connect() as conn:
                # Get all inspirations from the database
                result = conn.execute(text("""
                    SELECT id, name, prompt, reference_image, constant
                    FROM inspirations 
                    WHERE prompt IS NOT NULL AND name IS NOT NULL
                """))
                
                inspirations = {}
                for row in result.fetchall():
                    inspiration_id, name, prompt, reference_image, constant = row
                    
                    # Use the name as the key and create the data structure
                    inspirations[name] = {
                        'id': inspiration_id,
                        'prompt': prompt,
                        'reference_image': reference_image,
                        'constant': constant,
                        'N': 1  # Set N = 1 as requested
                    }
                
                print(f"✅ Loaded {len(inspirations)} inspirations from database:")
                for key, value in inspirations.items():
                    print(f"   - {key}: {value['prompt'][:50]}... (N={value['N']})")
                    if value['reference_image']:
                        print(f"     📷 Reference image: {value['reference_image']}")
                
                return inspirations
                
        except Exception as e:
            print(f"❌ Error reading inspirations from database: {e}")
            return None
    
    def run_workflow(self):
        """Run the complete workflow for all inspirations"""
        print("🚀 Starting Nano Banana Image Generation Workflow (Gemini + Database + Azure)")
        print("=" * 80)
        
        # Read inspiration list
        inspiration_list = self.read_inspiration_list()
        if not inspiration_list:
            print("❌ Failed to read inspiration list")
            return
        
        # Process inspirations using multithreading
        all_results = []
        
        # Use ThreadPoolExecutor for concurrent inspiration processing
        max_workers = min(len(inspiration_list), 4)  # Limit to 4 concurrent inspirations for better throughput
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
                    all_results.append({"inspiration_name": inspiration_name, "success": False, "error": str(e)})
        
        # Summary
        print("\n" + "=" * 80)
        print("🎉 Nano Banana Workflow finished!")
        print(f"📊 Processed {len(all_results)} inspirations")
        print(f"📊 Novelty buffer size: {len(self.novelty_buffer)} total prompts")
        
        successful_results = [r for r in all_results if r['success']]
        total_images = sum(r['total_images'] for r in successful_results)
        total_uploads = sum(len(r.get('uploaded_files', [])) for r in successful_results)
        
        print(f"📸 Total images generated: {total_images}")
        print(f"☁️ Total files uploaded to Azure: {total_uploads}")
        
        for result in successful_results:
            print(f"\n📁 Inspiration: {result['inspiration_name']}")
            print(f"   📸 Images: {result['total_images']}")
            print(f"   ☁️ Uploads: {len(result.get('uploaded_files', []))}")
            print(f"   🗄️ Edit Profile ID: {result.get('edit_profile_id', 'N/A')}")
            print(f"   🏷️ Tag ID: {result.get('tag_id', 'N/A')}")
            print(f"   📝 Original prompt: {result['original_prompt'][:60]}...")
            print(f"   🎨 Template: {result['template'][:60]}...")
            
            # Show inspiration analysis if available
            if result.get('inspiration_analysis'):
                analysis = result['inspiration_analysis']
                print(f"   🤖 Subject Type: {analysis.get('subject_type', 'N/A')} (confidence: {analysis.get('confidence', 0)})")
                print(f"   💡 Reasoning: {analysis.get('reasoning', 'N/A')[:60]}...")
            
            if result.get('reference_image_path'):
                print(f"   📷 Reference image: {result['reference_image_path']}")
            
            # Show prompt results if available
            if result.get('prompt_results'):
                for prompt_result in result['prompt_results']:
                    print(f"     📝 Prompt {prompt_result['prompt_number']}: {prompt_result['prompt'][:60]}...")
                    print(f"       📸 Images: {len(prompt_result['processed_images'])} files")
            
            # Fallback to old format if prompt_results not available
            if not result.get('prompt_results'):
                for i, image_path in enumerate(result['generated_images'], 1):
                    print(f"     📸 Image {i}: {os.path.basename(image_path)}")
        
        # Clean up and save novelty buffer for next run
        self.cleanup_novelty_buffer()
        self.save_novelty_buffer()
        
        return all_results

    def test_novelty_buffer(self):
        """Test the novelty buffer functionality"""
        print("🧪 Testing novelty buffer functionality...")
        
        # Test 1: Add prompts to buffer
        test_prompts = [
            "A beautiful sunset over the ocean with golden light",
            "A majestic mountain landscape with snow-capped peaks",
            "A cozy coffee shop interior with warm lighting"
        ]
        
        for prompt in test_prompts:
            self.add_to_novelty_buffer(prompt)
        
        print(f"📊 Buffer size after adding test prompts: {len(self.novelty_buffer)}")
        
        # Test 2: Check similarity
        similar_prompt = "A beautiful sunset over the ocean with golden light and clouds"
        is_similar = self.check_similarity(similar_prompt)
        print(f"🔍 Similarity check for '{similar_prompt}': {is_similar}")
        
        # Test 3: Check dissimilar prompt
        dissimilar_prompt = "A futuristic robot in a neon-lit cityscape"
        is_similar = self.check_similarity(dissimilar_prompt)
        print(f"🔍 Similarity check for '{dissimilar_prompt}': {is_similar}")
        
        # Test 4: Save and load
        self.save_novelty_buffer("test_novelty_buffer.json")
        
        # Clear buffer and reload
        original_size = len(self.novelty_buffer)
        self.novelty_buffer.clear()
        self.load_novelty_buffer("test_novelty_buffer.json")
        
        print(f"📊 Buffer size after save/load: {len(self.novelty_buffer)} (original: {original_size})")
        
        # Clean up test file
        if os.path.exists("test_novelty_buffer.json"):
            os.remove("test_novelty_buffer.json")
        
        print("✅ Novelty buffer test completed!")

    def download_reference_image(self, reference_image_url: str, inspiration_name: str) -> Optional[str]:
        """Download reference image from Azure and save locally"""
        if not reference_image_url:
            print("⚠️ No reference image URL provided")
            return None
        
        if not self.blob_service_client:
            print("⚠️ Azure storage not available, cannot download reference image")
            return None
        
        try:
            # Create local directory for reference images
            os.makedirs("reference_images", exist_ok=True)
            
            # Extract blob path from URL
            if reference_image_url.startswith('http'):
                # Handle full Azure blob URL
                # Example: https://cs21003200368f31fa0.blob.core.windows.net/odcontainer/static/inspirations/IMG_1059.png
                if '/odcontainer/' in reference_image_url:
                    blob_path = reference_image_url.split('/odcontainer/')[-1]
                else:
                    # Try to extract path after the domain
                    parts = reference_image_url.split('/')
                    if len(parts) > 4:
                        blob_path = '/'.join(parts[4:])  # Skip protocol, domain, container
                    else:
                        print(f"⚠️ Could not parse Azure URL: {reference_image_url}")
                        return None
            else:
                blob_path = reference_image_url
            
            print(f"🔍 Extracted blob path: {blob_path}")
            
            # Generate local filename
            file_extension = os.path.splitext(blob_path)[1] or '.png'
            local_filename = f"reference_images/{inspiration_name}{file_extension}"
            
            # Get blob client
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name, 
                blob=blob_path
            )
            
            # Download the image
            with open(local_filename, "wb") as download_file:
                download_stream = blob_client.download_blob()
                download_file.write(download_stream.readall())
            
            print(f"✅ Downloaded reference image: {local_filename}")
            return local_filename
            
        except Exception as e:
            print(f"❌ Error downloading reference image: {e}")
            print(f"📋 URL: {reference_image_url}")
            return None

def main():
    """Main function to run the test"""
    workflow = NanoBananaWorkflow()
    
    # Uncomment the next line to test the novelty buffer
    # workflow.test_novelty_buffer()
    
    workflow.run_workflow()

if __name__ == "__main__":
    main()