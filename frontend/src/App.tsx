import React, { useState, useEffect } from 'react';
import './App.css';
import { FileUpload } from './components/FileUpload';
import { ChatInterface } from './components/ChatInterface';
import { DocumentList } from './components/DocumentList';
import { api } from './api';

interface UploadedFile {
  file_id: string;
  filename: string;
  status: string;
  message?: string;
}

function App() {
  const [uploadedFiles, setUploadedFiles] = useState<UploadedFile[]>([]);
  const [isConnected, setIsConnected] = useState<boolean>(false);

  useEffect(() => {
    // Check API connection on startup
    checkConnection();
  }, []);

  const checkConnection = async () => {
    try {
      await api.healthCheck();
      setIsConnected(true);
    } catch (error) {
      setIsConnected(false);
      console.error('Failed to connect to API:', error);
    }
  };

  const handleFileUpload = (file: UploadedFile) => {
    setUploadedFiles(prev => [...prev, file]);
  };

  const updateFileStatus = (fileId: string, status: string, message?: string) => {
    setUploadedFiles(prev =>
      prev.map(file =>
        file.file_id === fileId
          ? { ...file, status, message }
          : file
      )
    );
  };

  return (
    <div className="App">
      <header className="app-header">
        <h1>Document RAG Assistant</h1>
        <p>Upload documents and ask questions to get intelligent answers</p>
        <div className="connection-status">
          <span className={`status-indicator ${isConnected ? 'connected' : 'disconnected'}`}>
            {isConnected ? '● Connected' : '● Disconnected'}
          </span>
        </div>
      </header>

      <main className="app-main">
        <div className="app-grid">
          <div className="upload-section">
            <h2>Upload Documents</h2>
            <p>Support for PDF, DOC, DOCX, TXT, and MD files</p>
            <FileUpload onFileUploaded={handleFileUpload} />
            
            <div className="documents-section">
              <h3>Uploaded Documents</h3>
              <DocumentList 
                files={uploadedFiles} 
                onStatusUpdate={updateFileStatus}
              />
            </div>
          </div>
          
          <div className="chat-section">
            <h2>Ask Questions</h2>
            <p>Get intelligent answers based on your uploaded documents</p>
            <ChatInterface />
          </div>
        </div>
      </main>

      <footer className="app-footer">
        <p>
          General RAG System - Powered by Azure OpenAI, Milvus, and FastAPI
        </p>
        <p>
          <small>
            Upload your documents and start asking questions. 
            The system uses advanced AI to provide accurate, context-aware answers.
          </small>
        </p>
      </footer>
    </div>
  );
}

export default App;
