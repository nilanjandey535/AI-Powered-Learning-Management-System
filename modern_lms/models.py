# Database Schema for LMS Entities
from django.db import models

class Users(models.Model):
    user_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    email = models.CharField(unique=True, max_length=150)
    password = models.TextField()
    role = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, default='active')

    class Meta:
        managed = False
        db_table = 'users'

    def __str__(self):
        return self.name

class AdminProfile(models.Model):
    admin_id = models.AutoField(primary_key=True)
    user = models.OneToOneField(Users, on_delete=models.CASCADE, db_column='user_id')
    permissions = models.JSONField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'admin_profile'

class Goals(models.Model):
    goal_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'goals'

    def __str__(self):
        return self.name

class Courses(models.Model):
    course_id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=200)
    description = models.TextField(null=True, blank=True)
    created_by = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='created_by', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, default='active')
    course_type = models.CharField(max_length=30, null=True, blank=True)
    level = models.CharField(max_length=10, null=True, blank=True)
    is_ai_recommended = models.BooleanField(default=False)
    goal_tags = models.JSONField(null=True, blank=True)
    estimated_time = models.CharField(max_length=50, null=True, blank=True)
    category = models.CharField(max_length=50, null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'courses'

    def __str__(self):
        return self.title

class AIRecommendations(models.Model):
    user = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='user_id', null=True, blank=True)
    course = models.ForeignKey(Courses, on_delete=models.CASCADE, db_column='course_id', null=True, blank=True)
    goal = models.ForeignKey(Goals, on_delete=models.CASCADE, db_column='goal_id', null=True, blank=True)
    recommended_level = models.CharField(max_length=20, null=True, blank=True)
    roadmap = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    priority = models.IntegerField(default=1)
    status = models.CharField(max_length=20, default='pending')
    is_active = models.BooleanField(default=True)

    class Meta:
        managed = False
        db_table = 'ai_recommendations'

class Assignments(models.Model):
    assignment_id = models.AutoField(primary_key=True)
    course = models.ForeignKey(Courses, on_delete=models.CASCADE, db_column='course_id', null=True, blank=True)
    batch_name = models.CharField(max_length=100, null=True, blank=True)
    title = models.CharField(max_length=200)
    description = models.TextField(null=True, blank=True)
    assignment_type = models.CharField(max_length=50, null=True, blank=True)
    due_date = models.DateTimeField(null=True, blank=True)
    total_marks = models.BigIntegerField(default=100)
    created_by = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='created_by', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, default='active')
    topic = models.ForeignKey('Topics', on_delete=models.CASCADE, db_column='topic_id', null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'assignments'

class AssignmentSubmission(models.Model):
    submission_id = models.AutoField(primary_key=True)
    assignment = models.ForeignKey(Assignments, on_delete=models.CASCADE, db_column='assignment_id', null=True, blank=True)
    student = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='student_id', null=True, blank=True)
    submission_text = models.TextField(null=True, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    marks_obtained = models.IntegerField(null=True, blank=True)
    feedback = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=20, default='pending')
    file_name = models.CharField(max_length=255, null=True, blank=True)
    file_path = models.CharField(max_length=500, null=True, blank=True)
    file_size = models.BigIntegerField(null=True, blank=True)
    file_type = models.CharField(max_length=100, null=True, blank=True)
    percentage = models.FloatField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'assignment_submissions'

class ClassMembership(models.Model):
    teacher = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='teacher_id', related_name='taught_classes')
    student = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='student_id', related_name='enrolled_classes')
    course_id = models.IntegerField(null=True, blank=True)
    class_name = models.CharField(max_length=100, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'class_membership'
        unique_together = ('teacher', 'student', 'class_name')

class Exam(models.Model):
    exam_id = models.AutoField(primary_key=True)
    course = models.ForeignKey(Courses, on_delete=models.CASCADE, db_column='course_id')
    level = models.CharField(max_length=20)
    title = models.CharField(max_length=200)
    description = models.TextField(null=True, blank=True)
    passing_score = models.FloatField(default=40.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'exams'
        unique_together = ('course', 'level')

class ExamQuestion(models.Model):
    question_id = models.AutoField(primary_key=True)
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, db_column='exam_id')
    question_text = models.TextField()
    option_a = models.CharField(max_length=200)
    option_b = models.CharField(max_length=200)
    option_c = models.CharField(max_length=200)
    option_d = models.CharField(max_length=200)
    correct_answer = models.CharField(max_length=1)
    points = models.IntegerField(default=1)

    class Meta:
        managed = False
        db_table = 'exam_questions'

class ExamResult(models.Model):
    result_id = models.AutoField(primary_key=True)
    student = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='student_id')
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, db_column='exam_id')
    score = models.FloatField()
    passed = models.BooleanField()
    taken_at = models.DateTimeField(auto_now_add=True)
    answers = models.JSONField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'exam_results'


