# Modern LMS

A Django-based Learning Management System with AI-powered features.

## Features
- AI-driven personalized learning roadmaps
- Advanced analytics for students, teachers, and admins
- Interactive quizzes and exams
- Assignment submission and grading system
- Role-based access (Admin, Teacher, Student)

## Tech Stack
- Backend: Django
- Database: PostgreSQL
- Frontend: Django Templates, HTML5, CSS3, JavaScript

## Setup Instructions
1. Clone the repository
2. Create and activate a virtual environment
3. Install dependencies: `pip install django psycopg2-binary python-dotenv google-genai`
4. Create a `.env` file in the root directory for environment variables
5. Apply migrations: `python manage.py migrate`
6. Run the server: `python manage.py runserver`

## Project Structure
- `lms/`: Project configuration (settings, urls, etc.)
- `modern_lms/`: Main application with models, views, and templates
- `manage.py`: Django management script
