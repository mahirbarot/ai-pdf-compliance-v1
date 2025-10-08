from fastapi import FastAPI, HTTPException, File, UploadFile, Form, Depends, Request
from fastapi.responses import JSONResponse, HTMLResponse, RedirectResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
import uvicorn
import tempfile
import os
import json
import sys
import base64
import secrets
import hashlib
import sqlite3
import shutil
import asyncio
from datetime import datetime, timedelta
from openai import AzureOpenAI
from dotenv import load_dotenv
from typing import Optional, Dict, List

# Ensure stdout can handle Unicode on Windows consoles
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# Load environment variables
load_dotenv()

app = FastAPI(title="SCORF PDF Compliance Checker", version="1.0.0")

# Simple in-memory session storage (in production, use Redis or database)
sessions: Dict[str, Dict] = {}

# Rate limiting for API calls
active_requests = 0
MAX_CONCURRENT_REQUESTS = 3

# Demo user credentials (in production, use proper user management)
DEMO_USERS = {
    "admin": hashlib.sha256("admin123".encode()).hexdigest()
}

# Security
security = HTTPBearer(auto_error=False)

# Database setup
DATABASE_FILE = "scorf_transactions.db"
PDF_STORAGE_DIR = "stored_pdfs"

# Create directories
os.makedirs(PDF_STORAGE_DIR, exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory="templates"), name="static")

def init_database():
    """Initialize SQLite database with required tables"""
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    
    # Create transactions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_id TEXT NOT NULL,
            document_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            file_size INTEGER NOT NULL,
            upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            processing_time REAL,
            compliance_status TEXT NOT NULL,
            confidence_score REAL NOT NULL,
            pdf_file_path TEXT NOT NULL,
            compliance_report TEXT NOT NULL,
            user_feedback TEXT,
            session_id TEXT
        )
    ''')
    
    conn.commit()
    conn.close()

# Initialize database on startup
init_database()

# Database helper functions
def save_transaction(record_id: str, document_id: str, filename: str, file_size: int, 
                    processing_time: float, compliance_report: dict, pdf_content: bytes, 
                    session_id: str = None):
    """Save transaction to database and store PDF file"""
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    
    # Generate unique filename for PDF storage
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_filename = "".join(c for c in filename if c.isalnum() or c in (' ', '-', '_')).rstrip()
    pdf_filename = f"{timestamp}_{safe_filename}"
    pdf_path = os.path.join(PDF_STORAGE_DIR, pdf_filename)
    
    # Save PDF file
    with open(pdf_path, 'wb') as f:
        f.write(pdf_content)
    
    # Extract compliance data
    compliance_data = compliance_report.get('compliance_report', {})
    overall_status = compliance_data.get('overall_compliance', {}).get('status', 'Unknown')
    confidence_score = compliance_data.get('confidence_score', {}).get('score', 0)
    
    # Insert transaction record
    cursor.execute('''
        INSERT INTO transactions 
        (record_id, document_id, filename, file_size, processing_time, 
         compliance_status, confidence_score, pdf_file_path, compliance_report, session_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (record_id, document_id, filename, file_size, processing_time,
          overall_status, confidence_score, pdf_path, json.dumps(compliance_report), session_id))
    
    conn.commit()
    transaction_id = cursor.lastrowid
    conn.close()
    
    return transaction_id

def get_all_transactions():
    """Get all transactions from database"""
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, record_id, document_id, filename, file_size, upload_date, 
               processing_time, compliance_status, confidence_score, session_id
        FROM transactions 
        ORDER BY upload_date DESC
    ''')
    
    transactions = []
    for row in cursor.fetchall():
        transactions.append({
            'id': row[0],
            'record_id': row[1],
            'document_id': row[2],
            'filename': row[3],
            'file_size': row[4],
            'upload_date': row[5],
            'processing_time': row[6],
            'compliance_status': row[7],
            'confidence_score': row[8],
            'session_id': row[9]
        })
    
    conn.close()
    return transactions

def get_transaction_details(transaction_id: int):
    """Get detailed transaction information including PDF and compliance report"""
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM transactions WHERE id = ?
    ''', (transaction_id,))
    
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return None
    
    return {
        'id': row[0],
        'record_id': row[1],
        'document_id': row[2],
        'filename': row[3],
        'file_size': row[4],
        'upload_date': row[5],
        'processing_time': row[6],
        'compliance_status': row[7],
        'confidence_score': row[8],
        'pdf_file_path': row[9],
        'compliance_report': json.loads(row[10]),
        'user_feedback': json.loads(row[11]) if row[11] else None,
        'session_id': row[12]
    }

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# Initialize the Azure OpenAI client
client = AzureOpenAI(
    azure_endpoint="https://ucii-dev-sweden-acs-ai-api.openai.azure.com/",
    api_key="9QBOQUliO84SCIsh56X1ibG2zoaN7UNOojQ6btSkm4tckZ2RVVN5JQQJ99BGACfhMk5XJ3w3AAABACOGGyDU",
    api_version="2025-03-01-preview"
)

