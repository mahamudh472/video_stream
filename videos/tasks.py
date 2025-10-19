from celery import shared_task
from .models import Video
from .utils import (
    generate_hls_segments,
    create_master_playlist,
    get_video_output_directory,
    get_supported_resolutions
)

@shared_task
def process_video(video_id):
    video = Video.objects.get(id=video_id)
    input_path = video.file.path
    output_dir = get_video_output_directory(input_path, video.id)
    resolutions = get_supported_resolutions()
    
    # Generate HLS segments for each resolution
    for label, size in resolutions.items():
        success, result = generate_hls_segments(input_path, output_dir, label, size)
        if not success:
            print(f"Failed to generate {label}: {result}")
            # Continue with other resolutions even if one fails
    
    # Create the master playlist
    create_master_playlist(output_dir, resolutions)
    
    video.processed = True
    video.save()
