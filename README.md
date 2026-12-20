# HimPath

**Live Demo:** [HimPath | Winter Black-Ice, Fog & Convoy Safety Copilot](https://himpath.amplify.app/)

Winter black-ice, highway fog visibility, and dead-zone convoy safety copilot built for Indian winter travel on AWS.

Standard city weather forecasts miss mountain pass elevation drops and sunset freeze-thaw windows, where afternoon snowmelt refreezes into invisible black ice after 5 PM. In the North Indian plains, dense dawn radiation fog drops expressway visibility under 150 meters in localized pockets. HimPath models road segments individually, warns drivers hands-free in English and Hindi, verifies road photos with privacy redaction, and runs an autonomous Step Functions safety timer in cellular dead zones.

## Architecture

```mermaid
flowchart LR
    U[Next.js + Leaflet UI on AWS Amplify] --> API[Amazon API Gateway HTTP API]
    API --> L1[RouteRisk Lambda]
    API --> L2[HazardVision Lambda]
    API --> L3[VoiceAlert Lambda]
    API --> L4[Copilot Lambda]
    API --> L5[ConvoySwitch Lambda]

    L1 --> OM[Open-Meteo Elevation & Hourly Weather]
    L1 --> OSRM[OSRM Road Geometry]
    L2 --> REK[Amazon Rekognition Privacy & Labels]
    L2 --> BR1[Amazon Bedrock Vision]
    L2 --> DDB1[(DynamoDB HazardsTable TTL 3h)]
    L2 --> S3[(Amazon S3 MediaBucket)]
    L3 --> POLLY[Amazon Polly EN & HI]
    L3 --> S3
    L4 --> STRANDS[Strands Agents SDK + Bedrock]
    L5 --> SFN[AWS Step Functions Convoy Timer]
    SFN --> DDB2[(DynamoDB CrossingsTable)]
    SFN --> SNS[Amazon SNS Emergency Alert]
```

## Project Structure

- `backend/himpath_core/`: Pure Python 3.12 winter physics engine (zero AWS SDK imports so unit tests run locally without mocks). Handles elevation lapse cooling, dew-point spread, sunset freeze-thaw black-ice scoring, and fog visibility thresholds.
- `backend/handlers/`: Thin AWS Lambda handlers instrumented with AWS Lambda Powertools (`Logger` + `Tracer`).
- `backend/agent/`: Strands Agents SDK copilot grounded in live corridor telemetry and vehicle-readiness tools, with a deterministic fallback if Bedrock is unavailable.
- `statemachine/convoy_timer.asl.json`: AWS Step Functions workflow that waits for pass crossing duration, checks DynamoDB status, and publishes an SNS alert if overdue.
- `template.yaml`: Single-command AWS SAM infrastructure template.
- `frontend/`: Next.js + Tailwind CSS + Leaflet dark-mode corridor map and convoy console.

## Quick Start (Local Development)

### 1. Backend API & Tests

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run unit tests and linter
pytest -v
ruff check backend tests

# Start local API mirror on http://localhost:8000
uvicorn local_server:app --app-dir backend --reload
```

### 2. Frontend UI

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`. Use the top scenario selector to switch between **Live Open-Meteo Telemetry**, **5 PM Sunset Freeze-Thaw**, and **Dawn Dense Fog**.

## Deploy to AWS (SAM + Amplify)

1. Deploy backend infrastructure:
   ```bash
   sam build
   sam deploy --guided
   ```
   Copy the `ApiEndpoint` output URL.
2. Deploy `frontend/` on AWS Amplify Hosting with environment variable:
   ```text
   NEXT_PUBLIC_API_URL=<your-ApiEndpoint-url>
   ```

## Transparency & Known Limitations

- HimPath is an advisory decision-support prototype and does not replace official BRO, NHAI, or local police road closures or physical snow-chain inspections.
- Gridded weather forecasts cannot capture micro-scale shade on individual hairpin curves; community road-photo reports complement telemetry and automatically expire via DynamoDB TTL after 3 hours.
- When running locally without AWS S3/Polly permissions, voice alerts preview via browser speech synthesis and the Strands copilot switches to its deterministic grounded fallback.
