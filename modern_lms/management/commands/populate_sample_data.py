from django.core.management.base import BaseCommand
from modern_lms.models import Users, ClassMembership, RiskStatus, Courses

class Command(BaseCommand):
    help = 'Populate sample class membership and risk status data'

    def handle(self, *args, **kwargs):
        self.stdout.write('Starting data population...')

        teachers = list(Users.objects.filter(role='teacher'))
        students = list(Users.objects.filter(role='student'))
        courses = list(Courses.objects.all())

        if not teachers or not students:
            self.stdout.write(self.style.ERROR('No teachers or students found!'))
            return

        self.stdout.write(f'Found {len(teachers)} teachers and {len(students)} students')

        ClassMembership.objects.all().delete()
        self.stdout.write('Cleared existing class memberships')

        class_definitions = [
            ("Python Fundamentals", 15),
            ("Intermediate Python", 12),
            ("Advance Python & AI", 10),
            ("Javascript Basics", 15),
            ("Advance Javascript", 10),
        ]

        student_idx = 0
        total_students = len(students)

        for class_idx, (class_name, target_count) in enumerate(class_definitions):
            teacher = teachers[class_idx % len(teachers)]
            course = courses[class_idx % len(courses)] if courses else None

            class_students = []
            for i in range(target_count):
                if student_idx < total_students:
                    class_students.append(students[student_idx])
                    student_idx += 1
                else:
                    class_students.append(students[i % total_students])

            for student in class_students:
                ClassMembership.objects.create(
                    teacher=teacher,
                    student=student,
                    course=course,
                    class_name=class_name
                )

            self.stdout.write(f"Created class '{class_name}' with {len(class_students)} students for {teacher.name}")

        self.stdout.write(f'\nTotal class memberships: {ClassMembership.objects.count()}')

        RiskStatus.objects.all().delete()
        self.stdout.write('\nCleared existing risk status data')

        all_memberships = ClassMembership.objects.select_related('student', 'course').all()

        safe_count = 0
        medium_count = 0
        high_count = 0

        for idx, membership in enumerate(all_memberships):
            percentage = idx / len(all_memberships)

            if percentage < 0.70:
                risk_level = 'low'
                avg_quiz = 75 + (idx % 20)
                attendance = 80 + (idx % 15)
                assignment_completion = True
                overall_performance = 75 + (idx % 20)
                weak_topics = 'None'
                safe_count += 1
            elif percentage < 0.90:
                risk_level = 'medium'
                avg_quiz = 55 + (idx % 15)
                attendance = 60 + (idx % 20)
                assignment_completion = idx % 2 == 0
                overall_performance = 55 + (idx % 15)
                weak_topics = ['Functions', 'OOP', 'Data Structures', 'Algorithms'][idx % 4]
                medium_count += 1
            else:
                risk_level = 'high'
                avg_quiz = 30 + (idx % 20)
                attendance = 30 + (idx % 25)
                assignment_completion = False
                overall_performance = 30 + (idx % 20)
                weak_topics = ['Recursion', 'Dynamic Programming', 'Graph Theory', 'Memory Management'][idx % 4]
                high_count += 1

            RiskStatus.objects.create(
                user=membership.student,
                course=membership.course,
                risk_level=risk_level,
                avg_quiz_score=avg_quiz,
                attendance_rate=attendance,
                assignment_completion=assignment_completion,
                weak_topics=weak_topics,
                overall_performance=overall_performance,
            )

        self.stdout.write(self.style.SUCCESS('\nRisk Status Distribution:'))
        self.stdout.write(f"✅ Safe: {safe_count} ({safe_count/len(all_memberships)*100:.1f}%)")
        self.stdout.write(f"⚠️ Medium: {medium_count} ({medium_count/len(all_memberships)*100:.1f}%)")
        self.stdout.write(f"🔴 High Risk: {high_count} ({high_count/len(all_memberships)*100:.1f}%)")
        self.stdout.write(f"\nTotal risk status records: {RiskStatus.objects.count()}")

        self.stdout.write(self.style.SUCCESS('\n✅ Sample data populated successfully!'))
