# Customer Segmentation & Profiling – Sprint 2

## Project Overview
A Flask and MySQL-based REST API that combines customer records from POS, E-commerce and Loyalty systems into a single golden profile [with respect to sprint2]

## Features
- Customer data ingestion and normalisation
- Duplicate customer matching
- Golden profile generation
- Manual review and unmerge
- Customer consent management
- Customer segmentation
- Consent-based marketing export

## Technologies Used
- Python 3.13
- Flask
- MySQL
- SQLAlchemy
- Pytest
- Postman

## Project Structure
```text
customer-segmentation/
├── app/
│   ├── api/
│   ├── services/
│   ├── utils/
│   └── models.py
├── migrations/
├── sql/
├── tests/
├── postman/
├── run.py
├── requirements.txt
└── .env.example
```

## Installation and Setup

### 1. Create a virtual environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies
```powershell
python -m pip install -r requirements.txt
```

### 3. Configure environment
```powershell
Copy-Item .env.example .env
```
Update the database credentials and secret key in `.env`.

### 4. Create the database
Run in MySQL Workbench:
```sql
CREATE DATABASE customer_identity;
```

### 5. Create database tables
```powershell
flask db upgrade
```

### 6. Run the application
```powershell
python run.py
```

## API Base URL
http://127.0.0.1:5000/api/v1

## API Endpoints

| Method | Endpoint | Function |
|---|---|---|
| GET | /health | Check API status |
| POST | /ingest/{source} | Import customer data |
| GET | /review-queue | View pending matches |
| POST | /review-queue/{id}/decision | Review matches |
| POST | /golden/{golden_id}/unmerge | Separate profiles |
| PUT | /consent/{golden_id} | Manage consent |
| POST | /segments | Create segments |
| POST | /segments/{id}/export | Export eligible customers |

## Application Workflow
```text
Customer Data
      ↓
Data Normalisation
      ↓
Customer Matching
      ↓
Golden Profile
      ↓
Consent Management
      ↓
Customer Segmentation
      ↓
Marketing Export
```

## Run Test Cases
```powershell
python -m pytest -v
```

## Business Rules
- Never match customers by name alone.
- Respect customer consent.
- Exclude customers under 18 from segments.
- Reject sensitive attributes.
- Export only golden ID and channel.
