import json
import logging
from datetime import datetime
import random
from uuid import uuid4
import asyncio
import time
from functools import wraps, lru_cache
from typing import Dict, List, Any, Optional
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict

from app.core.generation.first_call import generate_initial_lesson
from app.core.generation.enrich_steps import enrich_steps
from app.core.generation.build_enhanced_lecture import enhance_lesson_with_teacher_instructions
from app.core.generation.get_resources_url import get_skill_card_url
from app.models.lesson import PDResources
from app.core.generation.key_learning import generate_badge_objectives

logger = logging.getLogger(__name__)


# ============================================================================
# API CALL TRACKING
# ============================================================================
class APICallTracker:
    """Track all API calls and their timings"""
    
    def __init__(self):
        self.reset()
    
    def reset(self):
        self.calls = defaultdict(list)
        self.total_calls = 0
        self.total_time = 0
        self.start_time = time.time()
    
    def record(self, api_name: str, duration: float, details: str = ""):
        self.calls[api_name].append({
            "duration": duration,
            "details": details,
            "timestamp": time.time() - self.start_time
        })
        self.total_calls += 1
        self.total_time += duration
    
    def get_summary(self) -> dict:
        summary = {
            "total_calls": self.total_calls,
            "total_api_time": round(self.total_time, 2),
            "by_api": {}
        }
        
        for api_name, calls in self.calls.items():
            count = len(calls)
            total_time = sum(c["duration"] for c in calls)
            avg_time = total_time / count if count > 0 else 0
            
            summary["by_api"][api_name] = {
                "count": count,
                "total_time": round(total_time, 2),
                "avg_time": round(avg_time, 2),
                "percentage": round((total_time / self.total_time * 100) if self.total_time > 0 else 0, 1)
            }
        
        return summary
    
    def print_summary(self):
        summary = self.get_summary()
        
        print("\n" + "=" * 80)
        print("📞 API CALL ANALYSIS")
        print("=" * 80)
        print(f"Total API Calls: {summary['total_calls']}")
        print(f"Total API Time: {summary['total_api_time']}s")
        print("\nBreakdown by API:")
        print("-" * 80)
        
        # Sort by total time (highest first)
        sorted_apis = sorted(
            summary["by_api"].items(),
            key=lambda x: x[1]["total_time"],
            reverse=True
        )
        
        for api_name, stats in sorted_apis:
            print(f"\n{api_name}:")
            print(f"  Calls: {stats['count']}")
            print(f"  Total Time: {stats['total_time']}s ({stats['percentage']}%)")
            print(f"  Avg Time: {stats['avg_time']}s")
        
        print("\n" + "=" * 80)


# Global tracker instance
api_tracker = APICallTracker()


# ============================================================================
# PERFORMANCE MONITORING DECORATOR WITH API TRACKING
# ============================================================================
def measure_time(func_name: str = None, is_api_call: bool = False):
    """Decorator to measure function execution time and track API calls"""
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            name = func_name or func.__name__
            start = time.time()
            try:
                result = await func(*args, **kwargs)
                elapsed = time.time() - start
                
                if is_api_call:
                    api_tracker.record(name, elapsed)
                    logger.info(f"🔌 API: {name} took {elapsed:.2f}s")
                else:
                    logger.info(f"⏱️  {name} took {elapsed:.2f}s")
                
                return result
            except Exception as e:
                elapsed = time.time() - start
                logger.error(f"❌ {name} failed after {elapsed:.2f}s: {e}")
                raise
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            name = func_name or func.__name__
            start = time.time()
            try:
                result = func(*args, **kwargs)
                elapsed = time.time() - start
                
                if is_api_call:
                    api_tracker.record(name, elapsed)
                    logger.info(f"🔌 API: {name} took {elapsed:.2f}s")
                else:
                    logger.info(f"⏱️  {name} took {elapsed:.2f}s")
                
                return result
            except Exception as e:
                elapsed = time.time() - start
                logger.error(f"❌ {name} failed after {elapsed:.2f}s: {e}")
                raise
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    return decorator


# ============================================================================
# CACHED HELPER FUNCTIONS
# ============================================================================
@lru_cache(maxsize=256)
def get_cached_skill_card_url(color: str, skill_name: str) -> str:
    """Cached version of skill card URL lookup"""
    return get_skill_card_url(color, skill_name)


