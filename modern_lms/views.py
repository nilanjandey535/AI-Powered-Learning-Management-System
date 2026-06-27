# Core views and logic for LMS application


from django.shortcuts import render, redirect
from django.http import HttpResponse, JsonResponse
from django.contrib import messages
from django.contrib.auth.hashers import make_password, check_password
from functools import wraps
from .models import Users, StudentProfile, TeacherProfile, AdminProfile, Courses, RiskStatus, StudentCourseProgress, Exam, ExamQuestion, ExamResult, ExamAttempt, AIRecommendations, Goals, UserSessions, UserCourseLevel, Topics, TopicContent, ClassMembership, Assignments, AssignmentSubmission, Quizzes, QuizAttempts, StudentGoals
import json
from datetime import datetime, timedelta
from django.db import connection, transaction
from django.db.models import Sum, Q, Avg, Max
from django.conf import settings
from django.core.files.storage import default_storage
from django.utils import timezone
import os



def session_login_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if request.session.get('user_logged_in'):
            return view_func(request, *args, **kwargs)
        return redirect('login')
    return _wrapped


def _get_unlocked_topic_ids_for_course(course, progress_percent):
    from modern_lms.models import Quizzes, QuizQuestions, QuizAttempts

    quizzes_payload = []
    progress_records = StudentCourseProgress.objects.filter(student=student).select_related('course')

    for pr in progress_records:
        course = pr.course
        if not course:
            continue

        unlocked_topic_ids = _get_unlocked_topic_ids_for_course(course, pr.progress_percent)
        if not unlocked_topic_ids:
            continue

        quizzes = Quizzes.objects.filter(topic_id__in=unlocked_topic_ids).select_related('topic__course', 'created_by')
        for q in quizzes:
            question_count = QuizQuestions.objects.filter(quiz=q).count()
            if question_count <= 0:
                continue

            latest_attempt = QuizAttempts.objects.filter(student=student, quiz=q).order_by('-attempt_date').first()
            has_attempt = latest_attempt is not None

            quizzes_payload.append({
                'quiz_id': q.quiz_id,
                'title': q.title or 'Quiz',
                'total_marks': q.total_marks or 0,
                'question_count': question_count,
                'course_id': q.topic.course.course_id if q.topic and q.topic.course else None,
                'course_title': q.topic.course.title if q.topic and q.topic.course else 'Course',
                'topic_id': q.topic.topic_id if q.topic else None,
                'topic_title': q.topic.title if q.topic else 'Topic',
                'has_attempt': has_attempt,
                'status_label': 'Completed' if has_attempt else 'Single Attempt',
                'status_class': 'assignment-status-submitted' if has_attempt else 'assignment-status-pending',
                'marks_obtained': round(float(latest_attempt.marks_obtained or 0), 2) if has_attempt else None,
                'percentage': round(float(latest_attempt.percentage or 0), 2) if has_attempt else None,
                'attempt_date': latest_attempt.attempt_date.strftime('%d %b %Y, %I:%M %p') if has_attempt and latest_attempt.attempt_date else '',
            })

    quizzes_payload.sort(key=lambda item: (item['course_title'], item['topic_title'], item['quiz_id']))
    return quizzes_payload

def login_page(request):
    if request.method == 'POST':
        try:
            first_name = request.POST.get('firstName')
            last_name = request.POST.get('lastName')
            email = request.POST.get('email')
            password = request.POST.get('password')
            role = request.POST.get('role')

            if Users.objects.filter(email=email).exists():
                messages.error(request, 'This email is already registered.')
                return render(request, 'register.html')

            user = Users.objects.create(
                name=f"{first_name} {last_name}",
                email=email,
                password=make_password(password),
                role=role,
                status='active'
            )

            if role == 'student':
                goal = request.POST.get('studentGoal')
                StudentProfile.objects.create(
                    user=user,
                    goal=goal
                )

                if goal:
                    goal_obj, _ = Goals.objects.get_or_create(name=goal)
                    StudentGoals.objects.update_or_create(
                        user=user,
                        defaults={'goal': goal_obj}
                    )

                    from .gemini_service import generate_student_roadmap
                    generate_student_roadmap(user.user_id, goal)
            elif role == 'teacher':
                specialization = request.POST.get('teacherSpec')
                experience_years = request.POST.get('teacherExp')
                TeacherProfile.objects.create(
                    user=user,
                    specialization=specialization,
                    experience_years=int(experience_years) if experience_years else 0
                )
            elif role == 'admin':
                permissions = request.POST.get('adminPerm', '{"manage_users": true, "manage_courses": true, "view_analytics": true}')
                AdminProfile.objects.create(
                    user=user,
                    permissions=json.loads(permissions)
                )

            messages.success(request, 'Registration successful! Please login.')
            return redirect('login')

        except Exception as e:
            messages.error(request, f'Registration failed: {str(e)}')

    return render(request, 'register.html')


def logout_page(request):
    return render(request, 'home.html')

