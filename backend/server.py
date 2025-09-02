from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException, Query
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime
import pandas as pd
import openpyxl
import json
import aiofiles
import tempfile
from io import BytesIO
import csv

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Define Models
class StatusCheck(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class StatusCheckCreate(BaseModel):
    client_name: str

class FileUploadResponse(BaseModel):
    success: bool
    message: str
    file_id: str
    sheets: Optional[List[str]] = None
    data: Optional[List[Dict[str, Any]]] = None
    total_rows: Optional[int] = None
    columns: Optional[List[str]] = None

class DataQueryParams(BaseModel):
    file_id: str
    sheet_name: Optional[str] = None
    page: int = 1
    page_size: int = 100
    search: Optional[str] = None
    sort_column: Optional[str] = None
    sort_direction: Optional[str] = "asc"

# Utility functions
def clean_dataframe(df):
    """Clean and prepare dataframe for JSON serialization"""
    # Replace NaN values with empty strings
    df = df.fillna('')
    
    # Convert all columns to string to handle mixed data types
    for col in df.columns:
        df[col] = df[col].astype(str)
        # Clean up string representations of NaN/None
        df[col] = df[col].replace(['nan', 'None', 'NaT'], '')
    
    return df

def apply_search_filter(df, search_term):
    """Apply search filter across all columns"""
    if not search_term:
        return df
    
    search_term = search_term.lower()
    mask = df.astype(str).apply(lambda x: x.str.lower().str.contains(search_term, na=False)).any(axis=1)
    return df[mask]

def apply_sorting(df, sort_column, sort_direction):
    """Apply sorting to dataframe"""
    if not sort_column or sort_column not in df.columns:
        return df
    
    ascending = sort_direction.lower() == 'asc'
    return df.sort_values(by=sort_column, ascending=ascending)

# Add your routes to the router instead of directly to app
@api_router.get("/")
async def root():
    return {"message": "File Processing SaaS API"}

@api_router.post("/upload", response_model=FileUploadResponse)
async def upload_file(file: UploadFile = File(...)):
    """Upload and process Excel or CSV file"""
    try:
        # Validate file type
        if not file.filename.lower().endswith(('.xlsx', '.xls', '.csv')):
            raise HTTPException(status_code=400, detail="Only Excel (.xlsx, .xls) and CSV files are allowed")
        
        # Validate file size (5MB limit)
        contents = await file.read()
        if len(contents) > 5 * 1024 * 1024:  # 5MB
            raise HTTPException(status_code=400, detail="File size exceeds 5MB limit")
        
        file_id = str(uuid.uuid4())
        
        # Process file based on type
        if file.filename.lower().endswith('.csv'):
            # Process CSV file
            try:
                # Try to detect encoding
                content_str = contents.decode('utf-8')
                df = pd.read_csv(BytesIO(contents.encode('utf-8')))
            except UnicodeDecodeError:
                # Try with latin-1 encoding
                content_str = contents.decode('latin-1')
                df = pd.read_csv(BytesIO(contents.encode('latin-1')))
            
            df = clean_dataframe(df)
            
            # Store in database
            file_data = {
                'file_id': file_id,
                'filename': file.filename,
                'file_type': 'csv',
                'upload_time': datetime.utcnow(),
                'sheets': ['Sheet1'],  # CSV has only one sheet
                'data': {'Sheet1': df.to_dict('records')},
                'columns': {'Sheet1': list(df.columns)},
                'total_rows': {'Sheet1': len(df)}
            }
            
            await db.uploaded_files.insert_one(file_data)
            
            return FileUploadResponse(
                success=True,
                message="CSV file processed successfully",
                file_id=file_id,
                sheets=['Sheet1'],
                data=df.to_dict('records')[:100],  # Return first 100 rows
                total_rows=len(df),
                columns=list(df.columns)
            )
            
        else:
            # Process Excel file
            workbook = openpyxl.load_workbook(BytesIO(contents), read_only=True)
            sheet_names = workbook.sheetnames
            
            all_sheets_data = {}
            all_columns = {}
            all_row_counts = {}
            
            for sheet_name in sheet_names:
                df = pd.read_excel(BytesIO(contents), sheet_name=sheet_name)
                df = clean_dataframe(df)
                
                all_sheets_data[sheet_name] = df.to_dict('records')
                all_columns[sheet_name] = list(df.columns)
                all_row_counts[sheet_name] = len(df)
            
            # Store in database
            file_data = {
                'file_id': file_id,
                'filename': file.filename,
                'file_type': 'excel',
                'upload_time': datetime.utcnow(),
                'sheets': sheet_names,
                'data': all_sheets_data,
                'columns': all_columns,
                'total_rows': all_row_counts
            }
            
            await db.uploaded_files.insert_one(file_data)
            
            # Return data for first sheet
            first_sheet = sheet_names[0]
            first_data = all_sheets_data[first_sheet][:100]  # First 100 rows
            
            return FileUploadResponse(
                success=True,
                message="Excel file processed successfully",
                file_id=file_id,
                sheets=sheet_names,
                data=first_data,
                total_rows=all_row_counts[first_sheet],
                columns=all_columns[first_sheet]
            )
    
    except Exception as e:
        logging.error(f"File processing error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")

@api_router.get("/data/{file_id}")
async def get_file_data(
    file_id: str,
    sheet_name: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=1000),
    search: Optional[str] = None,
    sort_column: Optional[str] = None,
    sort_direction: str = Query("asc", regex="^(asc|desc)$")
):
    """Get paginated, filtered, and sorted data from uploaded file"""
    try:
        file_doc = await db.uploaded_files.find_one({"file_id": file_id})
        if not file_doc:
            raise HTTPException(status_code=404, detail="File not found")
        
        # Determine which sheet to use
        if sheet_name is None:
            sheet_name = file_doc['sheets'][0]  # Use first sheet if not specified
        
        if sheet_name not in file_doc['data']:
            raise HTTPException(status_code=404, detail="Sheet not found")
        
        # Get the data and convert to DataFrame for processing
        data = file_doc['data'][sheet_name]
        df = pd.DataFrame(data)
        
        # Apply search filter
        if search:
            df = apply_search_filter(df, search)
        
        # Apply sorting
        if sort_column:
            df = apply_sorting(df, sort_column, sort_direction)
        
        # Calculate pagination
        total_rows = len(df)
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        
        paginated_data = df.iloc[start_idx:end_idx].to_dict('records')
        
        return {
            "success": True,
            "data": paginated_data,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total_rows": total_rows,
                "total_pages": (total_rows + page_size - 1) // page_size
            },
            "columns": file_doc['columns'][sheet_name],
            "sheets": file_doc['sheets']
        }
    
    except Exception as e:
        logging.error(f"Data retrieval error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error retrieving data: {str(e)}")

