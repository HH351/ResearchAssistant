#!/usr/bin/env python3
"""Test script to diagnose backend API issues"""
import sys
import traceback
from database import SessionLocal
from models import Paper
from routers.papers_router import format_paper_response

try:
    # Create database session
    db = SessionLocal()

    # Get the paper
    paper_id = "5e1bc372-99d7-4f48-bf51-15212d523ea9"
    paper = db.query(Paper).filter(Paper.id == paper_id).first()

    if not paper:
        print(f"Paper {paper_id} not found")
        sys.exit(1)

    print("Paper found:")
    print(f"  ID: {paper.id}")
    print(f"  Title: {paper.title}")
    print(f"  PDF URL: {paper.pdf_url}")
    print(f"  PDF File Path: {paper.pdf_file_path}")
    print(f"  Authors type: {type(paper.authors)}")
    print(f"  Authors: {paper.authors}")

    # Try to format the response
    print("\nAttempting to format response...")
    response = format_paper_response(paper)

    print("\nFormatted response:")
    print(f"  has_pdf: {response.get('has_pdf')}")
    print(f"  pdf_source_type: {response.get('pdf_source_type')}")
    print(f"  effective_pdf_url: {response.get('effective_pdf_url')}")
    print(f"  authors: {response.get('authors')}")

    print("\nFull response keys:")
    for key in response.keys():
        print(f"  - {key}")

    print("\nSUCCESS: Response formatted without errors")

except Exception as e:
    print(f"\nERROR: {e}")
    print("\nTraceback:")
    traceback.print_exc()
    sys.exit(1)
finally:
    if 'db' in locals():
        db.close()
