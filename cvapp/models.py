from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User


class CV(models.Model):
    """CV model for storing and scoring candidate information"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cvs', null=True, blank=True)
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20, null=True, blank=True)
    summary = models.TextField(null=True, blank=True)
    skills = models.TextField()
    experience = models.TextField()
    education = models.TextField()
    certificates = models.TextField(null=True, blank=True)
    languages = models.TextField(null=True, blank=True)
    interests = models.TextField(null=True, blank=True)
    style = models.CharField(max_length=50, default='professional')
    color = models.CharField(max_length=50, default='blue')
    score = models.FloatField(null=True, blank=True, help_text="AI-computed CV score (0-100)")
    ai_feedback = models.TextField(null=True, blank=True, help_text="AI-generated feedback on CV quality")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "CV"
        verbose_name_plural = "CVs"

    def __str__(self):
        score_text = f"{self.score:.1f}" if self.score is not None else "Pending"
        return f"{self.name} (Score: {score_text})"