@session_login_required
def dashboard(request):
    user_id = request.session.get('user_id')
    user = Users.objects.get(user_id=user_id)

    course_data = None
    mastery_level = 0
    is_ai_recommended = False
    user_current_level = 'beginner'

    if course_id:
        try:
            course = Courses.objects.get(course_id=course_id)
            is_ai_recommended = course.is_ai_recommended

            print(f"DEBUG: Course '{course.title}' - is_ai_recommended={is_ai_recommended}")

            try:
                progress = StudentCourseProgress.objects.get(student=user, course=course)
                mastery_level = progress.mastery_score
            except StudentCourseProgress.DoesNotExist:
                pass

            try:
                user_level = UserCourseLevel.objects.get(user=user, course=course)
                user_current_level = user_level.current_level
            except UserCourseLevel.DoesNotExist:
                UserCourseLevel.objects.create(user=user, course=course, current_level='beginner')
                user_current_level = 'beginner'

            saved_progress_percent = 0
            saved_completed_topics = []
            try:
                progress = StudentCourseProgress.objects.get(student=user, course=course)
                saved_progress_percent = progress.progress_percent
                mastery_level = progress.mastery_score
                saved_completed_topics = list(range(1, int(progress.progress_percent / 10) + 1)) if progress.progress_percent > 0 else []
            except StudentCourseProgress.DoesNotExist:
                pass

            topics = Topics.objects.filter(course=course).order_by('sequence_order')
            topics_data = []

            for topic in topics:
                topic_contents = TopicContent.objects.filter(topic=topic)

                topic_data = {
                    'id': topic.topic_id,
                    'title': topic.title,
                    'difficulty_level': topic.difficulty_level,
                    'sequence_order': topic.sequence_order,
                    'content': []
                }

                for content in topic_contents:
                    topic_data['content'].append({
                        'title': content.title,
                        'explanation': content.explanation,
                        'examples': content.examples,
                        'real_world_use': content.real_world_use
                    })

                topics_data.append(topic_data)

            course_data = {
                'course_id': course.course_id,
                'title': course.title,
                'description': course.description,
                'full_content': [],
                'topics': topics_data,
                'estimated_time': course.estimated_time,
                'mastery_level': mastery_level,
                'is_ai_recommended': is_ai_recommended,
                'user_current_level': user_current_level,
                'saved_progress_percent': saved_progress_percent,
                'saved_completed_topics': saved_completed_topics,
            }
        except Courses.DoesNotExist:
            pass

    student_goal = None
    goal_id = None
    try:
        student_profile = StudentProfile.objects.get(user=user)
        student_goal = student_profile.goal

        if student_goal:
            try:
                goal_obj = Goals.objects.get(name=student_goal)
                goal_id = goal_obj.goal_id
            except Goals.DoesNotExist:
                pass
    except StudentProfile.DoesNotExist:
        pass

    ai_recommended_courses = []
    ai_recommendations = AIRecommendations.objects.filter(
        user=user,
        is_active=True
    ).select_related('course').order_by('priority')

    latest_roadmap_record = ai_recommendations.filter(roadmap__isnull=False).exclude(roadmap='').order_by('-created_at').first()
    if latest_roadmap_record:
        try:
            roadmap_items = json.loads(latest_roadmap_record.roadmap)
            if isinstance(roadmap_items, list):
                ordered_pairs = []
                for item in roadmap_items:
                    if isinstance(item, dict) and item.get('course_id') is not None:
                        try:
                            priority = int(item.get('priority', 1))
                        except (TypeError, ValueError):
                            priority = 1
                        ordered_pairs.append((item.get('course_id'), priority))

                courses_map = {
                    course.course_id: course
                    for course in Courses.objects.filter(
                        course_id__in=[course_id for course_id, _ in ordered_pairs],
                        status='active'
                    )
                }
                layered_map = {}
                for course_id, priority in ordered_pairs:
                    course = courses_map.get(course_id)
                    if course:
                        ai_recommended_courses.append({'course': course, 'priority': priority})
                        layered_map.setdefault(priority, []).append(course)

                ai_recommended_layers = [
                    {'priority': priority, 'courses': layered_map[priority]}
                    for priority in sorted(layered_map.keys())
                ]
        except (TypeError, ValueError):
            pass

    if not ai_recommended_courses:
        for recommendation in ai_recommendations:
            if recommendation.course:
                ai_recommended_courses.append({'course': recommendation.course, 'priority': recommendation.priority or 1})

        layered_map = {}
        for rec in ai_recommended_courses:
            layered_map.setdefault(rec['priority'], []).append(rec['course'])
        ai_recommended_layers = [
            {'priority': priority, 'courses': layered_map[priority]}
            for priority in sorted(layered_map.keys())
        ]

    teacher_assigned_courses = Courses.objects.filter(
        is_ai_recommended=False,
        status='active'
    ).order_by('course_id')

    student_progress = {}
    progress_records = StudentCourseProgress.objects.filter(student=user)
    for progress in progress_records:
        student_progress[progress.course.course_id] = {
            'mastery_level': progress.mastery_score,
            'current_level': progress.current_level,
            'level_unlocked': progress.level_unlocked,
            'completed': progress.completed
        }

    ai_courses_with_progress = []
    for rec in ai_recommended_courses:
        course = rec['course']
        progress = student_progress.get(course.course_id, {
            'mastery_level': 0,
            'current_level': 'low',
            'level_unlocked': True,
            'completed': False
        })
        ai_courses_with_progress.append({
            'course_id': course.course_id,
            'title': course.title,
            'description': course.description,
            'level': course.level,
            'priority': rec['priority'],
            'mastery_level': progress['mastery_level'],
            'current_level': progress['current_level'],
            'level_unlocked': progress['level_unlocked'],
            'completed': progress['completed']
        })

    teacher_courses_with_progress = []
    for course in teacher_assigned_courses:
        progress = student_progress.get(course.course_id, {
            'mastery_level': 0,
            'current_level': 'low',
            'level_unlocked': True,
            'completed': False
        })
        teacher_courses_with_progress.append({
            'course_id': course.course_id,
            'title': course.title,
            'description': course.description,
            'level': course.level,
            'mastery_level': progress['mastery_level'],
            'current_level': progress['current_level'],
            'level_unlocked': progress['level_unlocked'],
            'completed': progress['completed']
        })

    context = {
        'course_data': course_data,
        'student_goal': student_goal,
        'ai_recommended_courses': ai_courses_with_progress,
        'ai_recommended_layers': ai_recommended_layers,
        'teacher_assigned_courses': teacher_courses_with_progress
    }

    return render(request, 'learning.html', context)

