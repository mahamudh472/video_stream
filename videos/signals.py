from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Video
from .utils import process_video_sync


@receiver(post_save, sender=Video)
def process_video_on_upload(sender, instance, created, **kwargs):
    """
    Signal handler that processes video synchronously when a new video is uploaded.
    
    Args:
        sender: The model class (Video)
        instance: The actual Video instance being saved
        created: Boolean indicating if this is a new record
        **kwargs: Additional keyword arguments
    """
    # Only process if this is a newly created video and it hasn't been processed yet
    if created and not instance.processed:
        print(f"New video uploaded (ID: {instance.id}). Starting processing...")
        success, message = process_video_sync(instance.id)
        if success:
            print(f"✓ {message}")
        else:
            print(f"✗ {message}")
