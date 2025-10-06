from openai import AzureOpenAI
import sys
import os
import json
from dotenv import load_dotenv

# Ensure stdout can handle Unicode on Windows consoles
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# Load environment variables
load_dotenv()

# Initialize the Azure OpenAI client
client = AzureOpenAI(
    azure_endpoint="https://ucii-dev-sweden-acs-ai-api.openai.azure.com/",
    api_key="9QBOQUliO84SCIsh56X1ibG2zoaN7UNOojQ6btSkm4tckZ2RVVN5JQQJ99BGACfhMk5XJ3w3AAABACOGGyDU",
    api_version="2025-03-01-preview"
)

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
                        }
                    },
                    "required": ["font_style_and_size", "margins", "footer", "technical_proposal_length", 
                               "qualifications_length", "budget_length", "content_structure", "overall_compliance"],
                    "additionalProperties": False
                }
            },
            "required": ["compliance_report"],
            "additionalProperties": False
        },
        "strict": True
    }
}

# Create an Assistant with your detailed prompt
assistant = client.beta.assistants.create(
    name="SCORF PDF Compliance Checker",
    instructions=(
        "You are an expert in analyzing PDF documents for compliance with SCORF Technical Proposal requirements. "
        "Based on the provided SCORF guidelines:\n"
        "- All proposals must be submitted as a single PDF.\n"
        "Make sure the content of each section has relevance to the section , it should not contain any type of dummy data , poems or garbage data like movie script. mark it as non compliant if it has poems , songs or such kind of data . "
        "- Technical Proposal must be no longer than 8 pages, single spaced.\n"
        "- For Discretionary Subfund: Qualifications and Experience no longer than 4 pages, single spaced; Budget and Budget Narrative no longer than 4 pages, single spaced.\n"
        "- Font must be Times New Roman, size 12.\n"
        "- Margins must be 1 inch.\n"
        "- Organization name and page number must be in the footer.\n"
        "- Restate each required item and provide responses immediately thereafter.\n"
        "- For Guaranteed Political Subdivision Subfund: Include identification of strategy, funds requested, carry-over for continuations, interest accounting, vendor number, and authorizations if applicable.\n"
        "- For Discretionary Subfund (New): Include Statement of Need (impact data, geographic area, existing efforts, leveraged funding, other grants, special needs), Plan to Implement (strategy description, SMART goals, performance measurement, partnerships, barriers, timeline).\n"
        "- Qualifications and Experience: Organization background, board members, experience, key personnel, legal statements.\n"
        "- Budget: Categories like Personnel, Contractual, Supplies, Training, Other (up to 5% Admin, detail Indirect).\n"
        "- Budget Narrative: Justification for expenses.\n"
        "- For Continuation: Similar to new but with progress reports, changes, accomplishments, difficulties, milestones, sustainability.\n"
        "After analyzing the uploaded PDF for compliance with these rules, call the generate_scorf_compliance_report function with your detailed findings."
    ),
    model="gpt-4o",
    tools=[
        {"type": "file_search"},
        compliance_function_schema
    ]
)

# Upload the PDF file
with open("Proposal-WRONG_Content_Moviescript_Qualifications-10thpage.pdf", "rb") as file:
    uploaded_file = client.files.create(
        file=file,
        purpose="assistants"
    )

# Create a Thread and Attach the File with your detailed prompt
thread = client.beta.threads.create(
    messages=[
        {
            "role": "user",
            "content": (
                "Analyze the uploaded PDF for compliance with SCORF Technical Proposal requirements:\n"
                "Make sure the content of each section has relevance to the section , it should not contain any type of dummy data , poems or garbage data like movie script. mark it as non compliant if it has poems , songs or such kind of data . "
                "- Font: Times New Roman, size 12\n"
                "- Margins: 1 inch\n"
                "- Footer: Organization name and page number\n"
                "- Technical Proposal: <= 8 pages, single spaced\n"
                "- Qualifications and Experience: <= 4 pages (Discretionary)\n"
                "- Budget and Budget Narrative: <= 4 pages (Discretionary)\n"
                "- Structure: Restate items and respond; include all mandatory sections (e.g., Strategy ID, Funds Requested, Statement of Need, SMART Goals, Budget Categories).\n"
                "Call the generate_scorf_compliance_report function with your compliance analysis."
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
while True:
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
                
                # Print ONLY the JSON - no extra text
                print(json.dumps(function_args, indent=2))
                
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
        break

# Clean up
try:
    client.files.delete(uploaded_file.id)
    client.beta.assistants.delete(assistant.id)
except:
    pass