import React, { useEffect, useState, useCallback } from 'react';
import { FileText, Clock, CheckCircle, XCircle, RefreshCw } from 'lucide-react';
import { api } from '../api';

interface DocumentListProps {
  files: Array<{
    file_id: string;
    filename: string;
    status: string;
    message?: string;
  }>;
  onStatusUpdate: (fileId: string, status: string, message?: string) => void;
}

export const DocumentList: React.FC<DocumentListProps> = ({ files, onStatusUpdate }) => {
  const [refreshingFiles, setRefreshingFiles] = useState<Set<string>>(new Set());

  const checkFileStatus = useCallback(async (fileId: string) => {
    try {
      const status = await api.getProcessingStatus(fileId);
      onStatusUpdate(fileId, status.status, status.message);
    } catch (error) {
      console.error('Failed to check file status:', error);
    }
  }, [onStatusUpdate]);

  useEffect(() => {
    const pendingFiles = files.filter(file => 
      file.status === 'pending' || file.status === 'processing'
    );
    
    if (pendingFiles.length === 0) return;

    const interval = setInterval(() => {
      pendingFiles.forEach(file => checkFileStatus(file.file_id));
    }, 2000);

    return () => clearInterval(interval);
  }, [files, checkFileStatus]);

  const handleRefreshStatus = async (fileId: string) => {
    setRefreshingFiles(prev => new Set(prev).add(fileId));
    try {
      await checkFileStatus(fileId);
    } finally {
      setRefreshingFiles(prev => {
        const newSet = new Set(prev);
        newSet.delete(fileId);
        return newSet;
      });
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'pending':
        return <Clock size={16} className="status-icon pending" />;
      case 'processing':
        return <RefreshCw size={16} className="status-icon processing spinning" />;
      case 'completed':
        return <CheckCircle size={16} className="status-icon completed" />;
      case 'failed':
        return <XCircle size={16} className="status-icon failed" />;
      default:
        return <FileText size={16} className="status-icon" />;
    }
  };

  const getStatusText = (status: string) => {
    switch (status) {
      case 'pending': return 'Queued';
      case 'processing': return 'Processing';
      case 'completed': return 'Ready';
      case 'failed': return 'Failed';
      default: return status;
    }
  };

  return (
    <div className="document-list">
      <h3>Documents ({files.length})</h3>
      
      {files.length === 0 ? (
        <div className="empty-state">
          <FileText size={24} />
          <p>No documents uploaded yet</p>
        </div>
      ) : (
        <div className="document-items">
          {files.map((file) => (
            <div key={file.file_id} className={`document-item ${file.status}`}>
              <div className="document-info">
                <div className="document-header">
                  <FileText size={16} />
                  <span className="filename" title={file.filename}>
                    {file.filename}
                  </span>
                </div>
                
                <div className="document-status">
                  {getStatusIcon(file.status)}
                  <span className="status-text">{getStatusText(file.status)}</span>
                  
                  {(file.status === 'pending' || file.status === 'processing') && (
                    <button
                      onClick={() => handleRefreshStatus(file.file_id)}
                      disabled={refreshingFiles.has(file.file_id)}
                      className="refresh-button"
                      title="Refresh status"
                    >
                      <RefreshCw 
                        size={12} 
                        className={refreshingFiles.has(file.file_id) ? 'spinning' : ''} 
                      />
                    </button>
                  )}
                </div>

                {file.message && (
                  <div className="status-message">{file.message}</div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
