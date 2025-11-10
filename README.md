# Claudine Server

FastAPI backend voor Claudine Voice Assistant

## Features

- ✅ Calendar event creation
- ✅ O365 Device Code Flow authenticatie
- ✅ Token management met auto-refresh
- 🚧 O365 Calendar API integratie
- 🚧 Natural language processing
- 🚧 Multi-user support

## Quick Start

### Optie 1: Docker (aanbevolen)

```bash
cd ~/claudine/server
docker-compose up -d
```

### Optie 2: Direct (development)

```bash
cd ~/claudine/server

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run server
uvicorn app.main:app --reload
```

## API Endpoints

Server draait op: **http://localhost:8001**

### Health Check
```
GET /
GET /health
```

### Authentication
```
POST /api/auth/start     - Start Device Code Flow
POST /api/auth/status    - Check authorization status
GET  /api/auth/info      - Current authentication info
POST /api/auth/logout    - Remove stored tokens
```

### Calendar
```
POST /api/calendar/create
POST /api/calendar/create-from-voice
GET  /api/calendar/test
```

## Test met Insomnia/Postman

### 1. Health Check
```
GET http://localhost:8001/health
```

**Response:**
```json
{
  "status": "healthy",
  "service": "Claudine Server",
  "components": {
    "api": "operational",
    "o365": "mock"
  }
}
```

### 2. Create Calendar Event
```
POST http://localhost:8001/api/calendar/create
Content-Type: application/json

{
  "title": "Afspraak tandarts",
  "start": "2024-11-05T10:00:00",
  "end": "2024-11-05T11:00:00",
  "description": "Controle en reiniging",
  "location": "Tandartspraktijk Zeist"
}
```

**Response:**
```json
{
  "success": true,
  "event_id": "uuid",
  "title": "Afspraak tandarts",
  "start": "2024-11-05T10:00:00",
  "end": "2024-11-05T11:00:00",
  "message": "Afspraak 'Afspraak tandarts' succesvol aangemaakt",
  "o365_link": "https://outlook.office365.com/calendar/item/uuid"
}
```

### 3. Test Calendar Router
```
GET http://localhost:8001/api/calendar/test
```

## API Documentation

FastAPI genereert automatisch interactieve docs:

- Swagger UI: http://localhost:8001/docs
- ReDoc: http://localhost:8001/redoc

## Project Structure

```
server/
├── app/
│   ├── main.py              # FastAPI entry point
│   ├── models/
│   │   └── calendar.py      # Pydantic models
│   ├── routers/
│   │   └── calendar.py      # Calendar endpoints
│   └── services/
│       └── o365.py          # O365 integratie (TODO)
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

## O365 Setup

Voor het configureren van Office 365 integratie, zie **[AZURE_SETUP.md](AZURE_SETUP.md)**.

Je hebt nodig:
1. Azure AD app registratie
2. Client ID
3. Token encryption key
4. `.env` file configuratie

## Roadmap

- [x] O365 Device Code Flow authenticatie
- [x] Token storage met encryption
- [x] Auto token refresh
- [ ] Echte Calendar API integratie
- [ ] Natural language parsing (Claude/LLM)
- [ ] Multi-user support
- [ ] Voice app integratie