def _as_string_list(maybe_list):
    """Optimized string list conversion"""
    if maybe_list is None:
        return []
    if isinstance(maybe_list, list):
        return [
            str(item.get("text", item)) if isinstance(item, dict) else str(item)
            for item in maybe_list
        ]
    return [str(maybe_list)]


def _as_single_sentence(maybe_list_or_str) -> str:
    """Optimized single sentence conversion"""
    if isinstance(maybe_list_or_str, list):
        parts = [
            str(item.get("text", item)).strip() if isinstance(item, dict) else str(item).strip()
            for item in maybe_list_or_str
        ]
        return " ".join(filter(None, parts))
    return str(maybe_list_or_str).strip()


def _get_supporting_questions(step: dict) -> list:
    """Extract supporting questions with fallback"""
    questions = step.get("supporting_questions", [])
    
    if isinstance(questions, list) and questions:
        return questions
    
    single_question = step.get("supporting_question")
    if single_question:
        return [single_question] if isinstance(single_question, str) else single_question
    
    return ["Why is this step important?"]


# ============================================================================
# PARALLEL STEP PROCESSING
# ============================================================================
def _process_single_step(
    i: int,
    raw_step: Any,
    step_difficulties: List[float],
    all_keywords: set
) -> Optional[tuple]:
    """Process a single step efficiently"""
    
    if isinstance(raw_step, str):
        step = {
            "title": raw_step,
            "description": "",
            "step_definition": raw_step,
            "step_objective": f"Complete step {i} learning objectives",
            "skill": "General",
            "color": "Green",
            "time_allocated_minutes": 5,
            "teacher_instructions": [],
            "keywords": [],
            "supporting_questions": ["Why is this step important?"]
        }
    elif isinstance(raw_step, dict):
        step = raw_step
    else:
        logger.warning(f"Unexpected step type: {type(raw_step)} — skipping")
        return None
    
    # Extract data with defaults
    skill_name = step.get("skill", "Unknown Skill")
    color = step.get("color", "Green")
    icon_url = get_cached_skill_card_url(color, skill_name)  # Use cached version
    time_minutes = step.get("time_allocated_minutes") or 5
    difficulty = step_difficulties[i - 1] if i - 1 < len(step_difficulties) else round(random.uniform(0.3, 0.9), 2)
    
    # Optimized string processing
    step_definition_str = _as_single_sentence(step.get("step_definition", ""))
    teacher_instructions_list = _as_string_list(step.get("teacher_instructions"))
    step_objective = step.get("step_objective", f"Complete step {i} learning objectives")
    supporting_questions_list = _get_supporting_questions(step)
    
    # Process keywords efficiently
    step_keywords = []
    for kw in step.get("keywords", []):
        word = kw.get("word") if isinstance(kw, dict) else kw
        if word:
            all_keywords.add(word)
            step_keywords.append(word)
    
    # Shared skill data
    skill_data = {
        "name": skill_name,
        "color": color,
        "icon_url": icon_url,
        "category": step.get("category", "General"),
    }
    
    # Build payloads
    block_payload = {
        "id": f"step_{i}",
        "type": step.get("block_type", "SayIt"),
        "title": step.get("title", f"Step {i}"),
        "description": step.get("description", ""),
        "step_definition": step_definition_str,
        "step_objective": step_objective,
        "skill": skill_data,
        "supporting_questions": supporting_questions_list,
        "complexity_level": step.get("complexity_level", "Getting Started"),
        "complexity_level_description": step.get("complexity_level_description", ""),
        "teacher_instructions": teacher_instructions_list,
        "time_allocated_minutes": time_minutes,
        "time_rationale": step.get("time_rationale", ""),
        "media": step.get("media", []),
        "difficulty": difficulty,
        "step_no": i,
        "keywords": step_keywords,
    }
    
    step_payload = {
        "title": step.get("title", f"Step {i}"),
        "description": step.get("description", ""),
        "step_definition": step_definition_str,
        "step_objective": step_objective,
        "step_id": str(uuid4()),
        "difficulty": difficulty,
        "type": step.get("block_type", "SayIt"),
        "complexity_level": step.get("complexity_level", "Getting Started"),
        "complexity_level_description": step.get("complexity_level_description", ""),
        "teacher_instructions": teacher_instructions_list,
        "time_allocated_minutes": time_minutes,
        "time_rationale": step.get("time_rationale", ""),
        "skills": [skill_data],
        "skill_metadata": [{
            "supporting_questions": supporting_questions_list,
            "media": step.get("media", []),
        }],
        "keywords": step_keywords,
    }
    
    return (block_payload, step_payload, time_minutes, skill_name)