class Quizzes(models.Model):
    quiz_id = models.AutoField(primary_key=True)
    topic = models.ForeignKey('Topics', on_delete=models.CASCADE, db_column='topic_id', null=True, blank=True)
    title = models.CharField(max_length=200, null=True, blank=True)
    total_marks = models.IntegerField(null=True, blank=True)
    created_by = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='created_by', null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'quizzes'

class QuizQuestions(models.Model):
    question_id = models.AutoField(primary_key=True)
    quiz = models.ForeignKey(Quizzes, on_delete=models.CASCADE, db_column='quiz_id', null=True, blank=True)
    question_text = models.TextField()
    question_type = models.CharField(max_length=30, default='multiple_choice')
    option_a = models.TextField(null=True, blank=True)
    option_b = models.TextField(null=True, blank=True)
    option_c = models.TextField(null=True, blank=True)
    option_d = models.TextField(null=True, blank=True)
    correct_answer = models.CharField(max_length=10, null=True, blank=True)
    marks = models.IntegerField(default=1)
    difficulty = models.CharField(max_length=20, default='medium')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'quiz_questions'

class QuizAttempts(models.Model):
    attempt_id = models.AutoField(primary_key=True)
    student = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='user_id')
    quiz = models.ForeignKey(Quizzes, on_delete=models.CASCADE, db_column='quiz_id')
    score = models.IntegerField(null=True, blank=True)
    attempt_date = models.DateTimeField(auto_now_add=True)
    marks_obtained = models.FloatField(null=True, blank=True)
    percentage = models.FloatField(null=True, blank=True)
    answers = models.JSONField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'quiz_attempts'

class RiskStatus(models.Model):
    risk_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='user_id', null=True, blank=True)
    course = models.ForeignKey(Courses, on_delete=models.CASCADE, db_column='course_id', null=True, blank=True)
    risk_level = models.CharField(max_length=20, null=True, blank=True)
    avg_quiz_score = models.FloatField(null=True, blank=True)
    attendance_rate = models.FloatField(null=True, blank=True)
    assignment_completion = models.BooleanField(null=True, blank=True)
    weak_topics = models.TextField(null=True, blank=True)
    overall_performance = models.FloatField(null=True, blank=True)
    last_active = models.DurationField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'risk_status'
        unique_together = ('user', 'course')

class StudentCourseProgress(models.Model):
    progress_id = models.AutoField(primary_key=True)
    student = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='student_id', null=True, blank=True)
    course = models.ForeignKey(Courses, on_delete=models.CASCADE, db_column='course_id', null=True, blank=True)
    progress_percent = models.FloatField(default=0.0)
    mastery_score = models.FloatField(default=0.0)
    completed = models.BooleanField(default=False)
    started_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    current_level = models.CharField(max_length=10, default='low')
    level_unlocked = models.BooleanField(default=True)

    class Meta:
        managed = False
        db_table = 'student_course_progress'
        unique_together = ('student', 'course')

class StudentGoals(models.Model):
    user = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='user_id', null=True, blank=True)
    goal = models.ForeignKey(Goals, on_delete=models.CASCADE, db_column='goal_id', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'student_goals'

class StudentProfile(models.Model):
    profile_id = models.AutoField(primary_key=True)
    user = models.OneToOneField(Users, on_delete=models.CASCADE, db_column='user_id')
    goal = models.CharField(max_length=100, null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'student_profile'

class TeacherProfile(models.Model):
    teacher_id = models.AutoField(primary_key=True)
    user = models.OneToOneField(Users, on_delete=models.CASCADE, db_column='user_id')
    specialization = models.CharField(max_length=150, null=True, blank=True)
    experience_years = models.IntegerField(default=0)

    class Meta:
        managed = False
        db_table = 'teacher_profile'

class Topics(models.Model):
    topic_id = models.AutoField(primary_key=True)
    course = models.ForeignKey(Courses, on_delete=models.CASCADE, db_column='course_id', null=True, blank=True)
    title = models.CharField(max_length=200)
    content_url = models.TextField(null=True, blank=True)
    difficulty_level = models.CharField(max_length=20, default='medium')
    created_by = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='created_by', null=True, blank=True)
    sequence_order = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'topics'

class TopicContent(models.Model):
    content_id = models.AutoField(primary_key=True)
    topic = models.ForeignKey(Topics, on_delete=models.CASCADE, db_column='topic_id', null=True, blank=True)
    title = models.CharField(max_length=200, null=True, blank=True)
    explanation = models.TextField(null=True, blank=True)
    examples = models.TextField(null=True, blank=True)
    real_world_use = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'topic_content'

class UserCourseLevel(models.Model):
    user = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='user_id')
    course = models.ForeignKey(Courses, on_delete=models.CASCADE, db_column='course_id')
    current_level = models.CharField(max_length=20, default='beginner')
    unlocked_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'user_course_level'
        unique_together = ('user', 'course')

class UserSessions(models.Model):
    session_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(Users, on_delete=models.CASCADE, db_column='user_id', null=True, blank=True)
    login_time = models.DateTimeField()
    logout_time = models.DateTimeField(null=True, blank=True)
    session_duration = models.DurationField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'user_sessions'