# Pydantic models
class LoginRequest(BaseModel):
    username: str
    password: str

class ComplianceRequest(BaseModel):
    record_id: str
    document_id: str
    base64: str

class FeedbackRequest(BaseModel):
    timestamp: str
    pdf_name: str
    pdf_size: str
    processing_time: str
    ai_result: dict
    user_rating: str
    user_comment: Optional[str] = ""
    session_id: str

# Authentication helper functions
def verify_password(password: str, hashed: str) -> bool:
    return hashlib.sha256(password.encode()).hexdigest() == hashed

def create_session(username: str) -> str:
    session_token = secrets.token_urlsafe(32)
    sessions[session_token] = {
        "username": username,
        "created_at": datetime.utcnow(),
        "expires_at": datetime.utcnow() + timedelta(hours=24)
    }
    return session_token

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    session_token = credentials.credentials
    if session_token not in sessions:
        raise HTTPException(status_code=401, detail="Invalid session")
    
    session = sessions[session_token]
    if datetime.utcnow() > session["expires_at"]:
        del sessions[session_token]
        raise HTTPException(status_code=401, detail="Session expired")
    
    return session["username"]

def check_auth_from_request(request: Request) -> bool:
    # Check for session token in Authorization header or query params
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        session_token = auth_header.split(" ")[1]
        return session_token in sessions and datetime.utcnow() <= sessions[session_token]["expires_at"]
    
    # Check for session token in query params (for direct page access)
    session_token = request.query_params.get("token")
    if session_token:
        return session_token in sessions and datetime.utcnow() <= sessions[session_token]["expires_at"]
    
    return False

# Define the structured function schema for compliance reporting
compliance_function_schema = {
    "type": "function",
    "function": {
        "name": "generate_scorf_compliance_report",
        "description": "Generate a structured SCORF compliance report for the uploaded PDF document",
        "parameters": {
            "type": "object",
            "properties": {
                "compliance_report": {
                    "type": "object",
                    "properties": {
                        "font_style_and_size": {
                            "type": "object",
                            "properties": {
                                "rule": {"type": "string"},
                                "status": {"type": "string", "enum": ["Compliant", "Non-Compliant", "Not Applicable"]},
                                "details": {"type": "string"}
                            },
                            "required": ["rule", "status", "details"],
                            "additionalProperties": False
                        },
                        "margins": {
                            "type": "object",
                            "properties": {
                                "rule": {"type": "string"},
                                "status": {"type": "string", "enum": ["Compliant", "Non-Compliant", "Not Applicable"]},
                                "details": {"type": "string"}
                            },
                            "required": ["rule", "status", "details"],
                            "additionalProperties": False
                        },
                        "footer": {
                            "type": "object",
                            "properties": {
                                "rule": {"type": "string"},
                                "status": {"type": "string", "enum": ["Compliant", "Non-Compliant", "Not Applicable"]},
                                "details": {"type": "string"}
                            },
                            "required": ["rule", "status", "details"],
                            "additionalProperties": False
                        },
                        "technical_proposal_length": {
                            "type": "object",
                            "properties": {
                                "rule": {"type": "string"},
                                "status": {"type": "string", "enum": ["Compliant", "Non-Compliant", "Not Applicable"]},
                                "details": {"type": "string"}
                            },
                            "required": ["rule", "status", "details"],
                            "additionalProperties": False
                        },
                        "qualifications_length": {
                            "type": "object",
                            "properties": {
                                "rule": {"type": "string"},
                                "status": {"type": "string", "enum": ["Compliant", "Non-Compliant", "Not Applicable"]},
                                "details": {"type": "string"}
                            },
                            "required": ["rule", "status", "details"],
                            "additionalProperties": False
                        },
                        "budget_length": {
                            "type": "object",
                            "properties": {
                                "rule": {"type": "string"},
                                "status": {"type": "string", "enum": ["Compliant", "Non-Compliant", "Not Applicable"]},
                                "details": {"type": "string"}
                            },
                            "required": ["rule", "status", "details"],
                            "additionalProperties": False
                        },
                        "content_structure": {
                            "type": "object",
                            "properties": {
                                "rule": {"type": "string"},
                                "status": {"type": "string", "enum": ["Compliant", "Non-Compliant", "Not Applicable"]},
                                "details": {"type": "string"}
                            },
                            "required": ["rule", "status", "details"],
                            "additionalProperties": False
                        },
                        "overall_compliance": {
                            "type": "object",
                            "properties": {
                                "status": {"type": "string", "enum": ["Compliant", "Non-Compliant"]},
                                "details": {"type": "string"}
                            },
                            "required": ["status", "details"],
                            "additionalProperties": False
                        },
                        "confidence_score": {
                            "type": "object",
                            "properties": {
                                "score": {"type": "number", "minimum": 0, "maximum": 95},
                                "explanation": {"type": "string"}
                            },
                            "required": ["score", "explanation"],
                            "additionalProperties": False
                        }
                    },
                    "required": ["font_style_and_size", "margins", "footer", "technical_proposal_length", 
                               "qualifications_length", "budget_length", "content_structure", "overall_compliance", "confidence_score"],
                    "additionalProperties": False
                }
            },
            "required": ["compliance_report"],
            "additionalProperties": False
        },
        "strict": True
    }
}

