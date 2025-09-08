# from openai import OpenAI
# from app.config import settings
# from typing import Dict, List, Optional
# import logging
# import re

# # Configure logging
# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)

# class ThinkingLensGenerator:
#     """
#     Dynamic Thinking Lens generator that creates contextual Big Ideas based on lesson content.
#     """
    
#     def __init__(self):
#         self.client = OpenAI(api_key=settings.openai_api_key)
    
#     def generate_thinking_lens(
#         self, 
#         lesson_title: str, 
#         topic: str, 
#         subject: str, 
#         grade: str,
#         learning_objectives: Optional[List[str]] = None,
#         context: Optional[str] = None,
#         student_demographics: Optional[str] = None,
#         curriculum_standards: Optional[List[str]] = None
#     ) -> Dict[str, str]:
#         """
#         Generate a dynamic Thinking Lens (Big Idea) tailored to the specific lesson context.
#         """
        
#         prompt = self._build_dynamic_prompt(
#             lesson_title, topic, subject, grade, learning_objectives, 
#             context, student_demographics, curriculum_standards
#         )
        
#         try:
#             response = self.client.chat.completions.create(
#                 model="gpt-4o-mini",
#                 messages=[
#                     {
#                         "role": "system", 
#                         "content": self._get_dynamic_system_prompt()
#                     },
#                     {
#                         "role": "user", 
#                         "content": prompt
#                     }
#                 ],
#                 temperature=0.7,
#                 max_tokens=250
#             )
            
#             raw_response = response.choices[0].message.content.strip()
#             logger.info(f"Raw AI response for {lesson_title}: {raw_response[:100]}...")
            
#             result = self._parse_ai_response(raw_response)
            
#             # Validation check - ensure we have a thinking lens
#             if not result.get("thinking_lens"):
#                 logger.warning(f"No thinking lens extracted for {lesson_title}, using fallback")
#                 result["thinking_lens"] = f"Learning about {topic} develops important knowledge and skills for life."
            
#             # Ensure it's a clean string
#             thinking_lens = result["thinking_lens"]
#             if isinstance(thinking_lens, dict):
#                 logger.error(f"Thinking lens is dict instead of string: {thinking_lens}")
#                 result["thinking_lens"] = str(thinking_lens.get("thinking_lens", f"Understanding {topic} builds important life skills."))
            
#             logger.info(f"Successfully generated thinking lens for: {lesson_title}")
#             logger.info(f"Final thinking lens: {result['thinking_lens']}")
            
#             return result
            
#         except Exception as e:
#             logger.error(f"Error generating thinking lens for {lesson_title}: {str(e)}")
#             return self._generate_emergency_fallback(lesson_title, topic, subject)
    
#     def _build_dynamic_prompt(
#         self, lesson_title: str, topic: str, subject: str, grade: str,
#         learning_objectives: Optional[List[str]], context: Optional[str],
#         student_demographics: Optional[str], curriculum_standards: Optional[List[str]]
#     ) -> str:
#         """Build a completely dynamic prompt based on provided inputs."""
        
#         prompt = f"""
#         LESSON ANALYSIS & THINKING LENS CREATION

#         You are an expert educational consultant. Analyze the following lesson details and create a powerful "Thinking Lens" (Big Idea) that helps students understand the deeper, transferable meaning of their learning.

#         LESSON INFORMATION:
#         • Title: {lesson_title}
#         • Topic: {topic}
#         • Subject: {subject}
#         • Grade Level: {grade}
#         """
        
#         # Dynamically add optional information
#         if learning_objectives:
#             prompt += f"\n• Learning Objectives: {self._format_list(learning_objectives)}"
        
#         if context:
#             prompt += f"\n• Context: {context}"
            
#         if student_demographics:
#             prompt += f"\n• Student Demographics: {student_demographics}"
            
#         if curriculum_standards:
#             prompt += f"\n• Curriculum Standards: {self._format_list(curriculum_standards)}"
        
#         prompt += f"""

#         TASK: Create a Thinking Lens that meets these dynamic criteria:

#         1. ANALYSIS PHASE:
#         - What are the key concepts in "{topic}"?
#         - What makes this topic relevant to {grade} students?
#         - How does "{subject}" connect to broader human experiences?
#         - What life skills or insights does this lesson develop?

#         2. THINKING LENS REQUIREMENTS:
#         - ONE powerful sentence that captures the Big Idea
#         - Must be transferable beyond this specific lesson
#         - Should resonate with {grade}-level students
#         - Connects to real-world applications
#         - Inspires deeper thinking about the subject matter

#         3. VALIDATION CHECK:
#         Ask yourself: "Will students be able to apply this Big Idea to other situations, subjects, or life experiences?"

