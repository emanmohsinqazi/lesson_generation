import uvicorn
from app.config import settings


uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=3000,
        reload=settings.debug,
        log_level=settings.log_level.lower()
    )