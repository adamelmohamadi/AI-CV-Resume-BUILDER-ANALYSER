from django.urls import include, path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('generator/', views.cv_generator, name='cv_generator'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('builder/chatbot/', views.cv_builder_chatbot, name='cv_builder_chatbot'),
    path('builder/update/', views.update_cv_content, name='update_cv_content'),
    path('builder/download/', views.download_cv_pdf, name='download_cv_pdf'),
    path('analyzer/upload/', views.cv_analyzer_upload, name='cv_analyzer_upload'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('register/', views.register, name='register'),
    path('cv/view/<int:cv_id>/', views.view_cv, name='view_cv'),
    path('cv/edit/<int:cv_id>/', views.edit_cv, name='edit_cv'),
    path('cv/delete/<int:cv_id>/', views.delete_cv, name='delete_cv'),
    path('cv/download/<int:cv_id>/', views.download_cv_pdf_from_saved, name='download_saved_cv'),
    path('accounts/', include('django.contrib.auth.urls')),
]