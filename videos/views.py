from django.shortcuts import render, redirect
from .models import Video

def upload_video(request):
    if request.method == 'POST':
        video = Video.objects.create(file=request.FILES['video'], title=request.POST['title'])
        # Video processing will be triggered automatically by the signal
        return redirect('success')
    return render(request, 'upload.html')

from django.http import FileResponse, Http404
from django.conf import settings
from pathlib import Path

def stream_video(request, video_id, filename):
    video = Video.objects.get(id=video_id)
    file_path = Path(settings.MEDIA_ROOT) / f"originals/hls_{video.id}" / filename
    if not file_path.exists():
        raise Http404
    return FileResponse(open(file_path, 'rb'))

def index(request):
    videos = Video.objects.all()
    return render(request, 'index.html', {'videos': videos})
