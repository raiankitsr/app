import React, { useState, useEffect, useCallback, useMemo } from 'react';
import axios from 'axios';
import { Upload, FileSpreadsheet, Search, Download, Eye, EyeOff, ChevronDown, ChevronUp, ArrowUpDown, Loader2, AlertCircle, CheckCircle } from 'lucide-react';
import { Button } from './components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './components/ui/card';
import { Input } from './components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from './components/ui/select';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from './components/ui/table';
import { Badge } from './components/ui/badge';
import { Separator } from './components/ui/separator';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './components/ui/tabs';
import { toast } from 'sonner';
import { Toaster } from './components/ui/sonner';
import './App.css';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

function App() {
  const [isDragOver, setIsDragOver] = useState(false);
  const [uploadedFile, setUploadedFile] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [data, setData] = useState([]);
  const [columns, setColumns] = useState([]);
  const [sheets, setSheets] = useState([]);
  const [currentSheet, setCurrentSheet] = useState('');
  const [pagination, setPagination] = useState({
    page: 1,
    page_size: 100,
    total_rows: 0,
    total_pages: 0
  });
  const [searchTerm, setSearchTerm] = useState('');
  const [sortColumn, setSortColumn] = useState('');
  const [sortDirection, setSortDirection] = useState('asc');
  const [hiddenColumns, setHiddenColumns] = useState(new Set());
  const [isExporting, setIsExporting] = useState(false);

  const handleDragOver = useCallback((e) => {
    e.preventDefault();
    setIsDragOver(true);
  }, []);

  const handleDragLeave = useCallback((e) => {
    e.preventDefault();
    setIsDragOver(false);
  }, []);

  const handleDrop = useCallback((e) => {
    e.preventDefault();
    setIsDragOver(false);
    const files = Array.from(e.dataTransfer.files);
    if (files.length > 0) {
      handleFileUpload(files[0]);
    }
  }, []);

  const handleFileSelect = useCallback((e) => {
    const files = Array.from(e.target.files);
    if (files.length > 0) {
      handleFileUpload(files[0]);
    }
  }, []);

  const handleFileUpload = async (file) => {
    if (!file) return;

    // Validate file type
    const allowedTypes = ['.xlsx', '.xls', '.csv'];
    const fileExtension = '.' + file.name.split('.').pop().toLowerCase();
    if (!allowedTypes.includes(fileExtension)) {
      toast.error('Invalid file type. Please upload Excel (.xlsx, .xls) or CSV files only.');
      return;
    }

    // Validate file size (5MB)
    if (file.size > 5 * 1024 * 1024) {
      toast.error('File size exceeds 5MB limit.');
      return;
    }

    setIsLoading(true);
    
    try {
      const formData = new FormData();
      formData.append('file', file);

      const response = await axios.post(`${API}/upload`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      if (response.data.success) {
        setUploadedFile({
          id: response.data.file_id,
          name: file.name,
          type: fileExtension
        });
        setSheets(response.data.sheets || []);
        setCurrentSheet(response.data.sheets?.[0] || '');
        setData(response.data.data || []);
        setColumns(response.data.columns || []);
        setPagination(prev => ({
          ...prev,
          total_rows: response.data.total_rows || 0,
          page: 1
        }));
        setHiddenColumns(new Set());
        
        toast.success(`File uploaded successfully! Found ${response.data.total_rows} rows.`);
      }
    } catch (error) {
      console.error('Upload error:', error);
      toast.error(error.response?.data?.detail || 'Failed to upload file. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  const fetchData = useCallback(async (page = 1, sheet = currentSheet, search = searchTerm, sort_col = sortColumn, sort_dir = sortDirection) => {
    if (!uploadedFile) return;

    setIsLoading(true);
    try {
      const params = {
        page,
        page_size: pagination.page_size,
        ...(sheet && { sheet_name: sheet }),
        ...(search && { search }),
        ...(sort_col && { sort_column: sort_col, sort_direction: sort_dir })
      };

      const response = await axios.get(`${API}/data/${uploadedFile.id}`, { params });

      if (response.data.success) {
        setData(response.data.data);
        setPagination(response.data.pagination);
        setColumns(response.data.columns);
        setSheets(response.data.sheets);
      }
    } catch (error) {
      console.error('Data fetch error:', error);
      toast.error('Failed to fetch data. Please try again.');
    } finally {
      setIsLoading(false);
    }
  }, [uploadedFile, currentSheet, searchTerm, sortColumn, sortDirection, pagination.page_size]);

  const handleSheetChange = (sheet) => {
    setCurrentSheet(sheet);
    setSortColumn('');
    setSortDirection('asc');
    setSearchTerm('');
    setPagination(prev => ({ ...prev, page: 1 }));
  };

  const handleSearch = useCallback((term) => {
    setSearchTerm(term);
    setPagination(prev => ({ ...prev, page: 1 }));
  }, []);

  const handleSort = (column) => {
    let newDirection = 'asc';
    if (sortColumn === column && sortDirection === 'asc') {
      newDirection = 'desc';
    }
    setSortColumn(column);
    setSortDirection(newDirection);
    setPagination(prev => ({ ...prev, page: 1 }));
  };

  const toggleColumnVisibility = (column) => {
    setHiddenColumns(prev => {
      const newSet = new Set(prev);
      if (newSet.has(column)) {
        newSet.delete(column);
      } else {
        newSet.add(column);
      }
      return newSet;
    });
  };

  const handleExport = async (format) => {
    if (!uploadedFile) return;

    setIsExporting(true);
    try {
      const params = {
        format,
        ...(currentSheet && { sheet_name: currentSheet }),
        ...(searchTerm && { search: searchTerm }),
        ...(sortColumn && { sort_column: sortColumn, sort_direction: sortDirection })
      };

      const response = await axios.get(`${API}/export/${uploadedFile.id}`, {
        params,
        responseType: 'blob'
      });

      // Create download link
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      
      const filename = `${uploadedFile.name.split('.')[0]}_exported.${format}`;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);

      toast.success(`File exported as ${format.toUpperCase()}`);
    } catch (error) {
      console.error('Export error:', error);
      toast.error('Failed to export file. Please try again.');
    } finally {
      setIsExporting(false);
    }
  };

  // Effect for data fetching
  useEffect(() => {
    if (uploadedFile && currentSheet) {
      fetchData(pagination.page, currentSheet, searchTerm, sortColumn, sortDirection);
    }
  }, [pagination.page, currentSheet, searchTerm, sortColumn, sortDirection]);

  const visibleColumns = useMemo(() => 
    columns.filter(col => !hiddenColumns.has(col)), 
    [columns, hiddenColumns]
  );

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-100">
      <Toaster position="top-right" />
      
      {/* Header */}
      <div className="bg-white/80 backdrop-blur-sm border-b sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="bg-gradient-to-r from-blue-600 to-indigo-600 p-2 rounded-lg">
                <FileSpreadsheet className="h-6 w-6 text-white" />
              </div>
              <div>
                <h1 className="text-2xl font-bold text-gray-900">DataTable Pro</h1>
                <p className="text-sm text-gray-600">Upload, analyze, and export your data</p>
              </div>
            </div>
            
            {uploadedFile && (
              <div className="flex items-center space-x-2">
                <Badge variant="outline" className="text-sm">
                  {uploadedFile.name}
                </Badge>
                <Badge variant="secondary">
                  {pagination.total_rows} rows
                </Badge>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-6 py-8">
        {!uploadedFile ? (
          /* Upload Section */
          <Card className="max-w-2xl mx-auto">
            <CardHeader className="text-center">
              <CardTitle className="text-3xl font-bold bg-gradient-to-r from-blue-600 to-indigo-600 bg-clip-text text-transparent">
                Upload Your Data
              </CardTitle>
              <CardDescription className="text-lg">
                Drag and drop your Excel or CSV file, or click to browse
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div
                className={`border-2 border-dashed rounded-xl p-12 text-center transition-all duration-200 ${
                  isDragOver
                    ? 'border-blue-400 bg-blue-50 scale-105'
                    : 'border-gray-300 hover:border-blue-400 hover:bg-gray-50'
                }`}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
              >
                {isLoading ? (
                  <div className="space-y-4">
                    <Loader2 className="h-12 w-12 text-blue-600 animate-spin mx-auto" />
                    <p className="text-lg font-medium text-gray-700">Processing your file...</p>
                  </div>
                ) : (
                  <div className="space-y-6">
                    <Upload className="h-16 w-16 text-gray-400 mx-auto" />
                    <div>
                      <p className="text-xl font-semibold text-gray-700 mb-2">
                        Drop your file here, or click to select
                      </p>
                      <p className="text-gray-500">
                        Supports Excel (.xlsx, .xls) and CSV files up to 5MB
                      </p>
                    </div>
                    <input
                      type="file"
                      accept=".xlsx,.xls,.csv"
                      onChange={handleFileSelect}
                      className="hidden"
                      id="file-upload"
                    />
                    <label htmlFor="file-upload">
                      <Button size="lg" className="cursor-pointer">
                        Choose File
                      </Button>
                    </label>
                  </div>
                )}
              </div>
            </CardContent>
          </Card>
        ) : (
          /* Data Display Section */
          <div className="space-y-6">
            {/* Controls */}
            <Card>
              <CardContent className="p-6">
                <div className="flex flex-col lg:flex-row gap-4 items-start lg:items-center justify-between">
                  <div className="flex flex-col sm:flex-row gap-4 items-start sm:items-center">
                    {/* Sheet Selection */}
                    {sheets.length > 1 && (
                      <div className="space-y-2">
                        <label className="text-sm font-medium text-gray-700">Sheet:</label>
                        <Select value={currentSheet} onValueChange={handleSheetChange}>
                          <SelectTrigger className="w-48">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            {sheets.map((sheet) => (
                              <SelectItem key={sheet} value={sheet}>
                                {sheet}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </div>
                    )}

                    {/* Search */}
                    <div className="space-y-2">
                      <label className="text-sm font-medium text-gray-700">Search:</label>
                      <div className="relative">
                        <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400 h-4 w-4" />
                        <Input
                          placeholder="Search across all columns..."
                          value={searchTerm}
                          onChange={(e) => handleSearch(e.target.value)}
                          className="pl-10 w-64"
                        />
                      </div>
                    </div>
                  </div>

                  <div className="flex gap-2">
                    {/* Column Visibility */}
                    <Select>
                      <SelectTrigger className="w-48">
                        <Eye className="h-4 w-4" />
                        <span>Show/Hide Columns</span>
                      </SelectTrigger>
                      <SelectContent>
                        {columns.map((column) => (
                          <div key={column} className="flex items-center space-x-2 px-2 py-1">
                            <input
                              type="checkbox"
                              checked={!hiddenColumns.has(column)}
                              onChange={() => toggleColumnVisibility(column)}
                              className="rounded border-gray-300"
                            />
                            <span className="text-sm">{column}</span>
                          </div>
                        ))}
                      </SelectContent>
                    </Select>

                    {/* Export */}
                    <Select onValueChange={handleExport}>
                      <SelectTrigger className="w-32">
                        <Download className="h-4 w-4" />
                        <span>Export</span>
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="csv">Export CSV</SelectItem>
                        <SelectItem value="xlsx">Export Excel</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>
              </CardContent>
            </Card>

            {/* Data Table */}
            <Card>
              <CardContent className="p-0">
                {isLoading ? (
                  <div className="flex items-center justify-center py-12">
                    <Loader2 className="h-8 w-8 animate-spin text-blue-600" />
                    <span className="ml-2 text-gray-600">Loading data...</span>
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <Table>
                      <TableHeader>
                        <TableRow className="bg-gray-50">
                          {visibleColumns.map((column) => (
                            <TableHead
                              key={column}
                              className="font-semibold text-gray-700 cursor-pointer hover:bg-gray-100"
                              onClick={() => handleSort(column)}
                            >
                              <div className="flex items-center space-x-1">
                                <span>{column}</span>
                                {sortColumn === column ? (
                                  sortDirection === 'asc' ? (
                                    <ChevronUp className="h-4 w-4" />
                                  ) : (
                                    <ChevronDown className="h-4 w-4" />
                                  )
                                ) : (
                                  <ArrowUpDown className="h-4 w-4 opacity-50" />
                                )}
                              </div>
                            </TableHead>
                          ))}
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {data.map((row, index) => (
                          <TableRow key={index} className="hover:bg-gray-50">
                            {visibleColumns.map((column) => (
                              <TableCell key={column} className="text-sm">
                                {row[column] || ''}
                              </TableCell>
                            ))}
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Pagination */}
            {pagination.total_pages > 1 && (
              <Card>
                <CardContent className="p-4">
                  <div className="flex items-center justify-between">
                    <div className="text-sm text-gray-600">
                      Showing {((pagination.page - 1) * pagination.page_size) + 1} to{' '}
                      {Math.min(pagination.page * pagination.page_size, pagination.total_rows)} of{' '}
                      {pagination.total_rows} rows
                    </div>
                    
                    <div className="flex space-x-2">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => setPagination(prev => ({ ...prev, page: prev.page - 1 }))}
                        disabled={pagination.page === 1}
                      >
                        Previous
                      </Button>
                      
                      <span className="px-3 py-2 text-sm">
                        Page {pagination.page} of {pagination.total_pages}
                      </span>
                      
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => setPagination(prev => ({ ...prev, page: prev.page + 1 }))}
                        disabled={pagination.page === pagination.total_pages}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export default App;