@session_login_required
def skills(request):
    user_id = request.session.get('user_id')
    user = Users.objects.get(user_id=user_id)

    from datetime import datetime, timedelta
    seven_days_ago = timezone.now() - timedelta(days=7)
    sessions = UserSessions.objects.filter(
        user=user,
        login_time__gte=seven_days_ago
    ).order_by('login_time')

    daily_activity = {}
    for session in sessions:
        if session.session_duration:
            session_date = session.login_time.date()
            date_str = session_date.strftime('%Y-%m-%d')
            duration_seconds = session.session_duration.total_seconds()
            daily_activity[date_str] = daily_activity.get(date_str, 0) + duration_seconds

    weekly_data = []
    for i in range(6, -1, -1):
        date = timezone.now().date() - timedelta(days=i)
        date_str = date.strftime('%Y-%m-%d')
        day_name = date.strftime('%A')[:3]
        total_seconds = daily_activity.get(date_str, 0)
        weekly_data.append({
            'day': day_name,
            'date': date_str,
            'hours': round(total_seconds / 3600, 1),
            'minutes': round(total_seconds / 60, 0)
        })

    progress_records = StudentCourseProgress.objects.filter(student=user)
    total_courses = progress_records.count()
    overall_progress = progress_records.aggregate(Avg('progress_percent'))['progress_percent__avg'] or 0
    mastered_topics_count = progress_records.filter(completed=True).count()

    quiz_attempts = QuizAttempts.objects.filter(student=user)
    avg_quiz_score = quiz_attempts.aggregate(Avg('percentage'))['percentage__avg'] or 0

    this_week_seconds = sum(d['hours'] * 3600 for d in weekly_data)
    this_week_hours = round(this_week_seconds / 3600, 1)

    mastery_data = []
    for pr in progress_records.select_related('course'):
        mastery_data.append({
            'course': pr.course.title,
            'score': pr.mastery_score
        })

    risk_info = RiskStatus.objects.filter(user=user).order_by('-updated_at').first()
    weak_topics = []
    if risk_info and risk_info.weak_topics:
        try:
            if risk_info.weak_topics.startswith('[') or risk_info.weak_topics.startswith('{'):
                weak_topics = json.loads(risk_info.weak_topics)
            else:
                weak_topics = [t.strip() for t in risk_info.weak_topics.split(',') if t.strip()]
        except:
            weak_topics = [risk_info.weak_topics]

    thirty_days_ago = timezone.now() - timedelta(days=30)
    total_sessions_30d = UserSessions.objects.filter(user=user, login_time__gte=thirty_days_ago).count()
    consistency_score = round((total_sessions_30d / 30) * 10, 1)

    started_courses = total_courses
    completed_courses = mastered_topics_count
    completion_rate = round((completed_courses / started_courses * 100), 0) if started_courses > 0 else 0

    context = {
        'weekly_activity': weekly_data,
        'user_name': user.name,
        'overall_progress': round(overall_progress, 1),
        'avg_quiz_score': round(avg_quiz_score, 1),
        'this_week_hours': this_week_hours,
        'mastered_topics_count': mastered_topics_count,
        'mastery_data': mastery_data,
        'risk_info': risk_info,
        'weak_topics': weak_topics,
        'consistency_score': consistency_score,
        'completion_rate': completion_rate,
    }

    return render(request, 'analytics.html', context)

@session_login_required
def quiz(request):
    return table_name in connection.introspection.table_names()


def _get_table_columns(table_name):
    submitted_at = submission_data.get('submitted_at')
    return {
        'assignment_id': submission_data.get('assignment_id'),
        'student_id': submission_data.get('student_id'),
        'status': submission_data.get('status') or 'submitted',
        'submission_text': submission_data.get('submission_text') or '',
        'reference_link': submission_data.get('reference_link') if 'reference_link' in available_columns else '',
        'feedback': submission_data.get('feedback') if 'feedback' in available_columns else '',
        'marks_obtained': submission_data.get('marks_obtained') if 'marks_obtained' in available_columns else None,
        'percentage': submission_data.get('percentage') if 'percentage' in available_columns else None,
        'submitted_at': submitted_at.strftime('%d %b %Y, %I:%M %p') if submitted_at else '',
        'file_name': submission_data.get('file_name') if 'file_name' in available_columns else '',
        'file_path': submission_data.get('file_path') if 'file_path' in available_columns else '',
    }


def _merge_submission_text(submission_text, reference_link, available_columns):
    if 'submission_text' not in submission_columns:
        raise ValueError('Assignment submissions are not configured correctly in the database.')

    now = timezone.now()
    stored_submission_text = _merge_submission_text(submission_text, reference_link, submission_columns)
    saved_file = {}

    if uploaded_file:
        timestamp = now.strftime('%Y%m%d%H%M%S')
        safe_name = f"{student_id}_{timestamp}_{uploaded_file.name}"
        relative_path = os.path.join('assignments', str(assignment_id), safe_name).replace('\\', '/')
        saved_path = default_storage.save(relative_path, uploaded_file)
        saved_file = {
            'file_name': uploaded_file.name,
            'file_path': saved_path,
            'file_size': uploaded_file.size,
            'file_type': uploaded_file.content_type or '',
        }

    def fetch_saved_submission(cursor, submission_id):
        select_columns = ['assignment_id', 'student_id', 'submission_text']
        optional_columns = ['status', 'submitted_at', 'reference_link', 'file_name', 'file_path']
        select_columns.extend([column for column in optional_columns if column in submission_columns])
        cursor.execute(
            [submission_id],
        )
        row = cursor.fetchone()
        row_map = dict(zip(select_columns, row))
        return {
            'created': False,
            'submission_id': submission_id,
            'submitted_at': row_map.get('submitted_at') or now,
            'status': row_map.get('status') or 'submitted',
            'submission_text': row_map.get('submission_text') or '',
            'reference_link': row_map.get('reference_link') or '',
            'file_name': row_map.get('file_name') or '',
            'file_path': row_map.get('file_path') or '',
        }

    with connection.cursor() as cursor:
        cursor.execute(
            [assignment_id, student_id],
        )
        existing_row = cursor.fetchone()

        if existing_row:
            submission_id, submitted_at = existing_row
            update_columns = []
            update_values = []

            if 'submission_text' in submission_columns:
                update_columns.append('submission_text = %s')
                update_values.append(stored_submission_text or None)
            if 'status' in submission_columns:
                update_columns.append('status = %s')
                update_values.append('submitted')
            if 'reference_link' in submission_columns:
                update_columns.append('reference_link = %s')
                update_values.append(reference_link or None)
            if 'updated_at' in submission_columns:
                update_columns.append('updated_at = %s')
                update_values.append(now)

            for key in ['file_name', 'file_path', 'file_size', 'file_type']:
                if key in submission_columns and key in saved_file:
                    update_columns.append(f'{key} = %s')
                    update_values.append(saved_file[key])

            if update_columns:
                update_values.append(submission_id)
                cursor.execute(
                    update_values,
                )

            saved_submission = fetch_saved_submission(cursor, submission_id)
            saved_submission['created'] = False
            if not saved_submission['submitted_at']:
                saved_submission['submitted_at'] = submitted_at or now
            return saved_submission

        insert_columns = ['assignment_id', 'student_id', 'submission_text']
        insert_values = [assignment_id, student_id, stored_submission_text or None]

        if 'status' in submission_columns:
            insert_columns.append('status')
            insert_values.append('submitted')
        if 'reference_link' in submission_columns:
            insert_columns.append('reference_link')
            insert_values.append(reference_link or None)
        if 'submitted_at' in submission_columns:
            insert_columns.append('submitted_at')
            insert_values.append(now)
        if 'updated_at' in submission_columns:
            insert_columns.append('updated_at')
            insert_values.append(now)

        for key in ['file_name', 'file_path', 'file_size', 'file_type']:
            if key in submission_columns and key in saved_file:
                insert_columns.append(key)
                insert_values.append(saved_file[key])

        placeholders = ', '.join(['%s'] * len(insert_columns))
        cursor.execute(
            insert_values,
        )
        submission_id = cursor.fetchone()[0]

    with connection.cursor() as cursor:
        saved_submission = fetch_saved_submission(cursor, submission_id)
    saved_submission['created'] = True
    return saved_submission


