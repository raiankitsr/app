import requests
import sys
import os
import tempfile
import pandas as pd
from datetime import datetime
import json

class FileUploadAPITester:
    def __init__(self, base_url="https://tabular-data-app.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.uploaded_file_id = None

    def log_test(self, name, success, message=""):
        """Log test results"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name}: PASSED {message}")
        else:
            print(f"❌ {name}: FAILED {message}")
        return success

    def create_test_csv(self):
        """Create a test CSV file"""
        data = {
            'Name': ['John Doe', 'Jane Smith', 'Bob Johnson', 'Alice Brown', 'Charlie Wilson'],
            'Age': [25, 30, 35, 28, 42],
            'City': ['New York', 'Los Angeles', 'Chicago', 'Houston', 'Phoenix'],
            'Salary': [50000, 75000, 60000, 55000, 80000],
            'Department': ['IT', 'HR', 'Finance', 'IT', 'Marketing']
        }
        df = pd.DataFrame(data)
        
        temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False)
        df.to_csv(temp_file.name, index=False)
        temp_file.close()
        return temp_file.name

    def create_test_excel(self):
        """Create a test Excel file with multiple sheets"""
        # Sheet 1
        data1 = {
            'Product': ['Laptop', 'Mouse', 'Keyboard', 'Monitor', 'Headphones'],
            'Price': [999.99, 25.50, 75.00, 299.99, 150.00],
            'Stock': [10, 50, 30, 15, 25],
            'Category': ['Electronics', 'Accessories', 'Accessories', 'Electronics', 'Audio']
        }
        
        # Sheet 2
        data2 = {
            'Order_ID': [1001, 1002, 1003, 1004, 1005],
            'Customer': ['Alice', 'Bob', 'Charlie', 'Diana', 'Eve'],
            'Amount': [1299.99, 100.50, 374.99, 225.00, 899.99],
            'Status': ['Shipped', 'Pending', 'Delivered', 'Processing', 'Shipped']
        }
        
        temp_file = tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False)
        temp_file.close()
        
        with pd.ExcelWriter(temp_file.name, engine='openpyxl') as writer:
            pd.DataFrame(data1).to_excel(writer, sheet_name='Products', index=False)
            pd.DataFrame(data2).to_excel(writer, sheet_name='Orders', index=False)
        
        return temp_file.name

    def create_large_csv(self):
        """Create a large CSV file (over 5MB) for size limit testing"""
        # Create a large dataset
        data = []
        for i in range(100000):  # This should create a file > 5MB
            data.append({
                'ID': i,
                'Name': f'User_{i}',
                'Email': f'user_{i}@example.com',
                'Description': f'This is a long description for user {i} ' * 10,
                'Data': f'Some random data {i}' * 20
            })
        
        df = pd.DataFrame(data)
        temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False)
        df.to_csv(temp_file.name, index=False)
        temp_file.close()
        return temp_file.name

    def test_api_root(self):
        """Test API root endpoint"""
        try:
            response = requests.get(f"{self.api_url}/")
            success = response.status_code == 200
            message = f"Status: {response.status_code}"
            if success:
                data = response.json()
                message += f", Response: {data.get('message', 'No message')}"
            return self.log_test("API Root", success, message)
        except Exception as e:
            return self.log_test("API Root", False, f"Error: {str(e)}")

    def test_csv_upload(self):
        """Test CSV file upload"""
        csv_file = self.create_test_csv()
        try:
            with open(csv_file, 'rb') as f:
                files = {'file': ('test.csv', f, 'text/csv')}
                response = requests.post(f"{self.api_url}/upload", files=files)
            
            success = response.status_code == 200
            message = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                if data.get('success'):
                    self.uploaded_file_id = data.get('file_id')
                    message += f", File ID: {self.uploaded_file_id}, Rows: {data.get('total_rows')}"
                else:
                    success = False
                    message += f", Error: {data.get('message')}"
            else:
                try:
                    error_data = response.json()
                    message += f", Error: {error_data.get('detail', 'Unknown error')}"
                except:
                    message += f", Raw response: {response.text[:200]}"
            
            return self.log_test("CSV Upload", success, message)
        except Exception as e:
            return self.log_test("CSV Upload", False, f"Error: {str(e)}")
        finally:
            os.unlink(csv_file)

    def test_excel_upload(self):
        """Test Excel file upload"""
        excel_file = self.create_test_excel()
        try:
            with open(excel_file, 'rb') as f:
                files = {'file': ('test.xlsx', f, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')}
                response = requests.post(f"{self.api_url}/upload", files=files)
            
            success = response.status_code == 200
            message = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                if data.get('success'):
                    sheets = data.get('sheets', [])
                    message += f", Sheets: {sheets}, Rows: {data.get('total_rows')}"
                else:
                    success = False
                    message += f", Error: {data.get('message')}"
            else:
                try:
                    error_data = response.json()
                    message += f", Error: {error_data.get('detail', 'Unknown error')}"
                except:
                    message += f", Raw response: {response.text[:200]}"
            
            return self.log_test("Excel Upload", success, message)
        except Exception as e:
            return self.log_test("Excel Upload", False, f"Error: {str(e)}")
        finally:
            os.unlink(excel_file)

    def test_invalid_file_type(self):
        """Test upload with invalid file type"""
        try:
            # Create a text file
            temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False)
            temp_file.write("This is not a valid file type")
            temp_file.close()
            
            with open(temp_file.name, 'rb') as f:
                files = {'file': ('test.txt', f, 'text/plain')}
                response = requests.post(f"{self.api_url}/upload", files=files)
            
            # Should return 400 for invalid file type
            success = response.status_code == 400
            message = f"Status: {response.status_code}"
            
            if response.status_code == 400:
                try:
                    error_data = response.json()
                    message += f", Error: {error_data.get('detail', 'Unknown error')}"
                except:
                    pass
            
            return self.log_test("Invalid File Type", success, message)
        except Exception as e:
            return self.log_test("Invalid File Type", False, f"Error: {str(e)}")
        finally:
            os.unlink(temp_file.name)

    def test_large_file_upload(self):
        """Test upload with file size over limit"""
        large_file = self.create_large_csv()
        try:
            file_size = os.path.getsize(large_file)
            print(f"   Large file size: {file_size / (1024*1024):.2f} MB")
            
            with open(large_file, 'rb') as f:
                files = {'file': ('large_test.csv', f, 'text/csv')}
                response = requests.post(f"{self.api_url}/upload", files=files)
            
            # Should return 400 for file too large
            success = response.status_code == 400
            message = f"Status: {response.status_code}"
            
            if response.status_code == 400:
                try:
                    error_data = response.json()
                    message += f", Error: {error_data.get('detail', 'Unknown error')}"
                except:
                    pass
            
            return self.log_test("Large File Upload", success, message)
        except Exception as e:
            return self.log_test("Large File Upload", False, f"Error: {str(e)}")
        finally:
            os.unlink(large_file)

    def test_data_retrieval(self):
        """Test data retrieval endpoint"""
        if not self.uploaded_file_id:
            return self.log_test("Data Retrieval", False, "No uploaded file ID available")
        
        try:
            response = requests.get(f"{self.api_url}/data/{self.uploaded_file_id}")
            success = response.status_code == 200
            message = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                if data.get('success'):
                    pagination = data.get('pagination', {})
                    message += f", Rows returned: {len(data.get('data', []))}, Total: {pagination.get('total_rows', 0)}"
                else:
                    success = False
                    message += f", Error: {data.get('message')}"
            
            return self.log_test("Data Retrieval", success, message)
        except Exception as e:
            return self.log_test("Data Retrieval", False, f"Error: {str(e)}")

    def test_data_pagination(self):
        """Test data retrieval with pagination"""
        if not self.uploaded_file_id:
            return self.log_test("Data Pagination", False, "No uploaded file ID available")
        
        try:
            params = {'page': 2, 'page_size': 2}
            response = requests.get(f"{self.api_url}/data/{self.uploaded_file_id}", params=params)
            success = response.status_code == 200
            message = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                if data.get('success'):
                    pagination = data.get('pagination', {})
                    message += f", Page: {pagination.get('page')}, Size: {len(data.get('data', []))}"
                else:
                    success = False
                    message += f", Error: {data.get('message')}"
            
            return self.log_test("Data Pagination", success, message)
        except Exception as e:
            return self.log_test("Data Pagination", False, f"Error: {str(e)}")

    def test_data_search(self):
        """Test data retrieval with search"""
        if not self.uploaded_file_id:
            return self.log_test("Data Search", False, "No uploaded file ID available")
        
        try:
            params = {'search': 'John'}
            response = requests.get(f"{self.api_url}/data/{self.uploaded_file_id}", params=params)
            success = response.status_code == 200
            message = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                if data.get('success'):
                    results = data.get('data', [])
                    message += f", Search results: {len(results)} rows"
                else:
                    success = False
                    message += f", Error: {data.get('message')}"
            
            return self.log_test("Data Search", success, message)
        except Exception as e:
            return self.log_test("Data Search", False, f"Error: {str(e)}")

    def test_data_sorting(self):
        """Test data retrieval with sorting"""
        if not self.uploaded_file_id:
            return self.log_test("Data Sorting", False, "No uploaded file ID available")
        
        try:
            params = {'sort_column': 'Age', 'sort_direction': 'desc'}
            response = requests.get(f"{self.api_url}/data/{self.uploaded_file_id}", params=params)
            success = response.status_code == 200
            message = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                if data.get('success'):
                    results = data.get('data', [])
                    message += f", Sorted results: {len(results)} rows"
                    if results:
                        first_age = results[0].get('Age', 'N/A')
                        message += f", First age: {first_age}"
                else:
                    success = False
                    message += f", Error: {data.get('message')}"
            
            return self.log_test("Data Sorting", success, message)
        except Exception as e:
            return self.log_test("Data Sorting", False, f"Error: {str(e)}")

    def test_csv_export(self):
        """Test CSV export"""
        if not self.uploaded_file_id:
            return self.log_test("CSV Export", False, "No uploaded file ID available")
        
        try:
            params = {'format': 'csv'}
            response = requests.get(f"{self.api_url}/export/{self.uploaded_file_id}", params=params)
            success = response.status_code == 200
            message = f"Status: {response.status_code}"
            
            if success:
                content_type = response.headers.get('content-type', '')
                content_length = len(response.content)
                message += f", Content-Type: {content_type}, Size: {content_length} bytes"
            
            return self.log_test("CSV Export", success, message)
        except Exception as e:
            return self.log_test("CSV Export", False, f"Error: {str(e)}")

    def test_excel_export(self):
        """Test Excel export"""
        if not self.uploaded_file_id:
            return self.log_test("Excel Export", False, "No uploaded file ID available")
        
        try:
            params = {'format': 'xlsx'}
            response = requests.get(f"{self.api_url}/export/{self.uploaded_file_id}", params=params)
            success = response.status_code == 200
            message = f"Status: {response.status_code}"
            
            if success:
                content_type = response.headers.get('content-type', '')
                content_length = len(response.content)
                message += f", Content-Type: {content_type}, Size: {content_length} bytes"
            
            return self.log_test("Excel Export", success, message)
        except Exception as e:
            return self.log_test("Excel Export", False, f"Error: {str(e)}")

    def test_nonexistent_file(self):
        """Test accessing non-existent file"""
        try:
            fake_id = "nonexistent-file-id"
            response = requests.get(f"{self.api_url}/data/{fake_id}")
            success = response.status_code == 404
            message = f"Status: {response.status_code}"
            
            return self.log_test("Non-existent File", success, message)
        except Exception as e:
            return self.log_test("Non-existent File", False, f"Error: {str(e)}")

def main():
    print("🚀 Starting File Upload API Tests")
    print("=" * 50)
    
    tester = FileUploadAPITester()
    
    # Run all tests
    print("\n📡 Testing API Connectivity...")
    tester.test_api_root()
    
    print("\n📁 Testing File Upload...")
    tester.test_csv_upload()
    tester.test_excel_upload()
    
    print("\n🚫 Testing File Validation...")
    tester.test_invalid_file_type()
    tester.test_large_file_upload()
    
    print("\n📊 Testing Data Retrieval...")
    tester.test_data_retrieval()
    tester.test_data_pagination()
    tester.test_data_search()
    tester.test_data_sorting()
    
    print("\n💾 Testing Export Functionality...")
    tester.test_csv_export()
    tester.test_excel_export()
    
    print("\n🔍 Testing Error Handling...")
    tester.test_nonexistent_file()
    
    # Print summary
    print("\n" + "=" * 50)
    print(f"📊 Test Summary: {tester.tests_passed}/{tester.tests_run} tests passed")
    
    if tester.tests_passed == tester.tests_run:
        print("🎉 All tests passed!")
        return 0
    else:
        print(f"❌ {tester.tests_run - tester.tests_passed} tests failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())