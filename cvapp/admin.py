from django.contrib import admin
from .models import CV


@admin.register(CV)
class CVAdmin(admin.ModelAdmin):
    """Custom admin interface for CV management with score display"""
    list_display = ('name', 'email', 'score_display', 'created_at')
    list_filter = ('score',)
    search_fields = ('name', 'email', 'skills')
    readonly_fields = ('score', 'created_at')
    fieldsets = (
        ('Personal Information', {
            'fields': ('name', 'email')
        }),
        ('CV Content', {
            'fields': ('skills', 'experience', 'education')
        }),
        ('Scoring', {
            'fields': ('score', 'created_at'),
            'classes': ('collapse',)
        }),
    )

    def score_display(self, obj):
        """Display score with color coding"""
        if obj.score is None:
            color = '#6a737d'
            status = 'Pending'
            score_text = 'Pending'
        elif obj.score >= 85:
            color = '#22863a'
            status = 'Excellent'
            score_text = f'{obj.score:.1f}'
        elif obj.score >= 70:
            color = '#0366d6'
            status = 'Good'
            score_text = f'{obj.score:.1f}'
        elif obj.score >= 55:
            color = '#d59800'
            status = 'Fair'
            score_text = f'{obj.score:.1f}'
        else:
            color = '#cb2431'
            status = 'Needs Improvement'
            score_text = f'{obj.score:.1f}'
        
        return f'<span style="color: {color}; font-weight: 600;">{status} ({score_text})</span>'
    
    score_display.short_description = 'Score'
    score_display.allow_tags = True