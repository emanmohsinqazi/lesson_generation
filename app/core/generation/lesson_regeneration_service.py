from typing import Dict, Any, List
from datetime import datetime
from app.models.responses import LessonResponse
from app.services.storage_service import storage_service
from app.core.generation.transformer import transform_llm_output_to_lesson_response
from app.core.generation.thinking_lens_generator import generate_thinking_lens
from app.core.generation.key_learning import generate_badge_objectives
from app.core.generation.lesson_regeneration import (
    get_lesson_with_steps,
    get_steps_data,
    extract_lesson_parameters,
    regenerate_lesson_with_same_params,
    prepare_pd_resources,
    process_keywords,
    replace_lesson_steps,
    get_lesson_attr
)
from app.utils.logging import get_logger

logger = get_logger(__name__)


async def regenerate_existing_lesson(lesson_id: str, current_user: str) -> LessonResponse:
    """
    Main function to regenerate an existing lesson with the same parameters.
    
    Args:
        lesson_id: ID of the lesson to regenerate
        current_user: Current user ID
        
    Returns:
        Newly generated lesson response
        
    Raises:
        Exception: If lesson not found, permission denied, or regeneration fails
    """

    logger.info(f"Starting lesson regeneration for lesson_id: {lesson_id}")
    
    existing_lesson = await get_lesson_with_steps(lesson_id)
    if not existing_lesson:
        raise Exception("Lesson not found")
    
   
    lesson_user_id = get_lesson_attr(existing_lesson, 'user_id')
    if str(lesson_user_id) != str(current_user):
        raise Exception("You don't have permission to regenerate this lesson")
    
    
    steps_data = await get_steps_data(existing_lesson, lesson_id)
    if not steps_data:
        logger.error("No steps found in original lesson - cannot regenerate")
        raise Exception("Original lesson has no steps to regenerate from. The lesson may be corrupted or incomplete.")
    
    
    params = extract_lesson_parameters(existing_lesson, steps_data)
    logger.info(f"Regenerating lesson with parameters: topic={params['topic']}, "
               f"grade={params['grade']}, step_count={params['step_count']}, "
               f"difficulty={params['difficulty']}, blocks={params['preferred_blocks']}")
    
   
    new_lesson_data = await regenerate_lesson_with_same_params(
        topic=params['topic'],
        subject=params['subject'],
        grade=params['grade'],
        curriculum=params['curriculum'],
        step_count=params['step_count'],
        difficulty=params['difficulty'],
        available_time_minutes=params['available_time_minutes'],
        preferred_blocks=params['preferred_blocks'],
        program=params['program'],
        learning_objective=params['learning_objective'],
        existing_lesson=existing_lesson
    )
    
    
    new_generation_count = params['lesson_generation_count'] + 1
    updated_lesson_data = await update_lesson_with_new_data(
        lesson_id=lesson_id,
        user_id=current_user,
        new_lesson_data=new_lesson_data,
        generation_count=new_generation_count,
        original_lesson=existing_lesson,
        current_user=current_user
    )
    
    logger.info(f"Successfully regenerated lesson {lesson_id} (generation #{new_generation_count})")
    return updated_lesson_data


async def extract_keywords_from_content(lesson_data: Dict[str, Any], original_lesson: Any) -> List[str]:
    """
    Extract keywords from lesson content when they're missing.
    
    Args:
        lesson_data: New lesson data containing steps and content
        original_lesson: Original lesson for reference
        
    Returns:
        List of extracted keywords
    """
    keywords = []
    
    
    topic = get_lesson_attr(original_lesson, 'topic', '')
    if topic:
        keywords.append(topic)
    
    
    lesson_plan = lesson_data.get("lesson_plan", []) if isinstance(lesson_data, dict) else lesson_data
    
    for step_data in lesson_plan:
        
        title = step_data.get("title", "")
        description = step_data.get("description", "")
        step_definition = step_data.get("step_definition", "")
        
        
        if title:
            
            title_words = [word.strip().lower() for word in title.replace(",", " ").split() 
                          if len(word.strip()) > 3 and word.strip().lower() not in 
                          ['the', 'and', 'or', 'but', 'for', 'with', 'from', 'into', 'this', 'that', 'will', 'can', 'how']]
            keywords.extend(title_words)
    
    
    subject = get_lesson_attr(original_lesson, 'subject', '')
    if subject and subject.lower() not in [kw.lower() for kw in keywords]:
        keywords.append(subject)
    
   
    unique_keywords = []
    seen = set()
    for keyword in keywords:
        keyword_lower = keyword.lower().strip()
        if keyword_lower not in seen and len(keyword_lower) > 2:
            unique_keywords.append(keyword)
            seen.add(keyword_lower)
    
    
    return unique_keywords[:6]


