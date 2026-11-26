from fastapi import FastAPI

app = FastAPI(title="Mock ERP API")


@app.get("/health")
def health():
    return {"status": "ok"}