import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Send, MessageSquare, FileText } from 'lucide-react';
import { api, ChatResponse } from '../api';

interface ChatInterfaceProps {
  hasDocuments?: boolean;
}

interface Message {
  id: string;
  type: 'user' | 'assistant';
  content: string;
  sources?: ChatResponse['sources'];
  timestamp: Date;
}

export const ChatInterface: React.FC<ChatInterfaceProps> = ({ hasDocuments = true }) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [showSources, setShowSources] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Sample questions for different domains - customize these for your use case
  const sampleQuestions = [
    "What are the key points discussed in the uploaded documents?",
    "Can you summarize the main findings or conclusions?",
    "What are the important requirements or specifications mentioned?",
    "Are there any risks or concerns highlighted in the documents?",
    "What processes or procedures are outlined?"
  ];

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSendMessage = useCallback(async () => {
    if (!inputValue.trim() || isLoading) return;

    const messageContent = inputValue.trim();
    const userMessage: Message = {
      id: `user-${Date.now()}`,
      type: 'user',
      content: messageContent,
      timestamp: new Date()
    };

    setMessages(prev => [...prev, userMessage]);
    setInputValue('');
    setIsLoading(true);

    try {
      const response = await api.sendChatMessage(messageContent);
      
      const assistantMessage: Message = {
        id: `assistant-${Date.now()}`,
        type: 'assistant',
        content: response.response,
        sources: response.sources,
        timestamp: new Date()
      };

      setMessages(prev => [...prev, assistantMessage]);
    } catch (error: any) {
      const errorMessage: Message = {
        id: `error-${Date.now()}`,
        type: 'assistant',
        content: 'Sorry, I encountered an error while processing your request. Please try again.',
        timestamp: new Date()
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  }, [inputValue, isLoading]);

  const handleKeyPress = useCallback((e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  }, [handleSendMessage]);

  const toggleSources = useCallback((messageId: string) => {
    setShowSources(prev => prev === messageId ? null : messageId);
  }, []);

  if (!hasDocuments) {
    return (
      <div className="chat-interface">
        <div className="empty-chat-state">
          <MessageSquare size={48} />
          <h3>Ready to Chat</h3>
          <p>Upload some documents to start asking questions about them.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="chat-interface">
      <div className="chat-header">
        <h2>Ask about your documents</h2>
        <p>I can help you find information from your uploaded construction documents</p>
      </div>

      <div className="messages-container">
        {messages.length === 0 ? (
          <div className="chat-welcome">
            <div className="welcome-message">
              <MessageSquare size={32} />
              <h3>How can I help you today?</h3>
              <p>Try asking about:</p>
              <ul>
                {sampleQuestions.map((question, index) => (
                  <li key={index}>{question}</li>
                ))}
              </ul>
            </div>
          </div>
        ) : (
          <>
            {messages.map((message) => (
              <div key={message.id} className={`message ${message.type}`}>
                <div className="message-content">
                  <div className="message-text">{message.content}</div>
                  
                  {message.sources && message.sources.length > 0 && (
                    <div className="message-sources">
                      <button
                        onClick={() => toggleSources(message.id)}
                        className="sources-toggle"
                      >
                        <FileText size={14} />
                        {message.sources.length} source{message.sources.length > 1 ? 's' : ''}
                      </button>
                      
                      {showSources === message.id && (
                        <div className="sources-list">
                          {message.sources.map((source, index) => (
                            <div key={index} className="source-item">
                              <div className="source-header">
                                <FileText size={12} />
                                <span className="source-filename">{source.filename}</span>
                                <span className="source-score">
                                  {Math.round(source.similarity_score * 100)}% match
                                </span>
                              </div>
                              <div className="source-text">{source.chunk_text}</div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
                
                <div className="message-timestamp">
                  {message.timestamp.toLocaleTimeString()}
                </div>
              </div>
            ))}
            
            {isLoading && (
              <div className="message assistant loading">
                <div className="message-content">
                  <div className="typing-indicator">
                    <span></span>
                    <span></span>
                    <span></span>
                  </div>
                </div>
              </div>
            )}
          </>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="chat-input-container">
        <div className="chat-input">
          <textarea
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Ask a question about your documents..."
            rows={1}
            disabled={isLoading}
          />
          <button
            onClick={handleSendMessage}
            disabled={!inputValue.trim() || isLoading}
            className="send-button"
          >
            <Send size={18} />
          </button>
        </div>
      </div>
    </div>
  );
};