def _get_assignment_access_filter(membership):
    if not assignment.due_date:
        return True
    current_time = current_time or timezone.now()
    due_date = assignment.due_date

    if timezone.is_naive(due_date) and timezone.is_aware(current_time):
        current_time = timezone.make_naive(current_time)
    elif timezone.is_aware(due_date) and timezone.is_naive(current_time):
        current_time = timezone.make_aware(current_time, timezone.get_current_timezone())
    return due_date >= current_time


def _student_can_access_assignment(student, assignment):
    memberships = ClassMembership.objects.filter(student=student).select_related('course', 'teacher')

    assignment_filters = Q()
    for membership in memberships:
        membership_filter = _get_assignment_access_filter(membership)
        if membership_filter:
            assignment_filters |= membership_filter

    if not assignment_filters:
        return []

    raw_assignments = (
        Assignments.objects.filter(assignment_filters, status='active')
        .select_related('course', 'created_by')
        .order_by('due_date', '-created_at')
    )

    current_time = timezone.now()
    assignments = []
    seen_ids = set()
    for assignment in raw_assignments:
        if assignment.assignment_id not in seen_ids and _is_assignment_visible_to_student(assignment, current_time):
            assignments.append(assignment)
            seen_ids.add(assignment.assignment_id)

    submission_columns = _get_table_columns('assignment_submissions')
    submissions_by_assignment = {}
    if assignment_submission_enabled and assignments:
        selected_fields = ['assignment_id', 'student_id', 'submission_text', 'status', 'submitted_at']
        optional_fields = ['reference_link', 'feedback', 'marks_obtained', 'percentage', 'file_name', 'file_path']
        selected_fields.extend([field for field in optional_fields if field in submission_columns])

        submissions = AssignmentSubmission.objects.filter(
            student=student,
            assignment__in=assignments,
        ).values(*selected_fields)
        submissions_by_assignment = {
            submission['assignment_id']: _build_submission_payload(submission, submission_columns)
            for submission in submissions
        }

    assignment_cards = []
    for assignment in assignments:
        submission = submissions_by_assignment.get(assignment.assignment_id)
        assignment_cards.append({
            'assignment_id': assignment.assignment_id,
            'title': assignment.title,
            'description': assignment.description or 'No instructions provided yet.',
            'assignment_type': assignment.assignment_type or 'general',
            'course_title': assignment.course.title if assignment.course else 'General Assignment',
            'class_name': assignment.batch_name or 'Unclassified',
            'teacher_name': assignment.created_by.name if assignment.created_by else 'Teacher',
            'total_marks': assignment.total_marks or 0,
            'due_date_display': assignment.due_date.strftime('%d %b %Y, %I:%M %p') if assignment.due_date else 'No due date',
            'due_date_iso': assignment.due_date.isoformat() if assignment.due_date else '',
            'status': submission['status'] if submission else 'pending',
            'has_submission': bool(submission),
            'submission_text': submission['submission_text'] if submission else '',
            'reference_link': submission['reference_link'] if submission else '',
            'feedback': submission['feedback'] if submission and submission['feedback'] else '',
            'marks_obtained': submission['marks_obtained'] if submission and submission['marks_obtained'] is not None else None,
            'percentage': submission['percentage'] if submission and submission['percentage'] is not None else None,
            'submitted_at': submission['submitted_at'] if submission else '',
            'file_name': submission['file_name'] if submission else '',
            'file_path': submission['file_path'] if submission else '',
        })

    return assignment_cards


@session_login_required
def submit_assignment(request, assignment_id):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Invalid request method.'}, status=405)

    if request.session.get('user_role') != 'teacher':
        return JsonResponse({'success': False, 'message': 'Only teachers can update marks.'}, status=403)

    if not _db_table_exists('assignment_submissions'):
        return JsonResponse({
            'success': False,
            'message': 'Assignment submissions are not available yet.',
        }, status=503)

    submission_columns = _get_table_columns('assignment_submissions')
    if 'marks_obtained' not in submission_columns or 'percentage' not in submission_columns:
        return JsonResponse({
            'success': False,
            'message': 'Marks and percentage cannot be saved until the latest assignment submission schema is available.',
        }, status=503)

    try:
        data = json.loads(request.body or '{}')
        assignment_id = data.get('assignment_id')
        student_id = data.get('student_id')
        marks_obtained = data.get('marks_obtained')

        if assignment_id in (None, '') or student_id in (None, '') or marks_obtained in (None, ''):
            return JsonResponse({
                'success': False,
                'message': 'Assignment, student, and marks are required.',
            }, status=400)

        try:
            marks_value = float(marks_obtained)
        except (TypeError, ValueError):
            return JsonResponse({
                'success': False,
                'message': 'Enter a valid numeric mark.',
            }, status=400)

        teacher = Users.objects.get(user_id=request.session.get('user_id'), role='teacher')
        assignment = Assignments.objects.get(assignment_id=assignment_id, created_by=teacher)
        total_marks = float(assignment.total_marks or 0)

        if marks_value < 0 or marks_value > total_marks:
            return JsonResponse({
                'success': False,
                'message': f'Marks must be between 0 and {assignment.total_marks or 0}.',
            }, status=400)

        percentage_value = round((marks_value / total_marks) * 100, 2) if total_marks > 0 else 0.0

        with connection.cursor() as cursor:
            update_columns = ['marks_obtained = %s', 'percentage = %s']
            update_values = [marks_value, percentage_value]
            if 'updated_at' in submission_columns:
                update_columns.append('updated_at = %s')
                update_values.append(timezone.now())

            update_values.extend([assignment.assignment_id, student_id])
            cursor.execute(
                update_values,
            )

            if cursor.rowcount == 0:
                return JsonResponse({
                    'success': False,
                    'message': 'No submission was found for this student.',
                }, status=404)

        return JsonResponse({
            'success': True,
            'message': 'Marks saved successfully.',
            'marks_obtained': marks_value,
            'percentage': percentage_value,
            'assignment_id': assignment.assignment_id,
            'student_id': int(student_id),
        })
    except Users.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'Teacher account not found.'}, status=404)
    except Assignments.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'Assignment not found for this teacher.'}, status=404)
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': 'Invalid request payload.'}, status=400)
    except Exception as e:
        print(f'Assignment grading error: {e}')
        return JsonResponse({
            'success': False,
            'message': 'We could not save marks right now. Please try again later.',
        }, status=500)


