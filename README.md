# Timesheet Narrative Agent

An Azure Function that transforms raw timesheet entries into professional, client-ready billing narratives using Azure OpenAI.

## Overview

This function accepts Excel or CSV timesheet files (base64 encoded) and:
1. Parses the timesheet data
2. Generates summary statistics (hours by matter, fee earner, date range)
3. Uses Azure OpenAI to transform entries into professional billing narratives
4. Returns a formatted report

## Features

- Supports Excel (.xlsx, .xls) and CSV file formats
- Automatic column detection (hours, matter codes, fee earners, dates)
- Professional UK legal billing language transformation
- Abbreviation expansion (SPA, DD, CMC, etc.)
- Flagging of vague entries that need more detail

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/timesheet` | Process timesheet file |
| GET | `/api/timesheetagentfunc` | Health check / test endpoint |

## Request Format

```json
{
  "file_content": "<base64-encoded-file>",
  "filename": "timesheet.xlsx"
}
```

The `file_content` can be a raw base64 string or a data URL format (`data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,XXXX`).

## Response

Returns a plain text report with:
- Analysis summary (total entries, hours, unique matters)
- Hours breakdown by matter and fee earner
- Date range
- AI-generated billing narratives
- Flagged entries needing attention

## Quick Start

### Prerequisites

- Python 3.11+
- Azure Functions Core Tools v4
- Azure OpenAI resource

### Setup

1. Clone the repository
2. Create virtual environment:
```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Linux/Mac
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Create `local.settings.json` from template:
```bash
cp local.settings.template.json local.settings.json
# Edit with your Azure OpenAI credentials
```

5. Run locally:
```bash
func start
```

### Test

```bash
# Encode a file and send
$bytes = [System.IO.File]::ReadAllBytes("timesheet.xlsx")
$base64 = [Convert]::ToBase64String($bytes)
$body = @{ file_content = $base64; filename = "timesheet.xlsx" } | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:7071/api/timesheet" -Method Post -Body $body -ContentType "application/json"
```

## Configuration

| Variable | Description | Required |
|----------|-------------|----------|
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI endpoint URL | Yes |
| `AZURE_OPENAI_API_KEY` | Azure OpenAI API key | Yes |
| `AZURE_OPENAI_MODEL` | Model deployment name (default: gpt-4o) | No |

## Expected Timesheet Format

The function auto-detects columns. For best results, include columns named:
- `Hours` / `Time` / `Hrs` - for time recorded
- `Matter` - for matter/case codes
- `Fee Earner` / `Lawyer` / `Solicitor` - for staff names
- `Date` - for entry dates

## License

MIT
