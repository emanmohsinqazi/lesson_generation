# import os
# import boto3
# from openai import OpenAI
# from app.config import settings

# client = OpenAI(api_key=settings.openai_api_key)

# S3_BUCKET = "structured-learning"
# S3_PREFIX = "learning-objective-2"
# BADGES = [
#     "Learning Together.png",
#     "Communicating Clearly.png",
#     "Thinking it Through.png",
#     "Reflecting on my learning.png",
#     "Being Creative.png",
#     "Making Connections.png",
#     "Staying Engaged.png",
#     "Building Resilience.png",
#     "Making Connections.png"
# ]

# s3_client = boto3.client("s3")
# def generate_badge_objectives(topic: str, subject: str, grade: str) -> list[dict]:
#     """
#     Generates two short learning objective lines for each skill badge + image URL.
#     Each badge has a distinct learning behaviour and example provided to guide consistency.
#     """
#     results = []

#     for badge in BADGES:
#         s3_url = f"https://{S3_BUCKET}.s3.amazonaws.com/{S3_PREFIX}/{badge}"

#         prompt = f"""
        # You are a teacher support assistant generating **student-friendly learning objectives**.  
        # The lesson is on topic: "{topic}" for subject: "{subject}", grade: {grade}.  

        # Students earn **skill badges** when they demonstrate key behaviours.  
        # For each badge, you must generate **exactly two short objective lines**:  
        # - One line should directly connect to the **lesson topic**.  
        # - The second line should show how students demonstrate the **badge skill/behaviour** in class.  
        # Keep language simple, positive, and classroom-appropriate.  

        # ### Badge and Expected Behaviour Examples  

        # 1. **Learning Together**  
        #    - Behaviour: Working in groups, sharing knowledge, supporting peers.  
        #    - Example:  
        #      - "Shared Roman facts with group members"  
        #      - "Listened to peers’ ideas and built on them"  

        # 2. **Communicating Clearly**  
        #    - Behaviour: Explaining ideas, using correct vocabulary, speaking and listening well.  
        #    - Example:  
        #      - "Described Roman inventions using full sentences"  
        #      - "Explained ideas clearly to classmates"  

        # 3. **Thinking it Through**  
        #    - Behaviour: Problem-solving, analysing information, making decisions.  
        #    - Example:  
        #      - "Considered why Romans built straight roads"  
        #      - "Thought carefully about evidence before answering"  

        # 4. **Reflecting on My Learning**  
        #    - Behaviour: Self-assessment, evaluating progress, recognising mistakes.  
        #    - Example:  
        #      - "Talked about what was learned about Roman culture"  
        #      - "Identified something to improve for next time"  

        # 5. **Being Creative**  
        #    - Behaviour: Generating ideas, making connections, producing original work.  
        #    - Example:  
        #      - "Designed a Roman mosaic with unique patterns"  
        #      - "Suggested imaginative ways to show Roman life"  

        # 6. **Making Connections**  
        #    - Behaviour: Linking past knowledge, applying learning to new contexts.  
        #    - Example:  
        #      - "Compared Roman roads to modern highways"  
        #      - "Connected Roman laws to today’s rules"  

        # 7. **Staying Engaged**  
        #    - Behaviour: Staying focused, showing curiosity, active participation.  
        #    - Example:  
        #      - "Stayed focused during the Roman artefacts activity"  
        #      - "Asked thoughtful questions about Roman history"  

        # 8. **Building Resilience**  
        #    - Behaviour: Perseverance, overcoming difficulty, keeping a positive attitude.  
        #    - Example:  
        #      - "Kept trying to read a tricky Roman text"  
        #      - "Didn’t give up when Roman maths problems were hard"  

        # 9. **Collaboration**  
        #    - Behaviour: Teamwork, contributing ideas, respecting roles.  
        #    - Example:  
        #      - "Worked as part of a group on a Roman project"  
        #      - "Helped teammates complete their Roman presentation"  

        # ---
        # Now generate two short lines for the badge: "{badge.replace('.png', '')}".
        # Output only the two lines, no numbering, no extra commentary.
        # """

#         try:
#             response = client.chat.completions.create(
#                 model="gpt-4.1-mini",
#                 messages=[
#                     {"role": "system", "content": "You are a concise classroom learning objective generator."},
#                     {"role": "user", "content": prompt}
#                 ],
#                 temperature=0.5,
#                 max_tokens=80
#             )
#             content = response.choices[0].message.content.strip().split("\n")
#             objectives = [line.strip(" -•☐") for line in content if line.strip()][:2]

#             results.append({
#                 "badge": badge.replace(".png", ""),
#                 "image_url": s3_url,
#                 "objectives": objectives
#             })

#         except Exception as e:
#             results.append({
#                 "badge": badge.replace(".png", ""),
#                 "image_url": s3_url,
#                 "objectives": [f"Error generating objective: {e}", ""]
#             })