async def update_lesson_with_new_data(
    lesson_id: str,
    user_id: str,
    new_lesson_data: Dict[str, Any],
    generation_count: int,
    original_lesson: Any,
    current_user: str
) -> LessonResponse:
    """
    Update the existing lesson with new generated data while preserving metadata.
    
    Args:
        lesson_id: ID of lesson to update
        user_id: User ID
        new_lesson_data: New lesson data from generation
        generation_count: New generation count
        original_lesson: Original lesson object/dict
        current_user: Current user ID
        
    Returns:
        Updated lesson response
    """
    try:
        
        request_meta = {
            "topic": get_lesson_attr(original_lesson, 'topic'),
            "grade": get_lesson_attr(original_lesson, 'grade'),
            "subject": get_lesson_attr(original_lesson, 'subject'),
            "curriculum": get_lesson_attr(original_lesson, 'curriculum'),
            "program": get_lesson_attr(original_lesson, 'program'),
            "learning_objective": get_lesson_attr(original_lesson, 'learning_objective'),
            "lesson_no": get_lesson_attr(original_lesson, 'lesson_no', 1)
        }
        
        
        try:
            if hasattr(original_lesson, 'steps') and original_lesson.steps:
                steps_data = original_lesson.steps
                if hasattr(steps_data[0], 'difficulty'):
                   
                    total_difficulty = sum(step.difficulty for step in steps_data)
                else:
                    
                    total_difficulty = sum(step.get('difficulty', 0.5) for step in steps_data)
                request_meta["difficulty"] = total_difficulty / len(steps_data) if len(steps_data) > 0 else 0.5
            else:
                request_meta["difficulty"] = 0.5
        except Exception as e:
            logger.warning(f"Error calculating difficulty for request_meta: {str(e)}")
            request_meta["difficulty"] = 0.5
        
        
        original_title = get_lesson_attr(original_lesson, 'lesson_title', f'Lesson on {request_meta["topic"]}')
        if "lesson_title" not in new_lesson_data:
            new_lesson_data["lesson_title"] = original_title
        else:
            
            new_lesson_data["lesson_title"] = original_title
        
        transformed_lesson = transform_llm_output_to_lesson_response(
            new_lesson_data, 
            request_meta
        )
        
        
        if not transformed_lesson.get("keywords"):
            logger.info("No keywords found in generated lesson, extracting from content...")
            extracted_keywords = await extract_keywords_from_content(new_lesson_data, original_lesson)
            transformed_lesson["keywords"] = [{"word": keyword} for keyword in extracted_keywords]
            logger.info(f"Extracted {len(extracted_keywords)} keywords: {extracted_keywords}")
        
        
        learning_obj = get_lesson_attr(original_lesson, 'learning_objective')
        topic = get_lesson_attr(original_lesson, 'topic')
        subject = get_lesson_attr(original_lesson, 'subject')
        
        pd_resources_obj = await prepare_pd_resources(learning_obj, topic, subject)
        
       
        keywords_list = await process_keywords(transformed_lesson.get("keywords", []))
        
        
        update_data = {
            "lesson_generation_count": generation_count,
            "pd_resources": pd_resources_obj,
            "keywords": keywords_list,
            "updated_at": datetime.utcnow().isoformat()
            #
        }
        
    
        success = await storage_service.update_lesson(lesson_id, str(current_user), update_data)
        
        if not success:
            raise Exception("Failed to update lesson in database")
        
        
        await replace_lesson_steps(lesson_id, new_lesson_data)
        
        
        thinking_lens = generate_thinking_lens(
            lesson_title=original_title,
            topic=topic,
            subject=request_meta["subject"],
            grade=request_meta["grade"]
        )
        badge_objectives = generate_badge_objectives(
            topic=request_meta["topic"],
            subject=request_meta["subject"],
            grade=request_meta["grade"]
        )
        
        
        response = LessonResponse(
            lesson_id=lesson_id,
            user_id=str(get_lesson_attr(original_lesson, 'user_id')),
            organization_id=get_lesson_attr(original_lesson, 'organization_id'),
            available_time_minutes=get_lesson_attr(original_lesson, 'available_time_minutes', 60),
            lesson_generation_count=generation_count,
            topic=request_meta["topic"],
            subject=request_meta["subject"],
            grade=request_meta["grade"],
            curriculum=request_meta["curriculum"],
            difficulty=request_meta["difficulty"],
            blocks=transformed_lesson["blocks"],
            metadata=transformed_lesson["metadata"],
            program=request_meta["program"],
            learning_objective=request_meta["learning_objective"],
            lesson_title=original_title, 
            lesson_no=request_meta["lesson_no"],
            pd_resources=pd_resources_obj,
            steps=transformed_lesson.get("steps", []),
            keywords=keywords_list,
            generated_at=datetime.utcnow().isoformat(),
            scaffolds=transformed_lesson.get("scaffolds", []),
            scaffold_resources=transformed_lesson.get("scaffold_resources", []),
            badge_objectives=badge_objectives,
            thinking_lens=thinking_lens
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Error updating lesson data: {str(e)}")
        raise


async def get_lesson_regeneration_info(lesson_id: str, current_user: str) -> Dict[str, Any]:
    """
    Get information about a lesson that would be useful for regeneration.
    
    Args:
        lesson_id: ID of lesson to get info for
        current_user: Current user ID
        
    Returns:
        Dictionary containing lesson regeneration info
        
    Raises:
        Exception: If lesson not found or permission denied
    """
    existing_lesson = await storage_service.get_lesson(lesson_id)
    if not existing_lesson:
        raise Exception("Lesson not found")
    
    lesson_user_id = get_lesson_attr(existing_lesson, 'user_id')
    if str(lesson_user_id) != str(current_user):
        raise Exception("You don't have permission to view this lesson")
    steps_data = await get_steps_data(existing_lesson, lesson_id)
    from app.core.generation.lesson_regeneration import calculate_lesson_parameters, format_current_steps
    parameters = calculate_lesson_parameters(existing_lesson, steps_data)
    current_steps = format_current_steps(steps_data)
    
    return {
        "lesson_id": lesson_id,
        "current_generation": get_lesson_attr(existing_lesson, 'lesson_generation_count', 0),
        "parameters": parameters,
        "current_steps": current_steps
    }