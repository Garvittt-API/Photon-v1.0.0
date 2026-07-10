"""ContextWeaver startup script."""
import subprocess
import sys
import time
from pathlib import Path


def main():
    print("=" * 50)
    print("  ContextWeaver - Starting Services")
    print("=" * 50)
    print()

    # Start API server
    print("Starting API server on http://localhost:8000...")
    api_process = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn",
            "contextweaver.main:app",
            "--reload",
            "--host", "0.0.0.0",
            "--port", "8000",
        ],
        cwd=str(Path(__file__).parent),
    )

    # Wait for API to start
    time.sleep(3)

    # Start frontend
    print("Starting Frontend on http://localhost:8501...")
    frontend_process = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit",
            "run", "frontend/app.py",
            "--server.port", "8501",
        ],
        cwd=str(Path(__file__).parent),
    )

    print()
    print("=" * 50)
    print("  Services Started!")
    print("  API:      http://localhost:8000")
    print("  Frontend: http://localhost:8501")
    print("  Docs:     http://localhost:8000/docs")
    print("=" * 50)
    print()
    print("Press Ctrl+C to stop all services.")

    try:
        api_process.wait()
        frontend_process.wait()
    except KeyboardInterrupt:
        print("\nShutting down...")
        api_process.terminate()
        frontend_process.terminate()
        api_process.wait()
        frontend_process.wait()
        print("Done.")


if __name__ == "__main__":
    main()
