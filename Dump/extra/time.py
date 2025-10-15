# Add timings around major calls
import time

from app.api.routes.lesson import (
    regenerate_lesson_content,
    transform_llm_output_to_lesson_response,
)
start = time.time()
regenerated = regenerate_lesson_content(...)
print("⏱ regenerate_lesson_content took", time.time() - start, "seconds")

start = time.time()
transformed_lesson = transform_llm_output_to_lesson_response(regenerated, request_meta)
print("⏱ transform_llm_output_to_lesson_response took", time.time() - start, "seconds")
