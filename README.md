# 🚇 Metro Sahayak — Conversational AI Metro Booking Agent

Metro Sahayak is a conversational AI-powered metro ticket booking prototype that enables users to plan metro journeys, calculate fares, create test bookings and receive downloadable QR tickets through a natural language chat interface.

The project combines Large Language Models, LangGraph workflow orchestration and deterministic backend services to demonstrate a controlled transactional AI agent.

## Project Overview

Traditional metro booking applications require users to manually select stations, enter passenger details and navigate multiple screens.

Metro Sahayak simplifies this experience by allowing customers to interact naturally in English, Hindi or Hinglish.

**Example:**

> Mujhe Dahisar East se Gundavali jana hai, 2 tickets chahiye.

The agent extracts journey information, validates stations, calculates the route and fare, requests customer confirmation and completes a simulated booking.

## Key Features

- Natural language journey understanding using Google Gemini.
- English and Hinglish booking requests.
- Fuzzy station matching and ambiguity resolution.
- BFS-based shortest route calculation.
- Automatic interchange detection.
- Simulated station-to-station fare calculation.
- LangGraph-based conversation state management.
- Mandatory station and booking confirmation.
- Simulated payment processing.
- Individual downloadable QR tickets.
- Automatic LLM model fallback.
- FastAPI REST endpoints.
- Persistent SQLite transaction storage.
- Interactive Streamlit chat interface.

## Supported Metro Network

| Metro Line | Network |
|---|---|
| Line 2A — Yellow Line | Dahisar East to Andheri West |
| Line 7 — Red Line | Dahisar East to Gundavali |

The local prototype contains 30 unique station records, 31 station-line mappings and 870 simulated source-destination fare combinations.

## System Architecture

```mermaid
flowchart TD
    A[Customer] --> B[Streamlit Chat Interface]
    B --> C[LangGraph Workflow]
    C --> D[Gemini Structured Extraction]
    D --> C
    C --> E[Deterministic Backend Services]

    E --> F[Station Search]
    E --> G[BFS Route Engine]
    E --> H[Fare Engine]
    E --> I[Booking and Payment]
    E --> J[QR Ticket Service]

    F --> K[(SQLite Database)]
    G --> K
    H --> K
    I --> K
    J --> K

    L[FastAPI REST API] --> E
    J --> B
```

## Agent Workflow

```mermaid
flowchart TD
    A[Customer Message] --> B[Extract Journey Details]
    B --> C[Validate Stations and Passengers]
    C --> D{Details Valid?}
    D -->|No| E[Request Clarification]
    E --> A
    D -->|Yes| F[Calculate Route and Fare]
    F --> G[Display Journey Summary]
    G --> H{Customer Confirms?}
    H -->|No| I[Cancel Session]
    H -->|Yes| J[Create Test Booking]
    J --> K{Simulate Payment?}
    K -->|No| L[Booking Remains Pending]
    K -->|Yes| M[Confirm Booking]
    M --> N[Generate Test QR Tickets]
```

## Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Large Language Model | Google Gemini |
| Agent orchestration | LangGraph |
| REST API | FastAPI |
| Database | SQLite |
| Frontend | Streamlit |
| Route algorithm | Breadth-First Search |
| Station matching | Python difflib |
| Data validation | Pydantic |
| QR generation | qrcode and Pillow |

## AI Engineering Concepts

- LLM function calling
- Structured output and entity extraction
- Agent workflow orchestration
- Conversation state management
- Human-in-the-loop approval
- Deterministic business logic
- Input validation and guardrails
- Automatic model fallback
- Separation of AI reasoning and transactional operations

## LLM Fallback Mechanism

The application attempts alternative Gemini models when the primary model encounters supported API errors.

Configured models:

1. Gemini 2.5 Flash
2. Gemini 2.5 Flash Lite
3. Gemini 3.1 Flash Lite

This reduces dependency on a single model, although provider-wide outages may still affect the application.

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/metro-sahayak.git
cd metro-sahayak
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Install dependencies

On Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env` and add your Gemini API key.

### 5. Initialize the database

```powershell
.\.venv\Scripts\python.exe -m app.db

.\.venv\Scripts\python.exe -m app.seed_data

.\.venv\Scripts\python.exe -m app.seed_fares

.\.venv\Scripts\python.exe -m app.init_booking_tables
```

### 6. Run the Streamlit application

```powershell
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.address 127.0.0.1
```

Open `http://localhost:8501`.

## Run the FastAPI Backend

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Swagger documentation is available at `http://127.0.0.1:8000/docs`.

The Streamlit application directly invokes Python services through LangGraph, so running FastAPI separately is optional.

## Example Use Cases

| Customer Request | Expected Behaviour |
|---|---|
| Book 2 tickets from Borivali West to Malad West | Calculate journey and request booking confirmation |
| Mujhe Dahisar East se Gundavali jana hai, 2 tickets | Understand Hinglish and calculate simulated fare |
| Kandarpada to Devipada, 3 tickets | Identify interchange at Dahisar East |
| Borivli West to Malad West | Suggest matching stations and request confirmation |
| I want to go to Malad | Resolve ambiguous station names |
| Book 0 tickets | Reject invalid passenger count |

## Application Screenshots

Screenshots demonstrating the chat interface, journey summary, station confirmation, simulated payment and QR ticket generation will be available in the `screenshots/` directory.

## Future Enhancements

- Official WhatsApp Cloud API integration.
- Authorised ONDC metro ticketing integration.
- Real-time fare quotations.
- Additional metro networks and cities.
- Verified payment gateway integration.
- Persistent conversation memory.
- Authentication and production deployment.

## Disclaimer

Metro Sahayak is an independent educational and portfolio project.

All fares, payments and generated QR tickets are simulated. The tickets are not valid for actual metro travel.

The application is not affiliated with any metro operator. Official WhatsApp integration and authorised ticket issuance are not implemented.

The application is intended for local demonstration and is not production-ready.

## Author

Vikash Verma

Data Analyst | GenAI & AI Agent Developer