# ============================================================================
# OPTIMIZED TRANSFORMATION FUNCTION
# ============================================================================
@measure_time("transform_llm_output")
def transform_llm_output_to_lesson_response(
    llm_output: dict,
    request: dict,
    badge_objectives: Optional[dict] = None
) -> dict:
    """Ultra-fast transformation with minimal overhead"""
    
    lesson_plan = llm_output.get("lesson_plan", [])
    step_difficulties = request.get("step_difficulties") or [
        round(random.uniform(0.3, 0.9), 2) for _ in lesson_plan
    ]
    
    lesson_title = llm_output.get("lesson_title") or f"Lesson on {request.get('topic', 'Untitled Topic')}"
    lesson_no = request.get("lesson_no", 1)
    
    # Shared collections
    all_keywords = set()
    blocks = []
    steps = []
    total_estimated_time = 0
    skills_used_set = set()
    
    # Process all steps
    for i, raw_step in enumerate(lesson_plan, start=1):
        result = _process_single_step(i, raw_step, step_difficulties, all_keywords)
        if result:
            block_payload, step_payload, time_minutes, skill_name = result
            blocks.append(block_payload)
            steps.append(step_payload)
            total_estimated_time += time_minutes
            if skill_name:
                skills_used_set.add(skill_name)
    
    # Build PD Resources
    lesson_pd_resources = PDResources(
        pd_resource_pdf_url=llm_output.get("pd_resource_pdf_url"),
        pd_resource_pdf_score=llm_output.get("pd_resource_pdf_score"),
        pd_resource_pdf_file_name=llm_output.get("pd_resource_pdf_file_name"),
        pd_resource_pdf_description=llm_output.get("pd_resource_pdf_description"),
        pd_resource_img_url=llm_output.get("pd_resource_img_url"),
        pd_resource_img_score=llm_output.get("pd_resource_img_score"),
        pd_resource_img_file_name=llm_output.get("pd_resource_img_file_name"),
        pd_resource_img_description=llm_output.get("pd_resource_img_description"),
    )
    
    # Build response
    response = {
        "topic": request.get("topic", "Unknown Topic"),
        "grade": request.get("grade", "Unknown Grade"),
        "subject": request.get("subject", "Unknown Subject"),
        "curriculum": request.get("curriculum", "Unknown Curriculum"),
        "blocks": blocks,
        "metadata": {
            "skills_used": list(skills_used_set),
            "cognitive_progression": llm_output.get("lesson_metadata", {}).get("cognitive_progression", []),
            "estimated_duration": f"{total_estimated_time} minutes",
            "difficulty_level": llm_output.get("lesson_metadata", {}).get("difficulty_assessment", "Unknown"),
            "scaffolding_summary": None,
            "time_breakdown": None,
            "adaptations_made": None,
        },
        "generated_at": datetime.utcnow().isoformat(),
        "scaffolds": [],
        "scaffold_resources": [],
        "steps": steps,
        "lesson_title": lesson_title,
        "lesson_no": lesson_no,
        "keywords": list(all_keywords),
        "pd_resources": lesson_pd_resources.dict(),
        "badge_objectives": badge_objectives or {},
    }
    
    # Optional fields
    if "program" in request:
        response["program"] = request["program"]
    if "learning_objective" in request:
        response["learning_objective"] = request["learning_objective"]
    
    logger.info(f"✅ Transformed lesson: {len(blocks)} steps, {len(all_keywords)} keywords")
    return response


