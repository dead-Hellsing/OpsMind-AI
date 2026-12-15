"""Start the OpsMind web workspace on localhost."""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("web_api:app", host="127.0.0.1", port=8000)