@session_login_required
def teacher_assignment_submissions(request):
    teacher_id = request.session.get('user_id')
    teacher = Users.objects.get(user_id=teacher_id)
    assignments = Assignments.objects.filter(created_by=teacher).order_by('-created_at').select_related('course')
    submission_columns = _get_table_columns('assignment_submissions')
    selected_fields = ['assignment_id', 'student_id', 'submission_text', 'status', 'submitted_at']
    optional_fields = ['reference_link', 'feedback', 'marks_obtained', 'percentage', 'file_name', 'file_path']
    selected_fields.extend([field for field in optional_fields if field in submission_columns])
    submissions = AssignmentSubmission.objects.filter(
        assignment__in=assignments
    ).values(*selected_fields, 'student__name').order_by('-submitted_at')
    assignments_map = {}
    for a in assignments:
        assignments_map[a.assignment_id] = {
            'assignment_id': a.assignment_id,
            'title': a.title,
            'course_title': a.course.title if a.course else 'General',
            'class_name': a.batch_name or 'Unclassified',
            'total_marks': a.total_marks or 0,
            'due_date_display': a.due_date.strftime('%d %b %Y, %I:%M %p') if a.due_date else 'No due date',
            'submissions': []
        }
    for s in submissions:
        item = {
            'student_id': s['student_id'],
            'student_name': s['student__name'],
            'status': s.get('status') or 'submitted',
            'submitted_at': s['submitted_at'].strftime('%d %b %Y, %I:%M %p') if s.get('submitted_at') else '',
            'submission_text': s.get('submission_text') or '',
            'reference_link': s.get('reference_link') or '',
            'file_name': s.get('file_name') or '',
            'file_url': f"{settings.MEDIA_URL}{s.get('file_path')}" if s.get('file_path') else '',
            'marks_obtained': s.get('marks_obtained') if s.get('marks_obtained') is not None else '',
            'percentage': s.get('percentage') if s.get('percentage') is not None else '',
            'feedback': s.get('feedback') or '',
        }
        if s['assignment_id'] in assignments_map:
            assignments_map[s['assignment_id']]['submissions'].append(item)
    assignment_list = list(assignments_map.values())
    context = {
        'teacher_name': teacher.name,
        'assignments': assignment_list,
        'media_url': settings.MEDIA_URL,
        'marks_enabled': 'marks_obtained' in submission_columns and 'percentage' in submission_columns,
    }
    return render(request, 'teacher_assignment_submissions.html', context)

@session_login_required
def take_exam(request, exam_id):
    user_id = request.session.get('user_id')
    student = Users.objects.get(user_id=user_id)

    from modern_lms.models import Quizzes, QuizQuestions, QuizAttempts

    try:
        if not _db_table_exists('quiz_attempts'):
            messages.error(request, 'Quiz attempts table is not available yet. Please run the latest database migration first.')
            return redirect('quiz')

        quiz = Quizzes.objects.select_related('topic__course').get(quiz_id=quiz_id)
        questions = QuizQuestions.objects.filter(quiz=quiz)
        if not questions.exists():
            messages.error(request, 'This quiz does not have any saved questions yet. Please ask your teacher to recreate it.')
            return redirect('quiz')

        topic = quiz.topic
        if not topic or not topic.course:
            messages.error(request, 'Quiz topic is not properly configured.')
            return redirect('quiz')

        try:
            progress = StudentCourseProgress.objects.get(student=student, course=topic.course)
        except StudentCourseProgress.DoesNotExist:
            messages.error(request, 'This quiz is locked until you reach this topic.')
            return redirect('quiz')

        unlocked_topic_ids = _get_unlocked_topic_ids_for_course(topic.course, progress.progress_percent)
        if quiz.topic_id not in unlocked_topic_ids:
            messages.error(request, 'This quiz is locked until you reach this topic.')
            return redirect('quiz')

        existing_attempt = QuizAttempts.objects.filter(student=student, quiz=quiz).order_by('-attempt_date').first()
        if existing_attempt:
            messages.info(request, 'You already used your single chance for this quiz.')
            return redirect('quiz')

        if request.method == 'POST':
            answers = {}
            obtained_marks = 0.0
            total_marks = 0.0

            for q in questions:
                answer_key = f'question_{q.question_id}'
                student_answer = request.POST.get(answer_key)
                answers[str(q.question_id)] = student_answer
                total_marks += float(q.marks or 1)
                if student_answer and q.correct_answer and student_answer.strip().upper() == (q.correct_answer or '').strip().upper():
                    obtained_marks += float(q.marks or 1)

            obtained_marks = round(obtained_marks, 2)
            total_marks = round(total_marks, 2)
            percentage = round((obtained_marks / total_marks) * 100.0, 2) if total_marks > 0 else 0.0

            with transaction.atomic():
                QuizAttempts.objects.create(
                    student=student,
                    quiz=quiz,
                    score=int(round(percentage)),
                    marks_obtained=obtained_marks,
                    percentage=percentage,
                    answers=answers,
                )

            messages.success(request, f'Assessment submitted. You scored {obtained_marks:.0f}/{total_marks:.0f} ({percentage:.1f}%).')
            return redirect('quiz')

        context = {
            'quiz': {
                'quiz_id': quiz.quiz_id,
                'title': quiz.title or 'Quiz',
                'course_title': topic.course.title,
                'topic_title': topic.title,
                'total_marks': quiz.total_marks or questions.aggregate(Sum('marks')).get('marks__sum') or questions.count(),
            },
            'questions': questions,
        }
        return render(request, 'quiz_take.html', context)

    except Quizzes.DoesNotExist:
        messages.error(request, 'Quiz not found.')
        return redirect('quiz')

