from app.models.requests import LessonRequest

class LessonValidationError(Exception):
    """Custom exception for lesson validation errors"""
    pass

class LessonValidator:
    @staticmethod
    def validate_lesson_request(request: LessonRequest) -> None:
        """Validate lesson generation request"""
        if not request.program:
            raise LessonValidationError("'program' is required.")
        
        if request.lesson_generation_count > 5:
            raise LessonValidationError("Maximum allowed lessons is 5")
        
        if request.step_count > 6:
            raise LessonValidationError("Maximum allowed steps is 6")
        
        if request.complexity_mode == "automatic" and request.difficulty not in (None, 0.5):
            raise LessonValidationError(
                "Do not set 'difficulty' manually when complexity_mode is 'automatic'."
            )

# Create singleton instance
lesson_validator = LessonValidator()