# ============================================================================
# ULTRA-FAST ASYNC PIPELINE
# ============================================================================
@measure_time("generate_lesson_pipeline")
async def generate_lesson_pipeline_async(request_meta: dict) -> dict:
    """
    Maximum speed pipeline with parallel execution of all independent operations
    """
    
    api_tracker.reset()
    pipeline_start = time.time()
    
    # Step 1: Generate initial lesson (API call)
    logger.info("🚀 Starting lesson generation pipeline...")
    lesson_start = time.time()
    lesson_data = await asyncio.to_thread(generate_initial_lesson)
    lesson_time = time.time() - lesson_start
    api_tracker.record("generate_initial_lesson", lesson_time, "Main lesson structure")
    logger.info(f"✅ Initial lesson generated in {lesson_time:.2f}s")
    
    # Step 2: Prepare data for parallel execution
    skill_color_list = [
        {"step": step["step"], "skill": step["skill"], "color": step["color"]}
        for step in lesson_data["steps"]
    ]
    
    # Step 3: Run ALL independent operations in parallel
    logger.info("⚡ Running parallel operations (enrichment + badges)...")
    parallel_start = time.time()
    
    enrichment_task = asyncio.create_task(
        asyncio.to_thread(enrich_steps, skill_color_list)
    )
    
    badge_task = asyncio.create_task(
        asyncio.to_thread(
            generate_badge_objectives,
            request_meta.get("topic"),
            request_meta.get("subject"),
            request_meta.get("grade")
        )
    )
    
    # Wait for all parallel operations
    enrichment_data, badge_objectives = await asyncio.gather(
        enrichment_task,
        badge_task,
        return_exceptions=False
    )
    
    parallel_time = time.time() - parallel_start
    logger.info(f"✅ Parallel operations completed in {parallel_time:.2f}s")
    
    # Track parallel API calls (these happened simultaneously)
    api_tracker.record("enrich_steps", parallel_time, "Step enrichment")
    api_tracker.record("generate_badge_objectives", parallel_time, "Badge generation")
    
    # Step 4: Enhance lesson with teacher instructions
    enhance_start = time.time()
    enhanced_lesson = await asyncio.to_thread(
        enhance_lesson_with_teacher_instructions,
        lesson_data,
        enrichment_data
    )
    enhance_time = time.time() - enhance_start
    api_tracker.record("enhance_lesson", enhance_time, "Teacher instructions")
    logger.info(f"✅ Lesson enhanced in {enhance_time:.2f}s")
    
    # Step 5: Transform to final format (with pre-computed badge objectives)
    final_lesson = transform_llm_output_to_lesson_response(
        enhanced_lesson,
        request_meta,
        badge_objectives
    )
    
    total_time = time.time() - pipeline_start
    
    logger.info("=" * 80)
    logger.info(f"🎉 LESSON GENERATION COMPLETE in {total_time:.2f}s")
    logger.info("=" * 80)
    
    # Add performance metadata to response
    final_lesson["performance_metrics"] = {
        "total_time": round(total_time, 2),
        "initial_generation": round(lesson_time, 2),
        "parallel_operations": round(parallel_time, 2),
        "enhancement": round(enhance_time, 2),
        "api_calls": api_tracker.get_summary()
    }
    
    return final_lesson