@session_login_required
def update_course_level(request, course_id):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Invalid request method'}, status=405)

    try:
        import json
        user_id = request.session.get('user_id')
        user = Users.objects.get(user_id=user_id)
        course = Courses.objects.get(course_id=course_id)

        data = json.loads(request.body)
        progress_percent = data.get('progress_percent', 0)
        mastery_score = data.get('mastery_score', 0)
        completed_topics = data.get('completed_topics', [])

        progress, created = StudentCourseProgress.objects.update_or_create(
            student=user,
            course=course,
            defaults={
                'progress_percent': progress_percent,
                'mastery_score': mastery_score,
                'completed': progress_percent >= 100,
            }
        )

        return JsonResponse({
            'success': True,
            'message': 'Progress saved successfully',
            'progress_percent': progress_percent,
            'mastery_score': mastery_score
        })

    except Users.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'User not found'}, status=404)
    except Courses.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'Course not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@session_login_required
def track_study_time(request):
    risk_data = RiskStatus.objects.filter(user=student).order_by('-updated_at').first()
    overall_performance = float(risk_data.overall_performance or 0) if risk_data else 0.0
    return risk_data, overall_performance

@session_login_required
def teacher_dashboard(request):
    user_id = request.session.get('user_id')
    user = Users.objects.get(user_id=user_id)

    teacher_id_from_profile = None
    try:
        teacher_profile = TeacherProfile.objects.get(user=user)
        teacher_id_from_profile = teacher_profile.teacher_id
    except TeacherProfile.DoesNotExist:
        pass

    query = "SELECT id FROM class_membership WHERE teacher_id = %s OR teacher_id = %s"
    params = [user_id, teacher_id_from_profile if teacher_id_from_profile else user_id]

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        membership_ids = [row[0] for row in cursor.fetchall()]

    class_memberships = ClassMembership.objects.filter(id__in=membership_ids).select_related('student', 'course')

    unique_students = {}
    for membership in class_memberships:
        student = membership.student
        if student.user_id not in unique_students:
            student_courses = ClassMembership.objects.filter(student=student).select_related('course')

            skill_breakdown = []
            all_topic_scores = []
            weak_topics_list = []
            total_quiz_score = 0
            quiz_count = 0

            for scm in student_courses:
                course = scm.course
                if not course:
                    continue

                try:
                    course_progress_obj = StudentCourseProgress.objects.get(student=student, course=course)
                    course_overall_progress = course_progress_obj.progress_percent
                except StudentCourseProgress.DoesNotExist:
                    course_overall_progress = 0

                topics = Topics.objects.filter(course=course).order_by('sequence_order')
                num_topics = topics.count()

                for i, topic in enumerate(topics):
                    topic_weight = 100.0 / num_topics if num_topics > 0 else 0
                    topic_threshold = (i + 1) * topic_weight
                    topic_course_progress = 100 if course_overall_progress >= (topic_threshold - 0.01) else 0

                    assignments = Assignments.objects.filter(topic=topic)
                    submissions = AssignmentSubmission.objects.filter(student=student, assignment__in=assignments)
                    if submissions.exists():
                        assessment_score = sum([s.percentage or 0 for s in submissions]) / submissions.count()
                    else:
                        assessment_score = None

                    quizzes = Quizzes.objects.filter(topic=topic)
                    quiz_attempts = QuizAttempts.objects.filter(student=student, quiz__in=quizzes)
                    if quiz_attempts.exists():
                        q_score = sum([qa.percentage or 0 for qa in quiz_attempts]) / quiz_attempts.count()
                        total_quiz_score += q_score
                        quiz_count += 1
                        quiz_score = q_score
                    else:
                        quiz_score = None

                    metrics = [m for m in [topic_course_progress, assessment_score, quiz_score] if m is not None]
                    topic_overall_score = sum(metrics) / len(metrics) if metrics else 0
                    all_topic_scores.append(topic_overall_score)

                    if topic_overall_score < 40:
                        weak_topics_list.append(topic.title)

                    if topic_overall_score >= 75:
                        status = 'mastered'
                        icon = '✅'
                    elif topic_overall_score >= 50:
                        status = 'in-progress'
                        icon = '⚠️'
                    else:
                        status = 'needs-improvement'
                        icon = '🔴'

                    skill_breakdown.append({
                        'name': f"{course.title}: {topic.title}",
                        'score': round(topic_overall_score),
                        'status': status,
                        'icon': icon,
                        'metrics': {
                            'course_progress': topic_course_progress,
                            'assessment_score': assessment_score,
                            'quiz_score': quiz_score,
                        }
                    })

            if all_topic_scores:
                recalculated_overall_perf = sum(all_topic_scores) / len(all_topic_scores)
            else:
                _, current_perf = _get_student_performance_snapshot(student)
                recalculated_overall_perf = current_perf

            if recalculated_overall_perf < 40:
                recalculated_risk_level = 'high'
            elif recalculated_overall_perf < 70:
                recalculated_risk_level = 'medium'
            else:
                recalculated_risk_level = 'low'

            avg_quiz_score = (total_quiz_score / quiz_count) if quiz_count > 0 else None
            weak_topics_str = ", ".join(weak_topics_list[:3]) if weak_topics_list else "None"

            with transaction.atomic():
                for scm in student_courses:
                    RiskStatus.objects.update_or_create(
                        user=student,
                        course=scm.course,
                        defaults={
                            'risk_level': recalculated_risk_level,
                            'overall_performance': recalculated_overall_perf,
                            'avg_quiz_score': avg_quiz_score,
                            'weak_topics': weak_topics_str,
                            'updated_at': timezone.now()
                        }
                    )

            unique_students[student.user_id] = {
                'student_id': student.user_id,
                'student_name': student.name,
                'overall_performance': round(recalculated_overall_perf, 2),
                'risk_level': recalculated_risk_level,
                'skill_breakdown': skill_breakdown,
            }

    students_list = sorted(unique_students.values(), key=lambda x: x['student_name'])

    context = {
        'teacher_name': user.name,
        'students': students_list,
        'students_json': json.dumps(students_list),
    }

    return render(request, 'teacher_skill_progress.html', context)