@api_router.get("/export/{file_id}")
async def export_file_data(
    file_id: str,
    sheet_name: Optional[str] = None,
    search: Optional[str] = None,
    sort_column: Optional[str] = None,
    sort_direction: str = Query("asc", regex="^(asc|desc)$"),
    format: str = Query("csv", regex="^(csv|xlsx)$")
):
    """Export filtered and sorted data as CSV or Excel"""
    try:
        file_doc = await db.uploaded_files.find_one({"file_id": file_id})
        if not file_doc:
            raise HTTPException(status_code=404, detail="File not found")
        
        # Determine which sheet to use
        if sheet_name is None:
            sheet_name = file_doc['sheets'][0]
        
        if sheet_name not in file_doc['data']:
            raise HTTPException(status_code=404, detail="Sheet not found")
        
        # Get the data and convert to DataFrame
        data = file_doc['data'][sheet_name]
        df = pd.DataFrame(data)
        
        # Apply search filter
        if search:
            df = apply_search_filter(df, search)
        
        # Apply sorting
        if sort_column:
            df = apply_sorting(df, sort_column, sort_direction)
        
        # Generate filename
        original_filename = file_doc['filename']
        name_part = original_filename.rsplit('.', 1)[0]
        export_filename = f"{name_part}_exported.{format}"
        
        # Create the file content
        if format == "csv":
            output = BytesIO()
            df.to_csv(output, index=False)
            output.seek(0)
            
            return StreamingResponse(
                BytesIO(output.getvalue()),
                media_type="text/csv",
                headers={"Content-Disposition": f"attachment; filename={export_filename}"}
            )
        else:  # xlsx
            output = BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name=sheet_name, index=False)
            output.seek(0)
            
            return StreamingResponse(
                BytesIO(output.getvalue()),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f"attachment; filename={export_filename}"}
            )
    
    except Exception as e:
        logging.error(f"Export error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error exporting data: {str(e)}")

# Legacy routes (keeping for compatibility)
@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.dict()
    status_obj = StatusCheck(**status_dict)
    _ = await db.status_checks.insert_one(status_obj.dict())
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find().to_list(1000)
    return [StatusCheck(**status_check) for status_check in status_checks]

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()