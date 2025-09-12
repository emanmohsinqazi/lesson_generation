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
