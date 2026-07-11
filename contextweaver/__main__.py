import uvicorn
from contextweaver.config import settings


def main():
    uvicorn.run(
        "contextweaver.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.app_debug,
        log_level=settings.app_log_level,
    )


if __name__ == "__main__":
    main()
