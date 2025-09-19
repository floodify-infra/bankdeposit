# TikTok Inspiration Pipeline

This script combines the functionality of `find_inspirations.py` and `generate_overlays.py` into one comprehensive pipeline that:

1. **Scrapes TikTok videos** under listed keywords
2. **Extracts frames** every 30th frame from each video
3. **Generates nano-banana ready prompts** specifically optimized for Google Gemini AI
4. **Creates AI-generated images** using just the prompts
5. **Uploads images to Azure Blob Storage**
6. **Stores overlays in database** with duration=60s, prompt, image description, blob link, width, height, etc.
7. **Adds overlay tags** with overlay_id and tag_id=5808

## Features

- **Multi-threaded processing** for better performance
- **Automatic frame extraction** every 30th frame
- **Ultra-precise prompt generation** using Gemini AI for perfect image copying
- **AI image generation** from prompts
- **Azure Blob Storage integration**
- **Database storage** with proper error handling
- **Graceful shutdown handling**
- **Comprehensive logging**

## Requirements

### Python Dependencies
```bash
pip install opencv-python
pip install pillow
pip install requests
pip install google-generativeai
pip install pymysql
pip install azure-storage-blob
pip install python-dotenv
```

### Environment Variables
Create a `.env` file with the following variables:

```env
# Google AI API
GOOGLE_API_KEY=your_google_api_key_here

# TikTok API (already configured in script)
TIKTOK_API_KEY=ee0f5d5023msh193e3f1eba6e7ddp1f7af9jsnea59834fea9a
TIKTOK_API_HOST=tiktok-api23.p.rapidapi.com

# Database Configuration
MYSQL_HOST=your_mysql_host
MYSQL_DATABASE=your_database_name
MYSQL_USER=your_username
MYSQL_PASSWORD=your_password
MYSQL_SSL=/path/to/ssl_certificate.pem

# Azure Blob Storage
AZURE_STORAGE_CONNECTION_STRING=your_azure_connection_string
AZURE_BLOB_CONTAINER=your_container_name

# Processing Configuration
MAX_VIDEOS_PER_KEYWORD=100
MAX_WORKERS=10
OUTPUT_DIR=static/inspirations
VIDEO_CACHE_DIR=tmp/tiktok_videos
PROMPTED_OUTPUT_DIR=static/prompted_inspirations
```

## Usage

### Basic Usage
```bash
python tiktok_inspiration_pipeline.py
```

### Custom Keywords
Edit the `keywords` list in the `main()` function:
```python
keywords = ["me core", "dance", "comedy", "food"]  # Add your keywords here
```

### Configuration
Adjust the frame extraction interval by changing:
```python
FRAME_INTERVAL = 30  # Extract every 30th frame
```

## How It Works

### 1. Video Discovery
- Searches TikTok using the RapidAPI TikTok API
- Processes up to `MAX_VIDEOS_PER_KEYWORD` videos per keyword
- Handles pagination and rate limiting

### 2. Frame Extraction
- Downloads each video to temporary storage
- Extracts frames every 30th frame using OpenCV
- Saves frames as JPG images
- Cleans up video files to save space

### 3. Prompt Generation
- Uses Gemini AI to analyze each frame
- Generates nano-banana prompts specifically optimized for Google Gemini AI
- Focuses on Gemini's strengths: composition, lighting, colors, textures, and atmosphere

### 4. Image Generation
- Uses Gemini AI to create new images from prompts
- Ensures no text, words, or symbols in generated images
- Maintains high quality and visual appeal

### 5. Storage & Database
- Uploads generated images to Azure Blob Storage
- Stores overlay information in the `overlays` table:
  - `name`: Generated filename
  - `prompt`: The creative prompt used
  - `duration`: 60 seconds (as requested)
  - `width` & `height`: Image dimensions
  - `blob_link`: Azure blob URL
  - `is_image`: 1 (indicating image overlay)
  - `model`: "gemini-2.5-flash-image-preview" (AI model used)
- Adds entry to `overlay_tags` table with `tag_id=5808`

