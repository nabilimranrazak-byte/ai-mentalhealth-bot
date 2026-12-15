import sys
import threading
import webbrowser
import uvicorn

if __name__ == "__main__":
    if "--open" in sys.argv:
        threading.Timer(2, webbrowser.open, args=["http://127.0.0.1:8000"]).start()
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