@app.get("/login", response_class=HTMLResponse)
async def login_page():
    """Serve the login page"""
    with open("templates/login.html", "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@app.post("/login")
async def login(login_data: LoginRequest):
    """Authenticate user and create session"""
    username = login_data.username
    password = login_data.password
    
    if username not in DEMO_USERS:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not verify_password(password, DEMO_USERS[username]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    session_token = create_session(username)
    
    return {
        "message": "Login successful",
        "session_token": session_token,
        "username": username
    }

@app.post("/logout")
async def logout(current_user: str = Depends(get_current_user)):
    """Logout user and invalidate session"""
    # Find and remove session
    for token, session in sessions.items():
        if session["username"] == current_user:
            del sessions[token]
            break
    
    return {"message": "Logout successful"}

@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main UI page - authentication handled by frontend"""
    with open("templates/index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@app.get("/admin", response_class=HTMLResponse)
async def admin_page():
    """Serve the admin page - authentication handled by frontend"""
    with open("templates/admin.html", "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@app.get("/api/admin/transactions")
async def get_transactions(current_user: str = Depends(get_current_user)):
    """Get all transactions for admin view"""
    try:
        transactions = get_all_transactions()
        return JSONResponse(content={"transactions": transactions})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch transactions: {str(e)}")

@app.get("/api/admin/transactions/{transaction_id}")
async def get_transaction_detail(transaction_id: int, current_user: str = Depends(get_current_user)):
    """Get detailed transaction information"""
    try:
        transaction = get_transaction_details(transaction_id)
        if not transaction:
            raise HTTPException(status_code=404, detail="Transaction not found")
        return JSONResponse(content=transaction)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch transaction details: {str(e)}")

@app.get("/api/admin/pdf/{transaction_id}")
async def get_transaction_pdf(transaction_id: int, request: Request):
    """Serve PDF file for a transaction"""
    try:
        # Check authentication using query parameter or header
        if not check_auth_from_request(request):
            raise HTTPException(status_code=401, detail="Not authenticated")
        
        transaction = get_transaction_details(transaction_id)
        if not transaction:
            raise HTTPException(status_code=404, detail="Transaction not found")
        
        pdf_path = transaction['pdf_file_path']
        if not os.path.exists(pdf_path):
            raise HTTPException(status_code=404, detail="PDF file not found")
        
        return FileResponse(
            path=pdf_path,
            media_type='application/pdf',
            filename=transaction['filename']
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to serve PDF: {str(e)}")

@app.put("/api/admin/transactions/{transaction_id}/update")
async def update_transaction(transaction_id: int, update_data: dict, current_user: str = Depends(get_current_user)):
    """Update transaction with processing time and filename"""
    try:
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        
        # Update the transaction
        cursor.execute('''
            UPDATE transactions 
            SET processing_time = ?, filename = ?
            WHERE id = ?
        ''', (update_data.get('processing_time'), update_data.get('filename'), transaction_id))
        
        conn.commit()
        conn.close()
        
        return JSONResponse(content={"message": "Transaction updated successfully"})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update transaction: {str(e)}")

@app.get("/api", response_class=JSONResponse)
async def api_info(current_user: str = Depends(get_current_user)):
    """API information endpoint"""
    return {
        "message": "SCORF PDF Compliance Checker API",
        "version": "1.0.0",
        "status": "running",
        "user": current_user,
        "endpoints": {
            "root": "/",
            "health": "/health",
            "check_compliance": "/check-compliance/",
            "upload_and_check": "/upload-and-check"
        },
        "description": "API for checking PDF compliance with SCORF Technical Proposal requirements"
    }

@app.post("/submit-feedback")
async def submit_feedback(feedback: FeedbackRequest, current_user: str = Depends(get_current_user)):
    """
    Submit user feedback for model fine-tuning
    """
    try:
        # Create feedback data structure for model fine-tuning
        feedback_data = {
            "feedback_id": f"fb_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{feedback.session_id[:8]}",
            "timestamp": feedback.timestamp,
            "session_id": feedback.session_id,
            "file_info": {
                "pdf_name": feedback.pdf_name,
                "pdf_size": feedback.pdf_size,
                "processing_time": feedback.processing_time
            },
            "ai_analysis": feedback.ai_result,
            "user_feedback": {
                "rating": feedback.user_rating,
                "comment": feedback.user_comment,
                "rating_numeric": 1 if feedback.user_rating == "thumbs_down" else 2 if feedback.user_rating == "neutral" else 3
            },
            "model_training_data": {
                "input": {
                    "document_name": feedback.pdf_name,
                    "document_size": feedback.pdf_size,
                    "analysis_result": feedback.ai_result
                },
                "expected_output": {
                    "user_satisfaction": feedback.user_rating,
                    "feedback_note": feedback.user_comment
                },
                "quality_score": 1 if feedback.user_rating == "thumbs_down" else 2 if feedback.user_rating == "neutral" else 3
            }
        }
        
        # Save to JSON file for model fine-tuning
        feedback_file = "feedback_data.json"
        
        # Load existing feedback or create new list
        if os.path.exists(feedback_file):
            with open(feedback_file, 'r', encoding='utf-8') as f:
                all_feedback = json.load(f)
        else:
            all_feedback = []
        
        # Add new feedback
        all_feedback.append(feedback_data)
        
        # Save updated feedback
        with open(feedback_file, 'w', encoding='utf-8') as f:
            json.dump(all_feedback, f, indent=2, ensure_ascii=False)
        
        return JSONResponse(content={
            "message": "Feedback submitted successfully",
            "feedback_id": feedback_data["feedback_id"],
            "total_feedback_count": len(all_feedback)
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save feedback: {str(e)}")

@app.get("/health")
async def health_check(current_user: str = Depends(get_current_user)):
    """
    Health check endpoint to verify API is running
    """
    try:
        # Basic health check - you can add more sophisticated checks here
        return {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "service": "SCORF PDF Compliance Checker",
            "version": "1.0.0"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")

@app.post("/upload-and-check")
async def upload_and_check(
    file: UploadFile = File(...),
    record_id: str = Form("web_upload"),
    document_id: str = Form("web_document"),
    current_user: str = Depends(get_current_user)
):
    """
    Upload PDF file and check compliance - Web UI endpoint
    """
    # Validate file extension
    if not file.filename or not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed. Please upload a file with .pdf extension.")
    
    # Validate MIME type
    if file.content_type and file.content_type != 'application/pdf':
        raise HTTPException(status_code=400, detail="Invalid file type. Only PDF files are allowed.")
    
    # Read file content
    content = await file.read()
    
    # Convert to base64
    base64_content = base64.b64encode(content).decode('utf-8')
    
    # Create request object
    request = ComplianceRequest(
        record_id=record_id,
        document_id=document_id,
        base64=base64_content
    )
    
    # Call the existing compliance check function
    result = await check_compliance(request)
    
    # If successful, save transaction with actual filename and processing time
    if hasattr(result, 'body'):
        try:
            result_data = json.loads(result.body)
            if 'compliance_report' in result_data:
                # Update the transaction with actual filename and processing time
                transaction_id = result_data.get('transaction_id')
                if transaction_id:
                    # Update the transaction record
                    conn = sqlite3.connect(DATABASE_FILE)
                    cursor = conn.cursor()
                    cursor.execute('''
                        UPDATE transactions 
                        SET filename = ?, processing_time = ?
                        WHERE id = ?
                    ''', (file.filename, 0, transaction_id))  # Processing time will be updated by frontend
                    conn.commit()
                    conn.close()
        except Exception as e:
            print(f"Warning: Failed to update transaction: {e}")
    
    return result

@app.post("/check-compliance/")
async def check_compliance(request: ComplianceRequest, current_user: str = Depends(get_current_user)):
    """
    Check PDF compliance using base64 data and return SCORF compliance report
    """
    global active_requests
    
    # Check rate limiting
    if active_requests >= MAX_CONCURRENT_REQUESTS:
        raise HTTPException(status_code=429, detail="Too many concurrent requests. Please wait and try again.")
    
    active_requests += 1
    print(f"Active requests: {active_requests}/{MAX_CONCURRENT_REQUESTS}")
    
    # Decode base64 to PDF content
    import base64
    pdf_content = base64.b64decode(request.base64)
    
    # Create a temporary file
    with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_file:
        temp_file.write(pdf_content)
        temp_file_path = temp_file.name

    # Initialize variables for cleanup
    assistant = None
    uploaded_file = None
    thread = None
    
    try:
        # Create an Assistant with your detailed prompt
        assistant = client.beta.assistants.create(
            name="SCORF PDF Compliance Checker",
            instructions=(
                "You are an expert in analyzing PDF documents for SCORF Technical Proposal compliance. "
                "Follow these simple rules:\n\n"
                "OVERALL RULE: If ANY single requirement is not met, mark the entire document as NON-COMPLIANT.\n\n"
                "BASIC REQUIREMENTS:\n"
                "- Document must be a single PDF file\n"
                "- Content must be relevant and professional (no dummy data, poems, or movie scripts)\n"
                "- Technical Proposal: Maximum 8 pages, single spaced\n"
                "- Qualifications section: Maximum 4 pages, single spaced\n"
                "- Budget section: Maximum 4 pages, single spaced\n"
                "- Font: Times New Roman, size 12\n"
                "- Margins: 1 inch on all sides\n"
                "- Footer: Only company name and page number (no website links)\n\n"
                "REQUIRED SECTIONS:\n"
                "- Strategy identification and funds requested\n"
                "- Statement of need with impact data\n"
                "- Implementation plan with clear goals\n"
                "- Organization background and experience\n"
                "- Detailed budget breakdown\n"
                "- Budget justification\n\n"
                "IMPORTANT NOTES:\n"
                "- Give confidence score between 0-95 (never 100%)\n"
                "- If any section is missing or wrong, mark as non-compliant\n"
                "- Remove all source references and page numbers from your response\n"
                "- Use simple, clear language in your analysis\n\n"
                "After checking the PDF, call the generate_scorf_compliance_report function with your findings."
            ),
            model="gpt-4o", 
            tools=[
                {"type": "file_search"},
                compliance_function_schema
            ]
        )

        # Upload the PDF file
        with open(temp_file_path, "rb") as pdf_file:
            uploaded_file = client.files.create(
                file=pdf_file,
                purpose="assistants"
            )

        # Create a Thread and Attach the File with your detailed prompt
        thread = client.beta.threads.create(
            messages=[
                {
                    "role": "user",
                    "content": (
                        "Please check this PDF document for SCORF compliance:\n\n"
                        "MAIN RULE: If any requirement is not met, mark the whole document as NON-COMPLIANT.\n\n"
                        "CHECK THESE THINGS:\n"
                        "- Font: Times New Roman, size 12\n"
                        "- Margins: 1 inch on all sides\n"
                        "- Footer: Company name and page number only (no website links)\n"
                        "- Technical Proposal: 8 pages or less, single spaced\n"
                        "- Qualifications section: 4 pages or less, single spaced\n"
                        "- Budget section: 4 pages or less, single spaced\n"
                        "- Content must be professional (no dummy data, poems, or movie scripts)\n\n"
                        "REQUIRED SECTIONS TO LOOK FOR:\n"
                        "- Strategy and funding details\n"
                        "- Statement of need\n"
                        "- Implementation plan\n"
                        "- Organization background\n"
                        "- Budget breakdown\n"
                        "- Budget explanation\n\n"
                        "IMPORTANT:\n"
                        "- Give confidence score 0-95 (never 100%)\n"
                        "- Use simple, clear language in your response\n"
                        "- Remove all source references and page numbers\n"
                        "- If any section is missing or wrong, mark as non-compliant\n\n"
                        "Call the generate_scorf_compliance_report function with your results."
                    ),
                    "attachments": [
                        {
                            "file_id": uploaded_file.id,
                            "tools": [{"type": "file_search"}]
                        }
                    ]
                }
            ]
        )

        # Run the Thread
        run = client.beta.threads.runs.create(
            thread_id=thread.id,
            assistant_id=assistant.id,
            tool_choice="auto"
        )

        # Wait for completion and extract JSON
        compliance_report = None
        max_attempts = 120  # 10 minutes timeout (5 seconds per attempt)
        attempt = 0
        
        while attempt < max_attempts:
            run_status = client.beta.threads.runs.retrieve(
                thread_id=thread.id,
                run_id=run.id
            )
            
            if run_status.status == "completed":
                break
            elif run_status.status == "requires_action":
                tool_calls = run_status.required_action.submit_tool_outputs.tool_calls
                
                for tool_call in tool_calls:
                    if tool_call.function.name == "generate_scorf_compliance_report":
                        function_args = json.loads(tool_call.function.arguments)
                        compliance_report = function_args
                        
                        # Submit response to continue
                        client.beta.threads.runs.submit_tool_outputs(
                            thread_id=thread.id,
                            run_id=run.id,
                            tool_outputs=[{
                                "tool_call_id": tool_call.id,
                                "output": "Report generated."
                            }]
                        )
                break
            elif run_status.status in ["failed", "cancelled", "expired"]:
                raise HTTPException(status_code=500, detail=f"Analysis failed with status: {run_status.status}")
            
            # Use async sleep to avoid blocking the worker
            await asyncio.sleep(5)
            attempt += 1
        
        if attempt >= max_attempts:
            raise HTTPException(status_code=500, detail="Analysis timed out after 10 minutes")
        
        if compliance_report:
            # Save transaction to database
            try:
                transaction_id = save_transaction(
                    record_id=request.record_id,
                    document_id=request.document_id,
                    filename=f"document_{request.document_id}.pdf",
                    file_size=len(pdf_content),
                    processing_time=0,  # Will be updated by frontend
                    compliance_report=compliance_report,
                    pdf_content=pdf_content,
                    session_id="api_call"
                )
                compliance_report['transaction_id'] = transaction_id
            except Exception as e:
                print(f"Warning: Failed to save transaction to database: {e}")
            
            return JSONResponse(content=compliance_report)
        else:
            raise HTTPException(status_code=500, detail="Failed to generate compliance report")
            
    except Exception as e:
        print(f"Error in check_compliance: {str(e)}")
        raise HTTPException(status_code=500, detail=f"An error occurred: {str(e)}")
    
    finally:
        # Always clean up resources, even if an exception occurred
        if uploaded_file:
            try:
                client.files.delete(uploaded_file.id)
                print(f"Deleted file: {uploaded_file.id}")
            except Exception as e:
                print(f"Warning: Failed to delete file {uploaded_file.id}: {e}")
        
        if assistant:
            try:
                client.beta.assistants.delete(assistant.id)
                print(f"Deleted assistant: {assistant.id}")
            except Exception as e:
                print(f"Warning: Failed to delete assistant {assistant.id}: {e}")
        
        if thread:
            try:
                client.beta.threads.delete(thread.id)
                print(f"Deleted thread: {thread.id}")
            except Exception as e:
                print(f"Warning: Failed to delete thread {thread.id}: {e}")
        
        # Clean up temporary file
        try:
            os.unlink(temp_file_path)
        except:
            pass
        
        # Decrement active requests counter
        active_requests = max(0, active_requests - 1)
        print(f"Request completed. Active requests: {active_requests}/{MAX_CONCURRENT_REQUESTS}")

if __name__ == "__main__":
    # For development - runs with uvicorn directly
    uvicorn.run(app, host="0.0.0.0", port=8000, timeout_keep_alive=600)

# For production deployment with Gunicorn (recommended):
# gunicorn app:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000 --timeout 600 --graceful-timeout 30 --keep-alive 5
#
# The --timeout 600 (10 minutes) is critical to prevent worker timeout errors during long AI processing
# Without this, you'll see "WORKER TIMEOUT" errors after 30 seconds (Gunicorn's default)
