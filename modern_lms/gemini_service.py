# Gemini AI service for generating student roadmaps
from google import genai
from django.conf import settings
from .models import Courses, Goals, AIRecommendations, Users, StudentGoals
import json
import logging
import re

logger = logging.getLogger(__name__)

client = genai.Client(api_key=settings.GEMINI_API_KEY)

def _extract_json_array_text(raw_text):

    if not raw_text:
        return ""

    text = raw_text.strip()
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]

    if text.endswith("```"):
        text = text[:-3]

    text = text.strip()

    json_match = re.search(r"\[\s*\{.*\}\s*\]", text, re.DOTALL)
    if json_match:
        return json_match.group(0).strip()
    return text

def generate_student_roadmap(user_id, goal_name):


    if not settings.GEMINI_API_KEY:
        logger.error("Gemini API Key not configured.")
        return False

    try:
        user = Users.objects.get(user_id=user_id)
        
        goal_obj, _ = Goals.objects.get_or_create(name=goal_name)


        available_courses = Courses.objects.filter(status='active').values(

            'course_id', 'title', 'description', 'level', 'category'
        )
        
        courses_list = list(available_courses)
        
        prompt = f"""

Student Goal:
{goal_name}


Student User ID:
{user.user_id}

Available Courses:
{json.dumps(courses_list, indent=2)}

TASK:
Select best courses.

Return ONLY JSON array.

FORMAT:
[
  {{
    "course_id": 1,
    "priority": 1
  }}
]
"""

        response = client.models.generate_content(

            model="gemini-2.5-flash",
            contents=prompt
        )
        
        print(response.text)

        
        roadmap_json_text = _extract_json_array_text(response.text)

        if not roadmap_json_text:
            logger.error("Gemini returned empty roadmap JSON.")
            return False

        try:
            roadmap_data = json.loads(roadmap_json_text)
            if not isinstance(roadmap_data, list):
                logger.error("Gemini response is not a JSON array.")
                return False
            formatted_roadmap = json.dumps(roadmap_data, indent=2)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini roadmap JSON: {e}")
            return False

        try:

            from .models import StudentGoals
            StudentGoals.objects.update_or_create(
                user=user,
                defaults={'goal': goal_obj}
            )
            
            AIRecommendations.objects.update_or_create(
                user=user,
                course=None,
                defaults={
                    'goal': goal_obj,
                    'roadmap': formatted_roadmap,
                    'priority': 1,
                    'status': 'active',
                    'is_active': True
                }
            )
            
            return True
        except Exception as e:
            logger.error(f"Error storing AI recommendations: {e}")
            return False

    except Exception as e:
        logger.error(f"Error in generate_student_roadmap: {e}")
        return False