# ============================================================================
# PERFORMANCE ANALYSIS TOOL
# ============================================================================
async def analyze_performance(iterations: int = 3):
    """Comprehensive performance analysis with API call tracking"""
    
    print("\n" + "=" * 80)
    print("🔍 ULTRA-FAST LESSON GENERATION PERFORMANCE ANALYSIS")
    print("=" * 80)
    
    request_meta = {
        "topic": "Photosynthesis",
        "grade": "Year 5",
        "subject": "Science",
        "curriculum": "UK National Curriculum",
        "difficulty": 0.6,
    }
    
    all_timings = []
    all_api_summaries = []
    
    for i in range(iterations):
        print(f"\n{'=' * 80}")
        print(f"📊 RUN {i + 1}/{iterations}")
        print("=" * 80)
        
        start = time.time()
        
        try:
            result = await generate_lesson_pipeline_async(request_meta)
            elapsed = time.time() - start
            all_timings.append(elapsed)
            
            # Get API summary for this run
            api_summary = api_tracker.get_summary()
            all_api_summaries.append(api_summary)
            
            print(f"\n✅ Generation completed in {elapsed:.2f}s")
            print(f"   📝 Steps: {len(result.get('steps', []))}")
            print(f"   🔤 Keywords: {len(result.get('keywords', []))}")
            print(f"   📞 API Calls: {api_summary['total_calls']}")
            print(f"   ⏱️  API Time: {api_summary['total_api_time']}s")
            
            # Print detailed API breakdown
            api_tracker.print_summary()
            
        except Exception as e:
            print(f"❌ Failed: {e}")
            import traceback
            traceback.print_exc()
    
    # Overall summary
    if all_timings:
        print("\n" + "=" * 80)
        print("📈 OVERALL PERFORMANCE SUMMARY")
        print("=" * 80)
        
        avg_time = sum(all_timings) / len(all_timings)
        min_time = min(all_timings)
        max_time = max(all_timings)
        
        print(f"\n⏱️  TIMING RESULTS:")
        print(f"   Average: {avg_time:.2f}s")
        print(f"   Best: {min_time:.2f}s")
        print(f"   Worst: {max_time:.2f}s")
        print(f"   Variance: {max_time - min_time:.2f}s")
        
        # Average API stats
        if all_api_summaries:
            avg_calls = sum(s['total_calls'] for s in all_api_summaries) / len(all_api_summaries)
            avg_api_time = sum(s['total_api_time'] for s in all_api_summaries) / len(all_api_summaries)
            
            print(f"\n📞 API CALL STATISTICS:")
            print(f"   Avg Calls per Lesson: {avg_calls:.1f}")
            print(f"   Avg API Time: {avg_api_time:.2f}s")
            print(f"   API Time % of Total: {(avg_api_time / avg_time * 100):.1f}%")
            
            # Find most expensive API
            api_times = defaultdict(list)
            for summary in all_api_summaries:
                for api_name, stats in summary['by_api'].items():
                    api_times[api_name].append(stats['total_time'])
            
            print(f"\n🔥 MOST EXPENSIVE APIS (avg time):")
            sorted_apis = sorted(
                [(name, sum(times)/len(times)) for name, times in api_times.items()],
                key=lambda x: x[1],
                reverse=True
            )
            for api_name, avg_time in sorted_apis[:5]:
                print(f"   {api_name}: {avg_time:.2f}s")
        
        print("\n" + "=" * 80)
        print("💡 OPTIMIZATION RECOMMENDATIONS:")
        print("=" * 80)
        
        if avg_time > 5:
            print("⚠️  Generation time > 5s - Consider:")
            print("   1. Batch keyword generation (if generating keywords)")
            print("   2. Cache more static data")
            print("   3. Use faster OpenAI models for simple tasks")
        elif avg_time > 3:
            print("⚡ Good performance! Further optimization:")
            print("   1. Implement request-level caching")
            print("   2. Pre-generate common lesson components")
        else:
            print("🚀 EXCELLENT! Generation time < 3s")
            print("   Consider monitoring in production for consistency")
        
        print("=" * 80)


# ============================================================================
# MAIN EXECUTION
# ============================================================================
@measure_time("main_execution")
def main():
    """Standard synchronous execution with tracking"""
    api_tracker.reset()
    
    lesson_data = generate_initial_lesson()
    
    skill_color_list = [
        {"step": step["step"], "skill": step["skill"], "color": step["color"]}
        for step in lesson_data["steps"]
    ]
    enrichment_data = enrich_steps(skill_color_list)
    enhanced_lesson = enhance_lesson_with_teacher_instructions(lesson_data, enrichment_data)
    
    request_meta = {
        "topic": lesson_data.get("topic"),
        "grade": lesson_data.get("grade"),
        "subject": lesson_data.get("subject"),
        "curriculum": lesson_data.get("curriculum"),
        "difficulty": lesson_data.get("difficulty"),
    }
    
    badge_objectives = generate_badge_objectives(
        request_meta.get("topic"),
        request_meta.get("subject"),
        request_meta.get("grade")
    )
    
    final_lesson = transform_llm_output_to_lesson_response(
        enhanced_lesson,
        request_meta,
        badge_objectives
    )
    
    print(json.dumps(final_lesson, indent=2))
    
    # Print API summary
    api_tracker.print_summary()


if __name__ == "__main__":
    import sys
    
    if "--analyze" in sys.argv:
        # Run comprehensive performance analysis
        asyncio.run(analyze_performance(iterations=3))
    else:
        # Run normal execution with tracking
        main()