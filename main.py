from fastapi import FastAPI

app = FastAPI(title="Hello World API")


@app.get("/")
def hello_world() -> dict[str, str]:
    return {"message": "Hello World"}
