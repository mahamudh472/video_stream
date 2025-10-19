from django.db import models

class Video(models.Model):
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to='originals/')
    processed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
