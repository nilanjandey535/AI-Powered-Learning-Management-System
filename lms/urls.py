# Main URL routing configuration
from django.contrib import admin

from django.urls import path
from django.conf import settings
from django.conf.urls.static import static

from modern_lms import views

urlpatterns = [

    path('login/', views.login_page, name='login'),
    path('register/', views.register_page, name='register'),
    path('logout/', views.logout_page, name='logout'),

    path('', views.home, name='home'),

    path('dashboard/', views.dashboard, name='dashboard'),
    path('learning/', views.learning, name='learning'),
    path('learning/<int:course_id>/', views.learning, name='learning_course'),
    path('skills/', views.skills, name='skills'),
    path('analytics/', views.analytics, name='analytics'),
    path('quiz/', views.quiz, name='quiz'),
    path('quiz/<int:quiz_id>/', views.take_quiz, name='take_quiz'),
    path('submit-assignment/<int:assignment_id>/', views.submit_assignment, name='submit_assignment'),
    path('exam/<int:exam_id>/', views.take_exam, name='take_exam'),
    path('update-course-level/<int:course_id>/', views.update_course_level, name='update_course_level'),
    path('update-course-progress/<int:course_id>/', views.update_course_progress, name='update_course_progress'),
    path('track-study-time/', views.track_study_time, name='track_study_time'),

    path('teacher/dashboard/', views.teacher_dashboard, name='teacher_dashboard'),
    path('teacher/skill-progress/', views.teacher_skill_progress, name='teacher_skill_progress'),
    path('teacher/at-risk/', views.teacher_at_risk, name='teacher_at_risk'),
    path('teacher/create-course/', views.teacher_course_creation, name='teacher_course_creation'),
    path('teacher/assignment-submissions/', views.teacher_assignment_submissions, name='teacher_assignment_submissions'),
    path('teacher/assignment-submissions/grade/', views.grade_assignment_submission, name='grade_assignment_submission'),

    path('admin/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin/users/', views.admin_manage_users, name='admin_users'),
    path('admin/management/', views.admin_platform_management, name='admin_platform_management'),
    path('forgot-password/', views.forgot_password, name='forgot_password'),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
