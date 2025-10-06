#!/usr/bin/env python3
"""
PDF to API Test Payload Generator
This script reads a PDF file from the root directory and generates the request payload
for testing the SCORF PDF Compliance Checker API in Postman.
"""

import base64
import json
import os
import sys
from pathlib import Path

def find_pdf_files():
    """Find all PDF files in the current directory"""
    current_dir = Path(".")
    pdf_files = list(current_dir.glob("*.pdf"))
    
    if not pdf_files:
        print("❌ No PDF files found in the current directory")
        print("Please place a PDF file in the same directory as this script")
        return []
    
    return pdf_files

def pdf_to_base64(pdf_path):
    """Convert PDF file to base64 string"""
    try:
        with open(pdf_path, "rb") as pdf_file:
            pdf_content = pdf_file.read()
            base64_string = base64.b64encode(pdf_content).decode('utf-8')
            return base64_string
    except Exception as e:
        print(f"❌ Error reading PDF file: {e}")
        return None

def generate_payload(record_id, document_id, base64_data):
    """Generate the API request payload"""
    payload = {
        "record_id": record_id,
        "document_id": document_id,
        "base64": base64_data
    }
    return payload

def save_payload_to_file(payload, filename="postman_payload.json"):
    """Save the payload to a JSON file"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        print(f"✅ Payload saved to: {filename}")
    except Exception as e:
        print(f"❌ Error saving payload: {e}")

def main():
    print("🔍 PDF to API Test Payload Generator")
    print("=" * 50)
    
    # Find PDF files
    pdf_files = find_pdf_files()
    if not pdf_files:
        return
    
    # Display available PDF files
    print(f"\n📄 Found {len(pdf_files)} PDF file(s):")
    for i, pdf_file in enumerate(pdf_files, 1):
        file_size = pdf_file.stat().st_size
        print(f"  {i}. {pdf_file.name} ({file_size:,} bytes)")
    
    # Select PDF file
    if len(pdf_files) == 1:
        selected_pdf = pdf_files[0]
        print(f"\n📋 Using: {selected_pdf.name}")
    else:
        while True:
            try:
                choice = int(input(f"\nSelect PDF file (1-{len(pdf_files)}): "))
                if 1 <= choice <= len(pdf_files):
                    selected_pdf = pdf_files[choice - 1]
                    break
                else:
                    print("❌ Invalid choice. Please enter a number between 1 and", len(pdf_files))
            except ValueError:
                print("❌ Please enter a valid number")
    
    # Get record and document IDs
    print(f"\n📝 Enter test data:")
    record_id = input("Record ID (or press Enter for default 'REC-2024-001'): ").strip()
    if not record_id:
        record_id = "REC-2024-001"
    
    document_id = input("Document ID (or press Enter for default 'DOC-2024-001'): ").strip()
    if not document_id:
        document_id = "DOC-2024-001"
    
    print(f"\n🔄 Converting PDF to base64...")
    
    # Convert PDF to base64
    base64_data = pdf_to_base64(selected_pdf)
    if not base64_data:
        return
    
    print(f"✅ PDF converted successfully")
    print(f"📊 Base64 length: {len(base64_data):,} characters")
    
    # Generate payload
    payload = generate_payload(record_id, document_id, base64_data)
    
    # Display payload info
    print(f"\n📋 Generated Payload:")
    print(f"  Record ID: {record_id}")
    print(f"  Document ID: {document_id}")
    print(f"  Base64 length: {len(base64_data):,} characters")
    
    # Save to file
    save_payload_to_file(payload)
    
    # Display Postman instructions
    print(f"\n🚀 Postman Setup Instructions:")
    print(f"  1. Open Postman")
    print(f"  2. Create a new POST request")
    print(f"  3. URL: https://scorf-v3-llm-based-evc4h3bycndchnhr.eastus2-01.azurewebsites.net/check-compliance/")
    print(f"  4. Headers: Content-Type: application/json")
    print(f"  5. Body: raw (JSON)")
    print(f"  6. Copy the content from postman_payload.json")
    print(f"  7. Send the request!")
    
    # Display sample payload (truncated for readability)
    print(f"\n📄 Sample Payload (first 100 chars of base64):")
    sample_payload = {
        "record_id": record_id,
        "document_id": document_id,
        "base64": base64_data[:100] + "..." if len(base64_data) > 100 else base64_data
    }
    print(json.dumps(sample_payload, indent=2))
    
    if len(base64_data) > 100:
        print(f"  ... (truncated, full payload saved to postman_payload.json)")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n\n👋 Script interrupted by user")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        sys.exit(1)