@session_login_required
def teacher_at_risk(request):
    if request.session.get('user_role') != 'teacher':
        messages.error(request, 'Only teacher accounts can create courses.')
        return redirect('login')

    if request.method == 'POST':
        teacher_user_id = request.session.get('user_id')
        is_json_request = 'application/json' in request.headers.get('Content-Type', '')

        payload = {}
        if is_json_request:
            try:
                payload = json.loads(request.body or '{}')
            except json.JSONDecodeError:
                return JsonResponse(
                    {'success': False, 'message': 'Invalid JSON payload.'},
                    status=400,
                )

        action = payload.get('action', 'create_course')

        try:
            teacher_user = Users.objects.get(user_id=teacher_user_id, role='teacher')

            if action == 'create_course':
                title = payload.get('title', '').strip()
                description = payload.get('description', '').strip()
                course_type = payload.get('course_type', 'programming')
                level = payload.get('level', 'low')
                estimated_time = payload.get('estimated_time', '4-5 hours')

                if not title:
                    return JsonResponse({'success': False, 'message': 'Course title is required.'}, status=400)

                course = Courses.objects.create(
                    title=title,
                    description=description or None,
                    created_by=teacher_user,
                    status='active',
                    course_type=course_type,
                    level=level,
                    estimated_time=estimated_time,
                )

                return JsonResponse({
                    'success': True,
                    'message': 'Course created successfully.',
                    'course_id': course.course_id,
                })

            elif action == 'add_topic':
                course_id = payload.get('course_id')
                topic_title = payload.get('title', '').strip()
                content_url = payload.get('content_url', '')
                difficulty = payload.get('difficulty', 'medium')
                sequence = payload.get('sequence', 1)

                if not course_id or not topic_title:
                    return JsonResponse({'success': False, 'message': 'Course ID and topic title required.'}, status=400)

                from modern_lms.models import Topics as TopicsCreateModel, TopicContent as TopicContentCreateModel
                topic = TopicsCreateModel.objects.create(
                    course_id=course_id,
                    title=topic_title,
                    content_url=content_url or None,
                    difficulty_level=difficulty,
                    created_by=teacher_user,
                    sequence_order=sequence,
                )

                explanation = payload.get('explanation', '')
                examples = payload.get('examples', '')
                if explanation or examples:
                    TopicContentCreateModel.objects.create(
                        topic=topic,
                        title=topic_title,
                        explanation=explanation or None,
                        examples=examples or None,
                    )

                return JsonResponse({
                    'success': True,
                    'message': 'Topic added successfully.',
                    'topic_id': topic.topic_id,
                })

            elif action == 'create_quiz':
                course_id = payload.get('course_id')
                topic_id = payload.get('topic_id')
                quiz_title = payload.get('title', 'Quiz').strip()
                total_marks = payload.get('total_marks', 100)
                questions = payload.get('questions', [])

                if not course_id or not topic_id:
                    return JsonResponse({'success': False, 'message': 'Course and topic are required.'}, status=400)
                if not isinstance(questions, list) or not questions:
                    return JsonResponse({'success': False, 'message': 'Add at least one question before creating the quiz.'}, status=400)

                from modern_lms.models import Quizzes, QuizQuestions, Topics as TopicsModel

                try:
                    topic_obj = TopicsModel.objects.select_related('course__created_by').get(topic_id=topic_id)
                except TopicsModel.DoesNotExist:
                    return JsonResponse({'success': False, 'message': 'Topic not found.'}, status=404)

                if not topic_obj.course or str(topic_obj.course_id) != str(course_id):
                    return JsonResponse({'success': False, 'message': 'Selected topic does not belong to the selected course.'}, status=400)

                if topic_obj.course.created_by_id != teacher_user.user_id:
                    return JsonResponse({'success': False, 'message': 'You can only create quizzes for topics in your own courses.'}, status=403)

                sanitized_questions = []
                calculated_total_marks = 0
                for q in questions:
                    question_text = (q.get('question_text') or '').strip()
                    correct_answer = (q.get('correct_answer') or '').strip().upper()
                    if not question_text:
                        return JsonResponse({'success': False, 'message': 'Each question must include question text.'}, status=400)
                    if correct_answer not in {'A', 'B', 'C', 'D'}:
                        return JsonResponse({'success': False, 'message': 'Each question must have a correct answer from A to D.'}, status=400)

                    marks = q.get('marks', 1)
                    try:
                        marks = int(marks)
                    except (TypeError, ValueError):
                        return JsonResponse({'success': False, 'message': 'Question marks must be numeric.'}, status=400)
                    if marks <= 0:
                        return JsonResponse({'success': False, 'message': 'Question marks must be greater than zero.'}, status=400)

                    sanitized_questions.append({
                        'question_text': question_text,
                        'question_type': q.get('question_type', 'multiple_choice'),
                        'option_a': (q.get('option_a') or '').strip(),
                        'option_b': (q.get('option_b') or '').strip(),
                        'option_c': (q.get('option_c') or '').strip(),
                        'option_d': (q.get('option_d') or '').strip(),
                        'correct_answer': correct_answer,
                        'marks': marks,
                        'difficulty': q.get('difficulty', 'medium'),
                    })
                    calculated_total_marks += marks

                with transaction.atomic():
                    quiz = Quizzes.objects.create(
                        topic_id=topic_id,
                        title=quiz_title or f'{topic_obj.title} Quiz',
                        total_marks=calculated_total_marks if sanitized_questions else total_marks,
                        created_by=teacher_user,
                    )

                    for q in sanitized_questions:
                        QuizQuestions.objects.create(
                            quiz=quiz,
                            question_text=q['question_text'],
                            question_type=q['question_type'],
                            option_a=q['option_a'],
                            option_b=q['option_b'],
                            option_c=q['option_c'],
                            option_d=q['option_d'],
                            correct_answer=q['correct_answer'],
                            marks=q['marks'],
                            difficulty=q['difficulty'],
                        )

                return JsonResponse({
                    'success': True,
                    'message': f'Quiz created and saved to the database with {len(sanitized_questions)} questions.',
                    'quiz_id': quiz.quiz_id,
                })

            elif action == 'create_assignment':
                course_id = payload.get('course_id')
                batch_name = payload.get('class_name', '').strip()
                title = payload.get('title', '').strip()
                description = payload.get('description', '')
                assignment_type = payload.get('assignment_type', 'homework')
                due_date = payload.get('due_date')
                total_marks = payload.get('total_marks', 100)

                if not course_id or not title:
                    return JsonResponse({'success': False, 'message': 'Course ID and title required.'}, status=400)

                from modern_lms.models import Assignments
                assignment = Assignments.objects.create(
                    course_id=course_id,
                    batch_name=batch_name or None,
                    title=title,
                    description=description or None,
                    assignment_type=assignment_type,
                    due_date=due_date or None,
                    total_marks=total_marks,
                    created_by=teacher_user,
                )

                return JsonResponse({
                    'success': True,
                    'message': 'Assignment created successfully.',
                    'assignment_id': assignment.assignment_id,
                })

            else:
                return JsonResponse({'success': False, 'message': 'Invalid action.'}, status=400)

        except Users.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Teacher account not found.'}, status=401)
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)}, status=500)

    teacher_courses = Courses.objects.filter(
        created_by__user_id=request.session.get('user_id')
    ).order_by('-created_at')

    teacher_topics = Topics.objects.filter(
        created_by__user_id=request.session.get('user_id')
    ).select_related('course').order_by('course_id', 'sequence_order', 'topic_id')

    from modern_lms.models import Quizzes
    teacher_quizzes = Quizzes.objects.filter(
        created_by__user_id=request.session.get('user_id')
    ).select_related('topic__course').order_by('-quiz_id')

    topics_payload = [
        {
            'topic_id': topic.topic_id,
            'course_id': topic.course_id,
            'title': topic.title,
            'sequence_order': topic.sequence_order,
        }
        for topic in teacher_topics
    ]

    from modern_lms.models import ClassMembership
    teacher_classes = ClassMembership.objects.filter(
        teacher__user_id=request.session.get('user_id')
    ).values_list('class_name', flat=True).distinct()

    context = {
        'courses': teacher_courses,
        'topics': teacher_topics,
        'topics_payload': topics_payload,
        'quizzes': teacher_quizzes,
        'classes': list(teacher_classes),
    }

    return render(request, 'teacher_course_creation.html', context)

