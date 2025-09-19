# TikTok Video Downloader & Screenshot Generator

This system downloads TikTok videos based on keywords and extracts the first frame of each video as inspiration images.

## Features

- **Keyword-based search**: Search for videos using specific keywords
- **Bulk download**: Download up to 100 videos per keyword
- **Automatic screenshot generation**: Extract first frame from each video
- **Concurrent processing**: Use multiple threads for faster downloads
- **Error handling**: Retry failed downloads with exponential backoff
- **Progress tracking**: Real-time progress updates and detailed summaries

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Verify Setup

Before running the full download, test the API connection:

```bash
python test_download.py
```

This will verify:
- Directory access and permissions
- TikTok Search API connectivity
- TikTok Download API functionality

### 3. Configure Keywords

Edit `find_inspirations.py` to modify the keywords list:

```python
keywords = ["core", "fitness", "cooking", "travel", "fashion"]
```

## Usage

### Run the Full Download

```bash
python find_inspirations.py
```

This will:
1. Search for videos for each keyword
2. Download up to 100 videos per keyword
3. Extract the first frame from each video
4. Save screenshots to `static/inspirations/`
5. Clean up temporary video files
6. Provide a detailed summary

### Configuration Options

Edit these variables in `find_inspirations.py`:

```python
MAX_VIDEOS_PER_KEYWORD = 100      # Videos per keyword
MAX_WORKERS = 5                    # Concurrent download threads
OUTPUT_DIR = "static/inspirations" # Screenshot output directory
VIDEO_CACHE_DIR = "tmp/tiktok_videos" # Temporary video storage
```

## Output Structure

```
static/inspirations/
├── core_12345_frame1.jpg
├── core_67890_frame1.jpg
├── fitness_11111_frame1.jpg
├── fitness_22222_frame1.jpg
└── ...
```

## File Naming Convention

Screenshots are named: `{keyword}_{video_id}_frame1.jpg`

## Error Handling

- **Retry Logic**: Failed downloads are retried up to 3 times with exponential backoff
- **Rate Limiting**: Built-in delays to avoid API rate limits
- **Connection Management**: Proper connection cleanup and error handling
- **Logging**: Detailed progress and error reporting

## API Requirements

- **RapidAPI Key**: Required for TikTok API access
- **Rate Limits**: Respects API rate limits with built-in delays
- **SSL Handling**: Configured for development/testing environments

## Troubleshooting

### Common Issues

1. **API Key Invalid**: Check your RapidAPI key in the script
2. **Directory Permissions**: Ensure write access to output directories
3. **Network Issues**: Check internet connection and firewall settings
4. **Rate Limiting**: Reduce `MAX_WORKERS` if hitting API limits

### Debug Mode

Run the test script to diagnose issues:

```bash
python test_download.py
```

## Performance Tips

- **Concurrent Downloads**: Adjust `MAX_WORKERS` based on your system and API limits
- **Batch Processing**: Process keywords sequentially to avoid overwhelming the API
- **Storage Management**: Videos are automatically cleaned up after frame extraction

## Safety Features

- **Automatic Cleanup**: Temporary video files are removed after processing
- **Error Recovery**: Failed downloads don't stop the entire process
- **Resource Management**: Proper connection and file handle cleanup

## License

This project is for educational and research purposes. Please respect TikTok's terms of service and copyright laws.