## Database Schema

The script works with these database tables:

### `overlays` table
```sql
CREATE TABLE `overlays` (
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(255) NOT NULL,
  `duration` FLOAT NULL,
  `width` INT NULL,
  `height` INT NULL,
  `is_image` INT NULL DEFAULT 0,
  `uploaded` DATETIME NULL DEFAULT CURRENT_TIMESTAMP,
  `ext` VARCHAR(4) NULL,
  `prompt` VARCHAR(5000) NULL,
  `blob_link` VARCHAR(1000) NULL,
  `model` VARCHAR(255) NULL,
  PRIMARY KEY (`id`)
);
```

### `overlay_tags` table
```sql
CREATE TABLE `overlay_tags` (
  `id` INT AUTO_INCREMENT NOT NULL,
  `overlay_id` INT NULL,
  `tag_id` INT NULL,
  PRIMARY KEY (`id`),
  CONSTRAINT `UQ_overlay_tags_overlay_id_tag_id` UNIQUE (`overlay_id`, `tag_id`)
);
```

## Output Structure

```
static/
├── inspirations/                    # Extracted frames
│   ├── keyword_videoid_frame0000.jpg
│   ├── keyword_videoid_frame0030.jpg
│   └── ...
├── prompted_inspirations/           # Generated AI images
│   ├── keyword_videoid_frame0000_generated.png
│   ├── keyword_videoid_frame0030_generated.png
│   └── ...
└── tmp/
    └── tiktok_videos/              # Temporary video storage
```

## Logging

The script creates a `tiktok_pipeline.log` file with detailed logging information including:
- Video processing progress
- Frame extraction details
- AI generation status
- Database operations
- Error handling and debugging

## Error Handling

- **Database connection failures**: Graceful fallback with reconnection attempts
- **Azure upload failures**: Continues processing, logs errors
- **Video download failures**: Retries with exponential backoff
- **AI generation failures**: Logs errors, continues with next frame
- **Graceful shutdown**: Handles SIGINT and SIGTERM signals

## Performance Optimization

- **Multi-threading**: Configurable number of worker threads
- **Batch processing**: Processes multiple videos concurrently
- **Memory management**: Cleans up temporary files automatically
- **Rate limiting**: Respects API limits with configurable delays

## Customization

### Adding New Keywords
```python
def main():
    keywords = [
        "me core",
        "dance moves",
        "funny moments",
        "cooking tips",
        "travel adventures"
    ]
```

### Changing Frame Interval
```python
FRAME_INTERVAL = 15  # Extract every 15th frame for more frequent sampling
```

### Adjusting AI Models
```python
# For text generation
model = genai.GenerativeModel('gemini-1.5-pro')

# For image generation
image_model = genai.GenerativeModel('gemini-1.5-pro')
```

## Troubleshooting

### Common Issues

1. **Google API Key Error**: Ensure `GOOGLE_API_KEY` is set correctly
2. **Database Connection Failed**: Check MySQL credentials and SSL certificate path
3. **Azure Upload Failed**: Verify connection string and container name
4. **Video Download Failed**: Check TikTok API key and rate limits

### Debug Mode
Enable detailed debugging by setting logging level:
```python
logging.basicConfig(level=logging.DEBUG)
```

## Monitoring

The script provides real-time progress updates:
- Video processing status
- Frame extraction progress
- AI generation completion
- Database operation results
- Overall pipeline statistics

## Future Enhancements

- **Batch processing**: Process multiple keywords simultaneously
- **Resume capability**: Continue from where it left off
- **Quality filtering**: Filter videos based on engagement metrics
- **Custom prompt templates**: User-defined prompt styles
- **Export functionality**: Export results to various formats

## Support

For issues or questions:
1. Check the log files for detailed error information
2. Verify all environment variables are set correctly
3. Ensure database and Azure connections are working
4. Check API rate limits and quotas

---

**Note**: This script is designed for educational and research purposes. Please ensure compliance with TikTok's Terms of Service and respect rate limits when using the API.