@session_login_required
def admin_dashboard(request):
    if request.method == 'POST':
        print("DEBUG: POST request received for user creation")
        try:
            name = request.POST.get('name')
            email = request.POST.get('email')
            password = request.POST.get('password')
            role = request.POST.get('role')
            status = request.POST.get('status', 'active')

            print(f"DEBUG: Data - Name: {name}, Email: {email}, Role: {role}")

            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO public.users (name, email, password, role, status) VALUES (%s, %s, %s, %s::user_role, %s::user_status) RETURNING user_id",
                        [name, email, make_password(password), role, status]
                    )
                    user_id = cursor.fetchone()[0]
                    print(f"DEBUG: User created with ID: {user_id}")

                if role == 'student':
                    goal = request.POST.get('goal', 'General Learning')
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "INSERT INTO public.student_profile (user_id, goal) VALUES (%s, %s)",
                            [user_id, goal]
                        )
                elif role == 'teacher':
                    specialization = request.POST.get('specialization', 'Computer Science')
                    experience_years = int(request.POST.get('experience_years', 0))
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "INSERT INTO public.teacher_profile (user_id, specialization, experience_years) VALUES (%s, %s, %s)",
                            [user_id, specialization, experience_years]
                        )
                elif role == 'admin':
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "INSERT INTO public.admin_profile (user_id, permissions) VALUES (%s, %s)",
                            [user_id, json.dumps({"all": True})]
                        )

            messages.success(request, f'User {name} created successfully!')
            print(f"DEBUG: User {name} and profile created successfully")
            return redirect('admin_users')
        except Exception as e:
            print(f"DEBUG: Error creating user: {str(e)}")
            messages.error(request, f'Error creating user: {str(e)}')
            return redirect('admin_users')

    users = Users.objects.all().order_by('-created_at')

    user_list = []
    for u in users:
        last_active = "N/A"
        display_status = u.status

        if u.role == 'student':
            risk = RiskStatus.objects.filter(user=u).order_by('-updated_at').first()
            if risk and risk.risk_level in ['high', 'medium']:
                display_status = 'at-risk'

            last_session = UserSessions.objects.filter(user=u).order_by('-login_time').first()
            if last_session:
                last_active = last_session.login_time.strftime('%d %b %Y')

        user_list.append({
            'user_id': u.user_id,
            'name': u.name,
            'email': u.email,
            'role': u.role,
            'status': display_status,
            'last_active': last_active
        })

    context = {
        'users': user_list,
        'total_users': len(user_list)
    }
    return render(request, 'admin_users.html', context)

@session_login_required
def admin_platform_management(request):
    if request.method == 'POST':
        role = request.POST.get('role')
        email = request.POST.get('email')
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        if new_password != confirm_password:
            messages.error(request, 'Passwords do not match!')
            return render(request, 'forgot_password.html')

        try:
            user = Users.objects.get(email=email, role=role)
            user.password = make_password(new_password)
            user.save()
            messages.success(request, 'Password reset successfully! Please login with your new password.')
            return redirect('login')
        except Users.DoesNotExist:
            messages.error(request, 'User with this email and role not found.')
            return render(request, 'forgot_password.html')
        except Exception as e:
            messages.error(request, f'An error occurred: {str(e)}')
            return render(request, 'forgot_password.html')

    return render(request, 'forgot_password.html')