#         RESPONSE FORMAT:
#         Thinking Lens: [Your one-sentence Big Idea]
#         Rationale: [2-3 sentences explaining why this Big Idea works for this lesson]
#         Transfer Opportunities: [How students might apply this beyond the classroom]
#         """
        
#         return prompt
    
#     def _get_dynamic_system_prompt(self) -> str:
#         """Generate a dynamic system prompt that adapts to educational contexts."""
#         return """
#         You are an expert curriculum designer and educational philosopher specializing in creating meaningful "Thinking Lenses" (Big Ideas) for lessons.

#         Your expertise includes:
#         - Understanding how students learn and make connections across subjects
#         - Identifying universal themes that transcend specific content areas
#         - Creating age-appropriate language that inspires deeper thinking
#         - Connecting academic content to real-world applications and student experiences

#         Your goal is to help teachers move beyond factual recall to transformative understanding. Every Thinking Lens you create should help students see the "why" behind their learning and discover connections they can carry throughout their lives.

#         Always consider: What makes this learning meaningful? How does this connect to being human? What can students do with this understanding beyond the classroom?
#         """
    
#     def _parse_ai_response(self, response_text: str) -> Dict[str, str]:
#         """Dynamically parse AI response to extract structured information."""
        
#         result = {
#             "thinking_lens": "",
#             "rationale": "",
#             "transfer_opportunities": "",
#             "raw_response": response_text
#         }
        
#         # Dynamic parsing using flexible patterns
#         patterns = {
#             "thinking_lens": [
#                 r"Thinking Lens:\s*(.+?)(?:\n|Rationale:|Transfer:|$)",
#                 r"Big Idea:\s*(.+?)(?:\n|Rationale:|Transfer:|$)",
#                 r"\"(.+?)\"",  # Quoted sentences
#             ],
#             "rationale": [
#                 r"Rationale:\s*(.+?)(?:\nTransfer:|$)",
#                 r"Explanation:\s*(.+?)(?:\nTransfer:|$)",
#                 r"Why this works:\s*(.+?)(?:\nTransfer:|$)",
#             ],
#             "transfer_opportunities": [
#                 r"Transfer Opportunities:\s*(.+?)$",
#                 r"Applications:\s*(.+?)$",
#                 r"Beyond the classroom:\s*(.+?)$",
#             ]
#         }
        
#         for field, pattern_list in patterns.items():
#             for pattern in pattern_list:
#                 match = re.search(pattern, response_text, re.IGNORECASE | re.DOTALL)
#                 if match:
#                     result[field] = match.group(1).strip()
#                     break
        
#         # Fallback: Extract the first meaningful sentence if structured parsing fails
#         if not result["thinking_lens"]:
#             sentences = re.split(r'[.!?]+', response_text)
#             for sentence in sentences:
#                 if len(sentence.strip()) > 20 and not sentence.strip().lower().startswith(('here', 'the', 'this lesson')):
#                     result["thinking_lens"] = sentence.strip() + "."
#                     break
        
#         return result
    
#     def _format_list(self, items: List[str]) -> str:
#         """Dynamically format lists for prompt inclusion."""
#         if not items:
#             return ""
#         if len(items) == 1:
#             return items[0]
#         if len(items) == 2:
#             return f"{items[0]} and {items[1]}"
#         return ", ".join(items[:-1]) + f", and {items[-1]}"
    
#     def _generate_emergency_fallback(self, lesson_title: str, topic: str, subject: str) -> Dict[str, str]:
#         """Generate a contextual fallback when API fails."""
        
#         # Extract key concepts from inputs to create relevant fallback
#         key_words = self._extract_key_concepts(lesson_title, topic, subject)
        
#         fallback_templates = [
#             f"Understanding {key_words} helps us make sense of our world and make informed decisions.",
#             f"Learning about {key_words} develops critical thinking skills we can apply throughout life.",
#             f"Exploring {key_words} connects us to broader human experiences and knowledge.",
#             f"Studying {key_words} builds understanding that transfers to many life situations."
#         ]
        
#         # Select most relevant template based on subject hints
#         selected_template = fallback_templates[0]  # Default
#         if any(word in subject.lower() for word in ['history', 'social']):
#             selected_template = fallback_templates[2]
#         elif any(word in subject.lower() for word in ['math', 'science']):
#             selected_template = fallback_templates[1]
        
#         return {
#             "thinking_lens": selected_template,
#             "rationale": f"This Big Idea connects {topic} to transferable life skills and broader understanding.",
#             "transfer_opportunities": "Students can apply this thinking to future learning and decision-making.",
#             "raw_response": "Generated from fallback system due to API error."
#         }
    
#     def _extract_key_concepts(self, lesson_title: str, topic: str, subject: str) -> str:
#         """Extract key concepts from lesson inputs for contextual responses."""
        
#         # Combine and clean text
#         combined_text = f"{lesson_title} {topic} {subject}".lower()
        
