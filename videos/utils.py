import subprocess
from pathlib import Path
from typing import Dict, Tuple


def generate_hls_segments(input_path: str, output_dir: Path, resolution_label: str, resolution_size: str) -> Tuple[bool, str]:
    """
    Generate HLS segments for a specific resolution.
    
    Args:
        input_path: Path to the input video file
        output_dir: Directory where HLS files will be saved
        resolution_label: Label for the resolution (e.g., '360p', '720p')
        resolution_size: Resolution dimensions (e.g., '640x360')
    
    Returns:
        Tuple of (success: bool, output_path: str)
    """
    out_path = output_dir / f"{resolution_label}.m3u8"
    
    try:
        result = subprocess.run([
            "ffmpeg", "-i", input_path,
            "-vf", f"scale={resolution_size}",
            "-c:a", "aac", "-ar", "48000", "-c:v", "h264", "-profile:v", "main",
            "-crf", "20", "-sc_threshold", "0",
            "-g", "48", "-keyint_min", "48",
            "-hls_time", "4", "-hls_playlist_type", "vod",
            "-hls_segment_filename", str(output_dir / f"{resolution_label}_%03d.ts"),
            str(out_path)
        ], check=True, capture_output=True, text=True)
        return True, str(out_path)
    except subprocess.CalledProcessError as e:
        return False, f"Error: {e.stderr}"


def create_master_playlist(output_dir: Path, resolutions: Dict[str, str]) -> str:
    """
    Create a master HLS playlist that references all resolution variants.
    
    Args:
        output_dir: Directory where the master playlist will be saved
        resolutions: Dictionary mapping resolution labels to dimensions
    
    Returns:
        Path to the created master playlist
    """
    playlist_content = "#EXTM3U\n#EXT-X-VERSION:3\n"
    
    # Bandwidth estimates for different resolutions
    bandwidth_map = {
        "360p": 800000,
        "480p": 1400000,
        "720p": 2800000,
        "1080p": 5000000,
    }
    
    for label, size in resolutions.items():
        bandwidth = bandwidth_map.get(label, 800000)
        playlist_content += f"#EXT-X-STREAM-INF:BANDWIDTH={bandwidth},RESOLUTION={size}\n{label}.m3u8\n"
    
    master_path = output_dir / "master.m3u8"
    with open(master_path, "w") as f:
        f.write(playlist_content)
    
    return str(master_path)


def get_video_output_directory(video_file_path: str, video_id: int) -> Path:
    """
    Get or create the output directory for processed video files.
    
    Args:
        video_file_path: Path to the original video file
        video_id: ID of the video object
    
    Returns:
        Path object for the output directory
    """
    output_dir = Path(video_file_path).parent / f"hls_{video_id}"
    output_dir.mkdir(exist_ok=True)
    return output_dir


def get_supported_resolutions() -> Dict[str, str]:
    """
    Get the dictionary of supported video resolutions.
    
    Returns:
        Dictionary mapping resolution labels to dimensions
    """
    return {
        "360p": "640x360",
        "480p": "854x480",
        "720p": "1280x720",
        "1080p": "1920x1080",
    }


def cleanup_video_files(output_dir: Path) -> bool:
    """
    Clean up all HLS files in the output directory.
    
    Args:
        output_dir: Directory containing HLS files to clean up
    
    Returns:
        True if cleanup was successful, False otherwise
    """
    try:
        if output_dir.exists():
            for file in output_dir.glob("*"):
                file.unlink()
            output_dir.rmdir()
        return True
    except Exception as e:
        print(f"Error during cleanup: {e}")
        return False


def get_video_info(video_path: str) -> Dict[str, str]:
    """
    Get video file information using ffprobe.
    
    Args:
        video_path: Path to the video file
    
    Returns:
        Dictionary containing video metadata (duration, resolution, codec, etc.)
    """
    try:
        result = subprocess.run([
            "ffprobe", "-v", "quiet",
            "-print_format", "json",
            "-show_format", "-show_streams",
            video_path
        ], check=True, capture_output=True, text=True)
        
        import json
        data = json.loads(result.stdout)
        
        video_stream = next((s for s in data.get('streams', []) if s['codec_type'] == 'video'), None)
        
        if video_stream:
            return {
                'duration': data.get('format', {}).get('duration', 'unknown'),
                'width': video_stream.get('width', 'unknown'),
                'height': video_stream.get('height', 'unknown'),
                'codec': video_stream.get('codec_name', 'unknown'),
                'bitrate': data.get('format', {}).get('bit_rate', 'unknown'),
            }
        return {}
    except (subprocess.CalledProcessError, json.JSONDecodeError) as e:
        return {'error': str(e)}


def process_video_sync(video_id: int) -> Tuple[bool, str]:
    """
    Synchronously process a video without using Celery.
    This function can be called directly from views or management commands.
    
    Args:
        video_id: ID of the Video object to process
    
    Returns:
        Tuple of (success: bool, message: str)
    """
    from .models import Video
    
    try:
        # Get the video object
        video = Video.objects.get(id=video_id)
        input_path = video.file.path
        
        # Set up output directory
        output_dir = get_video_output_directory(input_path, video.id)
        resolutions = get_supported_resolutions()
        
        # Track processing results
        failed_resolutions = []
        
        # Generate HLS segments for each resolution
        for label, size in resolutions.items():
            print(f"Processing {label} resolution...")
            success, result = generate_hls_segments(input_path, output_dir, label, size)
            if not success:
                print(f"Failed to generate {label}: {result}")
                failed_resolutions.append(label)
            else:
                print(f"Successfully generated {label}")
        
        # Create the master playlist
        master_path = create_master_playlist(output_dir, resolutions)
        print(f"Master playlist created at: {master_path}")
        
        # Mark video as processed
        video.processed = True
        video.save()
        
        if failed_resolutions:
            return True, f"Video processed with warnings. Failed resolutions: {', '.join(failed_resolutions)}"
        else:
            return True, "Video processed successfully for all resolutions"
            
    except Video.DoesNotExist:
        return False, f"Video with ID {video_id} not found"
    except Exception as e:
        return False, f"Error processing video: {str(e)}"
