# screenrun-api

Technical screening runner that accepts a public Git repository URL, generates a simple AI plan, and executes build/test steps inside Docker. Artifacts are written to `./runs/<runId>/`.

## Requirements
- Python 3.11+
- Docker Desktop running (access to `docker` CLI)
- OpenAI API key (optional; fallback plan used if absent)

## Installation
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Configuration
Export your OpenAI API key if you want AI planning (otherwise deterministic fallback plan is used):
```bash
export OPENAI_API_KEY=sk-...
```

## Run the server
```bash
uvicorn screenrun_api.api:app --reload --port 8080
```

## API
- `GET /health` → `{ "ok": true }`
- `POST /run` body `{ "repoUrl": "https://github.com/org/repo.git" }` → `{ runId, status }
- `GET /runs/{runId}` → current `run.json` contents (or status)
- `GET /runs/{runId}/logs` → text logs
- `GET /runs/{runId}/artifacts` → list of artifact files/sizes

## Example
```bash
curl -X POST http://localhost:8080/run \
  -H 'Content-Type: application/json' \
  -d '{"repoUrl":"https://github.com/some/public-repo.git"}'
# -> {"runId":"...","status":"QUEUED"}

curl http://localhost:8080/runs/<runId>
curl http://localhost:8080/runs/<runId>/logs
```

## Notes
- Allowed ecosystems: Node (npm), Java (Maven/Gradle wrapper), .NET (dotnet CLI)
- Guardrails enforce allowed docker images/commands and deny risky binaries.
- Each run writes artifacts to `./runs/<runId>/`: `request.json`, `signals.json`, `plan.json`, `logs.txt`, `run.json`.