#     return results
import os
import boto3
from openai import OpenAI
from app.config import settings
client = OpenAI(api_key=settings.openai_api_key)

S3_BUCKET = "structured-learning"
S3_PREFIX = "learning-objective-2"
BADGES = [
    "Learning Together.png",
    "Communicating Clearly.png",
    "Thinking it Through.png",
    "Reflecting on my learning.png",
    "Being Creative.png",
    "Making Connections.png",
    "Staying Engaged.png",
    "Building Resilience.png",
    "Making Connections.png"
]

s3_client = boto3.client("s3")


def generate_badge_objectives(topic: str, subject: str, grade: str) -> list[dict]:
    """
    Generates two short learning objective lines for each skill badge + image URL.
    Each badge has a distinct learning behaviour and example provided to guide consistency.
    """
    results = []

    for badge in BADGES:
        s3_url = f"https://{S3_BUCKET}.s3.amazonaws.com/{S3_PREFIX}/{badge}"

        prompt = f"""
        You are a teacher support assistant generating **student-friendly learning objectives**.  
        The lesson is on topic: "{topic}" for subject: "{subject}", grade: {grade}.  

        Students earn **skill badges** when they demonstrate key behaviours.  
        For each badge, you must generate **exactly two short objective lines**:  
        - One line should directly connect to the **lesson topic**.  
        - The second line should show how students demonstrate the **badge skill/behaviour** in class.  
        Keep language simple, positive, and classroom-appropriate.  

        ### Badge and Expected Behaviour Examples  

        1. **Learning Together**  
           - Behaviour: Working in groups, sharing knowledge, supporting peers.  
           - Example:  
             - "Shared Roman facts with group members"  
             - "Listened to peers’ ideas and built on them"  

        2. **Communicating Clearly**  
           - Behaviour: Explaining ideas, using correct vocabulary, speaking and listening well.  
           - Example:  
             - "Described Roman inventions using full sentences"  
             - "Explained ideas clearly to classmates"  

        3. **Thinking it Through**  
           - Behaviour: Problem-solving, analysing information, making decisions.  
           - Example:  
             - "Considered why Romans built straight roads"  
             - "Thought carefully about evidence before answering"  

        4. **Reflecting on My Learning**  
           - Behaviour: Self-assessment, evaluating progress, recognising mistakes.  
           - Example:  
             - "Talked about what was learned about Roman culture"  
             - "Identified something to improve for next time"  

        5. **Being Creative**  
           - Behaviour: Generating ideas, making connections, producing original work.  
           - Example:  
             - "Designed a Roman mosaic with unique patterns"  
             - "Suggested imaginative ways to show Roman life"  

        6. **Making Connections**  
           - Behaviour: Linking past knowledge, applying learning to new contexts.  
           - Example:  
             - "Compared Roman roads to modern highways"  
             - "Connected Roman laws to today’s rules"  

        7. **Staying Engaged**  
           - Behaviour: Staying focused, showing curiosity, active participation.  
           - Example:  
             - "Stayed focused during the Roman artefacts activity"  
             - "Asked thoughtful questions about Roman history"  

        8. **Building Resilience**  
           - Behaviour: Perseverance, overcoming difficulty, keeping a positive attitude.  
           - Example:  
             - "Kept trying to read a tricky Roman text"  
             - "Didn’t give up when Roman maths problems were hard"  

        9. **Collaboration**  
           - Behaviour: Teamwork, contributing ideas, respecting roles.  
           - Example:  
             - "Worked as part of a group on a Roman project"  
             - "Helped teammates complete their Roman presentation"  

        ---
        Now generate two short lines for the badge: "{badge.replace('.png', '')}".
        Output only the two lines, no numbering, no extra commentary.
        """

        try:
            response = client.chat.completions.create(
                model="gpt-4.1-mini",
                messages=[
                    {"role": "system", "content": "You are a concise classroom learning objective generator."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.5,
                max_tokens=80
            )
            content = response.choices[0].message.content.strip().split("\n")
            objectives = [line.strip(" -•☐") for line in content if line.strip()][:2]

            results.append({
                "badge": badge.replace(".png", ""),
                "image_url": s3_url,
                "objectives": objectives
            })

        except Exception as e:
            results.append({
                "badge": badge.replace(".png", ""),
                "image_url": s3_url,
                "objectives": [f"Error generating objective: {e}", ""]
            })

    return results


# if __name__ == "__main__":
#     topic = "Sultan Shah"
#     subject = "History"
#     grade = "5"

#     print("Generating badge objectives for standalone test...\n")
#     objectives = generate_badge_objectives(topic, subject, grade)

#     for obj in objectives:
#         print(f"Badge: {obj['badge']}")
#         print(f"Image URL: {obj['image_url']}")
#         for line in obj['objectives']:
#             print(f"  - {line}")
#         print()
