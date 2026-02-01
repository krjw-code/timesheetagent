import azure.functions as func
import logging
import json
import os
import pandas as pd
import io
import requests
import base64
import openpyxl

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)

@app.route(route="timesheetagentfunc")

def timesheetagentfunc(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('Python HTTP trigger function processed a request.')

    name = req.params.get('name')
    if not name:
        try:
            req_body = req.get_json()
        except ValueError:
            pass
        else:
            name = req_body.get('name')

    if name:
        return func.HttpResponse(f"Hello, {name}. This HTTP triggered function executed successfully.")
    else:
        return func.HttpResponse(
             "This HTTP triggered function executed successfully. Pass a name in the query string or in the request body for a personalized response.",
             status_code=200
        )

@app.route(route="timesheet")
def main(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('Processing timesheet request')

    try:
        # Get JSON body
        req_body = req.get_json()
        
        # Extract base64 file content
        file_base64 = req_body.get('file_content')
        filename = req_body.get('filename', 'file.xlsx').lower()
        
        if not file_base64:
            return func.HttpResponse(
                json.dumps({"error": "No file_content provided"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Handle data URL format (data:application/vnd...;base64,XXXX)
        if ',' in file_base64:
            file_base64 = file_base64.split(',')[1]
        
        # Decode base64 to bytes
        file_content = base64.b64decode(file_base64)
        
        # Parse Excel or CSV
        if filename.endswith('.csv'):
            df = pd.read_csv(io.BytesIO(file_content))
        elif filename.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(io.BytesIO(file_content))
        else:
            return func.HttpResponse(
                "Error: Only CSV and Excel files supported",
                status_code=400,
                mimetype="text/plain"
            )
        
        # Generate data summary
        data_summary = generate_data_summary(df)
        
        # Convert dataframe to text for the prompt
        entries_text = df.to_string(index=False)
        
        # Call Azure OpenAI
        narrative_result = call_openai(entries_text)
        
        # Build final output
        final_output = f"""
================================================================================
                        TIMESHEET NARRATIVE REPORT
================================================================================

{data_summary}

================================================================================
                           BILLING NARRATIVES
================================================================================

{narrative_result}
"""
        
        return func.HttpResponse(
            final_output,
            status_code=200,
            mimetype="text/plain"
        )
        
    except Exception as e:
        logging.error(f"Error: {str(e)}")
        return func.HttpResponse(
            f"Error: {str(e)}",
            status_code=500,
            mimetype="text/plain"
        )


def generate_data_summary(df):
    """Generate summary statistics from the timesheet data"""
    
    summary_lines = []
    
    # Find the hours column (could be named differently)
    hours_col = None
    for col in df.columns:
        if 'hour' in col.lower() or 'time' in col.lower() or 'hrs' in col.lower():
            hours_col = col
            break
    
    # Find matter code column
    matter_col = None
    for col in df.columns:
        if 'matter' in col.lower():
            matter_col = col
            break
    
    # Find fee earner column
    fee_earner_col = None
    for col in df.columns:
        if 'fee' in col.lower() or 'earner' in col.lower() or 'lawyer' in col.lower() or 'solicitor' in col.lower():
            fee_earner_col = col
            break
    
    # Overall stats
    total_rows = len(df)
    total_hours = df[hours_col].sum() if hours_col else 0
    
    summary_lines.append("ANALYSIS SUMMARY")
    summary_lines.append("-" * 40)
    summary_lines.append(f"Total Entries:        {total_rows}")
    summary_lines.append(f"Total Hours:          {total_hours:.1f}")
    
    # Matters breakdown
    if matter_col:
        unique_matters = df[matter_col].nunique()
        summary_lines.append(f"Unique Matters:       {unique_matters}")
        summary_lines.append("")
        summary_lines.append("HOURS BY MATTER")
        summary_lines.append("-" * 40)
        
        matter_summary = df.groupby(matter_col)[hours_col].agg(['sum', 'count']).sort_values('sum', ascending=False)
        for matter, row in matter_summary.iterrows():
            summary_lines.append(f"  {matter:<20} {row['sum']:>6.1f} hrs  ({int(row['count'])} entries)")
    
    # Fee earner breakdown
    if fee_earner_col:
        unique_fe = df[fee_earner_col].nunique()
        summary_lines.append("")
        summary_lines.append(f"FEE EARNERS ({unique_fe})")
        summary_lines.append("-" * 40)
        
        fe_summary = df.groupby(fee_earner_col)[hours_col].agg(['sum', 'count']).sort_values('sum', ascending=False)
        for fe, row in fe_summary.iterrows():
            summary_lines.append(f"  {fe:<20} {row['sum']:>6.1f} hrs  ({int(row['count'])} entries)")
    
    # Date range
    date_col = None
    for col in df.columns:
        if 'date' in col.lower():
            date_col = col
            break
    
    if date_col:
        try:
            dates = pd.to_datetime(df[date_col])
            summary_lines.append("")
            summary_lines.append(f"DATE RANGE")
            summary_lines.append("-" * 40)
            summary_lines.append(f"  From: {dates.min().strftime('%Y-%m-%d')}")
            summary_lines.append(f"  To:   {dates.max().strftime('%Y-%m-%d')}")
        except:
            pass
    
    return "\n".join(summary_lines)


def call_openai(entries):
    """Call Azure OpenAI to generate narratives"""

    endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT", "https://your-openai.openai.azure.com")
    api_key = os.environ.get("AZURE_OPENAI_API_KEY")
    model = os.environ.get("AZURE_OPENAI_MODEL", "gpt-4o")

    if not api_key:
        return "Error: AZURE_OPENAI_API_KEY environment variable not set"

    url = f"{endpoint}/openai/v1/chat/completions"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    system_prompt = """You are a legal billing assistant for a UK law firm. Transform raw timesheet entries into professional, client-ready billing narratives.

STYLE RULES:
- Use past tense (Reviewed not Reviewing)
- Expand abbreviations: SPA=Share Purchase Agreement, DD=Due Diligence, CMC=Case Management Conference, SA=Settlement Agreement, TUPE=Transfer of Undertakings, f/u=follow-up, re=regarding, w=with, sols=solicitors, tel=telephone, conf call=conference call
- Use formal phrases: "Telephone attendance with...", "Perusing and considering...", "Drafting and revising..."
- Group entries by Matter Code

OUTPUT FORMAT:
For each Matter Code, list the transformed narratives with hours.
At the end, add:
- TOTAL HOURS: X.X
- FLAGGED ENTRIES: List any vague entries (like "email", "call", "admin" without detail)"""


    user_prompt = f"Transform these timesheet entries into billing narratives:\n\n{entries}"

    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0.7
    }
    
    response = requests.post(url, headers=headers, json=body)
    result = response.json()
    
    try:
        content = result['choices'][0]['message']['content']
        return content
    except Exception as e:
        return f"Error extracting response: {str(e)}"