#         # Remove common words and extract meaningful terms
#         stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'from', 'up', 'about', 'into', 'through', 'during', 'before', 'after', 'above', 'below', 'between', 'among', 'lesson', 'unit', 'chapter'}
        
#         words = re.findall(r'\b\w+\b', combined_text)
#         meaningful_words = [word for word in words if len(word) > 3 and word not in stop_words]
        
#         # Return most relevant concept or generic term
#         if meaningful_words:
#             return meaningful_words[0]
#         return "this content"

# # Usage example and helper functions
# def generate_thinking_lens(
#     lesson_title: str, 
#     topic: str, 
#     subject: str, 
#     grade: str,
#     return_full_data: bool = False,
#     **kwargs
# ) -> str:
#     """
#     Simplified interface for generating thinking lens.
#     Returns only the thinking lens string by default for Pydantic compatibility.
#     Set return_full_data=True to get the complete dictionary.
#     """
#     generator = ThinkingLensGenerator()
#     result = generator.generate_thinking_lens(
#         lesson_title=lesson_title,
#         topic=topic,
#         subject=subject,
#         grade=grade,
#         **kwargs
#     )
    
#     if return_full_data:
#         return result
#     else:
#         # Return only the thinking lens string for Pydantic model compatibility
#         return result.get("thinking_lens", "Learning helps us understand and apply knowledge in meaningful ways.")

# def batch_generate_thinking_lenses(lessons: List[Dict]) -> List[Dict]:
#     """
#     Generate thinking lenses for multiple lessons.
#     Each lesson dict should contain required fields plus any optional ones.
#     """
#     generator = ThinkingLensGenerator()
#     results = []
    
#     for lesson in lessons:
#         try:
#             result = generator.generate_thinking_lens(**lesson)
#             result["lesson_id"] = lesson.get("lesson_id", f"lesson_{len(results)}")
#             results.append(result)
#         except Exception as e:
#             logger.error(f"Failed to process lesson {lesson.get('lesson_title', 'Unknown')}: {str(e)}")
#             results.append({
#                 "lesson_id": lesson.get("lesson_id", f"lesson_{len(results)}"),
#                 "error": str(e),
#                 "thinking_lens": "Learning helps us understand and apply knowledge in meaningful ways."
#             })
    
#     return results
from openai import OpenAI
from app.config import settings

client = OpenAI(api_key=settings.openai_api_key)

def generate_thinking_lens(lesson_title: str, topic: str, subject: str, grade: str) -> str:
    """
    Generate a Thinking Lens (Big Idea) for a lesson.

    A Thinking Lens is a broad, transferable theme that helps students
    connect lesson content to the wider world. It goes beyond memorization
    and encourages understanding, application, and reflection.
    Thinking Lenses are used to step back and ask: “What is the bigger, transferable idea behind this lesson?” Instead of just focusing on
    facts or small details, it helps you connect the learning to a wider theme that students can carry beyond the specific lesson.
    Key Features:
      Big Idea (Overarching Understanding):
       Central concept that students should take away.
       Goes beyond one subject—it ties together multiple learning areas.
       Helps answer “Why does this matter?” or “How does this connect to the real world?”
     How Teachers Use It:
     To guide planning.
     To move lessons away from memorization and toward understanding + application.
     To help students see connections between history, society, and their own lives.


    Args:
        lesson_title (str): Title of the lesson.
        topic (str): The specific topic of the lesson.
        subject (str): Subject area (History, Science, etc.).
        grade (str): Grade level of the lesson.

    Returns:
        str: A 4-5 Bullet points "Thinking Lens" statement with examples.
    """

    prompt = f"""
    You are an expert curriculum designer.
    Create a concise 'Thinking Lens' (Big Idea) for this lesson.

    Lesson Title: {lesson_title}
    Topic: {topic}
    Subject: {subject}
    Grade: {grade}

    Requirements:
    - Response must be 4-5 bullet points.
    - Include at least 2-3 example for better student understanding.
    - Proper mention For example: "For example, ..."
    - Return proper formated answer.
    - Avoid vague or generic statements.
    - Keep it broad and transferable, not just subject facts.
    - Should connect to real-world or student life.
    - Written in clear, student-friendly language.

    Example Response:
    "Communities can adapt and show resilience during times of crisis.....
     For example, families in London during the Blitz found creative ways to
     support one another, just as communities today pull together during natural disasters...."
    """

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You create Thinking Lenses (Big Ideas) for lessons."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.6,
            max_tokens=150
        )

        thinking_lens = response.choices[0].message.content.strip()

        
        if not isinstance(thinking_lens, str):
            thinking_lens = "Learning is about finding connections between knowledge and real life."

        return thinking_lens

    except Exception as e:
        
        return (
            "People can learn and apply ideas across different situations. "
            "For example, problem-solving in math can also help with real-world challenges."
        )
