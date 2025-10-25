import React, { useState, useEffect, useRef } from "react";
import {
  MessageCircle,
  Search,
  Book,
  Clock,
  Settings,
  Menu,
  Plus,
  Mic,
  Send,
  User,
  Sun,
  Moon,
  FileText,
  Image as ImageIcon,
  ExternalLink
} from "lucide-react";
import "./styles.css";

// API base URL - pointing to your Flask backend
const API_BASE = 'http://localhost:5000/api';

const App = () => {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [hoveredItem, setHoveredItem] = useState(null);
  const [chatHistory, setChatHistory] = useState([]);
  const [currentChatId, setCurrentChatId] = useState(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [activeSection, setActiveSection] = useState("chat");
  const [selectedChats, setSelectedChats] = useState([]);
  const [savedToLibrary, setSavedToLibrary] = useState([]);
  const [theme, setTheme] = useState("light");
  const [fontSize, setFontSize] = useState("medium");
  const [notifications, setNotifications] = useState(true);
  const [isLoading, setIsLoading] = useState(false);
  const chatBoxRef = useRef(null);
  const textareaRef = useRef(null);

  // Auto-scroll to bottom and auto-expand textarea
  useEffect(() => {
    if (chatBoxRef.current) {
      chatBoxRef.current.scrollTop = chatBoxRef.current.scrollHeight;
    }
  }, [messages]);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = textareaRef.current.scrollHeight + 'px';
    }
  }, [input]);

  useEffect(() => {
    // Load chat history from backend on component mount
    loadChatHistory();
  }, []);

  const loadChatHistory = async () => {
    try {
      const response = await fetch(`${API_BASE}/chats?user_id=default_user`);
      const data = await response.json();
      if (data.chats) {
        setChatHistory(data.chats);
        // Extract saved chats
        const saved = data.chats.filter(chat => chat.saved).map(chat => chat.id);
        setSavedToLibrary(saved);
      }
    } catch (error) {
      console.error('Error loading chat history:', error);
    }
  };

  const handleSend = async () => {
    if (input.trim() === "" || isLoading) return;
    
    const userMessage = input.trim();
    setInput("");
    setIsLoading(true);

    // Add user message immediately
    const userMessageObj = { 
      text: userMessage, 
      sender: "user", 
      citations: []
    };
    setMessages(prev => [...prev, userMessageObj]);

    try {
      const response = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          message: userMessage,
          chat_id: currentChatId,
          user_id: 'default_user'
        }),
      });

      const data = await response.json();
      console.log("API Response:", data); // Debug log

      if (data.success) {
        // Use the complete messages array from the server response
        setMessages(data.messages);
        setCurrentChatId(data.chat_id);
        
        // Reload chat history to get updated list
        await loadChatHistory();
      } else {
        // Fallback if API fails
        const errorMessage = {
          text: "Sorry, I'm having trouble responding right now.",
          sender: "bot", 
          citations: [],
          responseTime: null
        };
        setMessages(prev => [...prev, errorMessage]);
      }
    } catch (error) {
      console.error('Error:', error);
      const errorMessage = {
        text: "Error connecting to the server. Please try again.",
        sender: "bot",
        citations: [],
        responseTime: null
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

 // Update the handleDocumentCitationClick function
const handleDocumentCitationClick = async (documentPath: string) => {
  if (!documentPath) return;
  
  try {
    // Clean the document path
    const cleanDocumentPath = documentPath.trim();
    
    // If it's already a full URL or path, open it directly
    if (cleanDocumentPath.startsWith('http') || cleanDocumentPath.startsWith('/')) {
      window.open(cleanDocumentPath, '_blank');
      return;
    }
    
    // For PDF files, try to open directly from the documents endpoint
    if (cleanDocumentPath.toLowerCase().endsWith('.pdf')) {
      const documentUrl = `http://localhost:5000/documents/${encodeURIComponent(cleanDocumentPath)}`;
      console.log('Opening document:', documentUrl);
      
      // Open in new tab
      const newWindow = window.open(documentUrl, '_blank');
      
      // If window.open was blocked or failed, show fallback
      if (!newWindow) {
        alert(`Please allow pop-ups for this site to view documents.\n\nDocument: ${cleanDocumentPath}`);
      }
      return;
    }
    
    // For other document types, try the API first
    const response = await fetch(`${API_BASE}/documents/${encodeURIComponent(cleanDocumentPath)}`);
    
    if (response.ok) {
      const data = await response.json();
      if (data.found && data.url) {
        const fullUrl = data.url.startsWith('http') ? data.url : `http://localhost:5000${data.url}`;
        window.open(fullUrl, '_blank');
      } else {
        // Document not found on server
        alert(`Document reference: ${cleanDocumentPath}\n\nThis document is referenced but the file is not available on the server.`);
      }
    } else {
      // API error - try direct approach
      const directUrl = `http://localhost:5000/documents/${encodeURIComponent(cleanDocumentPath)}`;
      window.open(directUrl, '_blank');
    }
    
  } catch (error) {
    console.error('Error opening document:', error);
    // Final fallback - try direct URL
    const directUrl = `http://localhost:5000/documents/${encodeURIComponent(documentPath)}`;
    window.open(directUrl, '_blank');
  }
};

// Update the Citation component to remove the alert and use proper click handling
const Citation = ({ citation, index }) => {
  if (!citation || !citation.source) return null;
  
  const isImageCitation = citation.image_url;
  const documentPath = citation.document_path || citation.source;
  
  return (
    <div key={index} className="citation">
      <div className="citation-header">
        {isImageCitation ? (
          <ImageIcon size={14} />
        ) : (
          <FileText size={14} />
        )}
        <span 
          className={`citation-source ${!isImageCitation ? 'clickable' : ''}`}
          onClick={() => !isImageCitation && handleDocumentCitationClick(documentPath)}
          title={!isImageCitation ? `Click to open: ${documentPath}` : ''}
        >
          Source: {citation.source}
          {!isImageCitation && <ExternalLink size={12} className="citation-link-icon" />}
        </span>
      </div>
      {isImageCitation && (
        <div className="citation-image">
          <img 
            src={`http://localhost:5000${citation.image_url}`} 
            alt={`Source: ${citation.source}`}
            className="citation-img"
            onError={(e) => {
              e.target.style.display = 'none';
              e.target.nextSibling?.remove(); // Remove any fallback content
            }}
          />
        </div>
      )}
    </div>
  );
};

  // Message rendering function
  const renderMessage = (msg, idx) => {
    console.log(`Rendering message ${idx}:`, msg); // Debug log
    
    return (
      <div key={idx} className={`message ${msg.sender}`}>
        <div className="message-text">{msg.text}</div>
        
        {/* Show response time for bot messages */}
        {msg.sender === 'bot' && msg.responseTime && (
          <div className="response-time">
            <Clock size={12} />
            <span>: {msg.responseTime}s</span>
          </div>
        )}
        
        {/* Show citations for bot messages */}
        {msg.sender === 'bot' && msg.citations && Array.isArray(msg.citations) && msg.citations.length > 0 && (
          <div className="citations-section">
            <div className="citations-title">Sources:</div>
            <div className="citations-list">
              {msg.citations.map((citation, index) => (
                <Citation key={index} citation={citation} index={index} />
              ))}
            </div>
          </div>
        )}
      </div>
    );
  };

  const handleKeyPress = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleNewChat = () => {
    setMessages([]);
    setCurrentChatId(null);
    setActiveSection("chat");
  };

  const handleLoadChat = async (chatId) => {
    try {
      const response = await fetch(`${API_BASE}/chats/${chatId}`);
      const data = await response.json();
      if (data.chat) {
        setMessages([...data.chat.messages]);
        setCurrentChatId(chatId);
        setActiveSection("chat");
      }
    } catch (error) {
      console.error('Error loading chat:', error);
    }
  };

  const handleDeleteChat = async (chatId) => {
    try {
      await fetch(`${API_BASE}/chats/${chatId}`, { method: 'DELETE' });
      setChatHistory(chatHistory.filter((c) => c.id !== chatId));
      setSelectedChats(selectedChats.filter((id) => id !== chatId));
      setSavedToLibrary(savedToLibrary.filter((id) => id !== chatId));
      
      // If deleting current chat, clear messages
      if (currentChatId === chatId) {
        setMessages([]);
        setCurrentChatId(null);
      }
    } catch (error) {
      console.error('Error deleting chat:', error);
    }
  };

  const handleDeleteFromRecents = async (chatId) => {
    await handleDeleteChat(chatId);
  };

  const handlePermanentDelete = async (chatId) => {
    await handleDeleteChat(chatId);
  };

  const handleClearAllHistory = async () => {
    try {
      await fetch(`${API_BASE}/clear-all?user_id=default_user`, {
        method: 'DELETE'
      });
      setChatHistory([]);
      setSavedToLibrary([]);
      setSelectedChats([]);
      setMessages([]);
      setCurrentChatId(null);
      setActiveSection("chat");
    } catch (error) {
      console.error('Error clearing all history:', error);
    }
  };

  const handleSaveToLibrary = async (chatId) => {
    try {
      const response = await fetch(`${API_BASE}/chats/${chatId}/save`, {
        method: 'POST'
      });
      if (response.ok) {
        if (!savedToLibrary.includes(chatId)) {
          setSavedToLibrary([...savedToLibrary, chatId]);
        }
      }
    } catch (error) {
      console.error('Error saving to library:', error);
    }
  };

  const handleRemoveFromLibrary = async (chatId) => {
    try {
      const response = await fetch(`${API_BASE}/chats/${chatId}/unsave`, {
        method: 'POST'
      });
      if (response.ok) {
        setSavedToLibrary(savedToLibrary.filter((id) => id !== chatId));
      }
    } catch (error) {
      console.error('Error removing from library:', error);
    }
  };

  const handleToggleSelect = (chatId) => {
    if (selectedChats.includes(chatId)) {
      setSelectedChats(selectedChats.filter((id) => id !== chatId));
    } else {
      setSelectedChats([...selectedChats, chatId]);
    }
  };

  const handleDeleteSelected = async () => {
    try {
      if (activeSection === "library") {
        // Remove from library but don't delete the chat
        for (const chatId of selectedChats) {
          await handleRemoveFromLibrary(chatId);
        }
      } else if (activeSection === "recents" || activeSection === "search") {
        // Delete the chats completely
        for (const chatId of selectedChats) {
          await handleDeleteChat(chatId);
        }
      }
      setSelectedChats([]);
      await loadChatHistory(); // Refresh the list
    } catch (error) {
      console.error('Error deleting selected chats:', error);
    }
  };

  const handlePermanentDeleteSelected = async () => {
    try {
      for (const chatId of selectedChats) {
        await handleDeleteChat(chatId);
      }
      setSelectedChats([]);
      await loadChatHistory(); // Refresh the list
    } catch (error) {
      console.error('Error permanently deleting selected chats:', error);
    }
  };

  const filteredHistory = chatHistory.filter((chat) =>
    chat.title.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const libraryChats = chatHistory.filter((chat) =>
    savedToLibrary.includes(chat.id)
  );

  const handleUpload = (e) => {
    if (e.target.files && e.target.files[0]) {
      setMessages([
        ...messages,
        { text: `📎 Uploaded: ${e.target.files[0].name}`, sender: "user", citations: [] },
      ]);
    }
  };

  const toggleSidebar = () => {
    setIsSidebarOpen(!isSidebarOpen);
  };

  const toggleTheme = () => {
    setTheme(theme === 'light' ? 'dark' : 'light');
  };

  const getThemeClass = () => {
    return `theme-${theme}`;
  };

  const getFontSizeClass = () => {
    return `font-${fontSize}`;
  };

  return (
    <div className={`app-container ${getThemeClass()} ${getFontSizeClass()}`}>
      {/* Sidebar */}
      <div className={`sidebar ${isSidebarOpen ? "" : "collapsed"}`}>
        <div>
          <div className={`sidebar-header ${isSidebarOpen ? "" : "collapsed"}`}>
            {isSidebarOpen && <h2 className="sidebar-title">Menu</h2>}
            <button onClick={toggleSidebar} className="toggle-sidebar-btn">
              <Menu size={20} color="#333" />
            </button>
          </div>
          <ul className="sidebar-menu">
            <li
              onClick={handleNewChat}
              onMouseEnter={() => setHoveredItem("newchat")}
              onMouseLeave={() => setHoveredItem(null)}
              className={`sidebar-menu-item ${
                isSidebarOpen ? "" : "collapsed"
              } ${hoveredItem === "newchat" ? "hovered" : ""}`}
            >
              <MessageCircle size={16} /> {isSidebarOpen && "New chat"}
            </li>
            <li
              onClick={() => setActiveSection("search")}
              onMouseEnter={() => setHoveredItem("search")}
              onMouseLeave={() => setHoveredItem(null)}
              className={`sidebar-menu-item ${
                isSidebarOpen ? "" : "collapsed"
              } ${hoveredItem === "search" ? "hovered" : ""}`}
            >
              <Search size={16} /> {isSidebarOpen && "Search"}
            </li>
            <li
              onClick={() => setActiveSection("library")}
              onMouseEnter={() => setHoveredItem("library")}
              onMouseLeave={() => setHoveredItem(null)}
              className={`sidebar-menu-item ${
                isSidebarOpen ? "" : "collapsed"
              } ${hoveredItem === "library" ? "hovered" : ""}`}
            >
              <Book size={16} /> {isSidebarOpen && "Library"}
            </li>
            <li
              onClick={() => setActiveSection("recents")}
              onMouseEnter={() => setHoveredItem("recents")}
              onMouseLeave={() => setHoveredItem(null)}
              className={`sidebar-menu-item ${
                isSidebarOpen ? "" : "collapsed"
              } ${hoveredItem === "recents" ? "hovered" : ""}`}
            >
              <Clock size={16} /> {isSidebarOpen && "Recents"}
            </li>
            <li
              onClick={() => setActiveSection("settings")}
              onMouseEnter={() => setHoveredItem("settings")}
              onMouseLeave={() => setHoveredItem(null)}
              className={`sidebar-menu-item ${
                isSidebarOpen ? "" : "collapsed"
              } ${hoveredItem === "settings" ? "hovered" : ""}`}
            >
              <Settings size={16} /> {isSidebarOpen && "Settings"}
            </li>
          </ul>
        </div>

        <div className="sidebar-user">
          {isSidebarOpen ? (
            <>
              <div className="user-avatar">
                <User size={24} color="#333" />
              </div>
              <p className="user-name">John</p>
              <button className="logout-btn">Log out</button>
            </>
          ) : (
            <div className="user-avatar small">
              <User size={20} color="#333" />
            </div>
          )}
        </div>
      </div>

      {/* Chat Area */}
      <div className="chat-area">
        {/* Logo Header - Outside Sidebar */}
        <div className="logo-header">
          <div className="logo-container">
            <img 
              src="https://cdn.nwe.io/files/x/0e/0c/b75e294752cc7989ee265d037f5d.png" 
              alt="motivitylabs" 
              className="logo-image" 
            />
            {/* <div className="logo-subtitle">Innovation as a Service</div> */}
          </div>
          {/* Theme Toggle Button */}
          <button className="theme-toggle-btn" onClick={toggleTheme}>
            {theme === 'light' ? <Moon size={20} /> : <Sun size={20} />}
          </button>
        </div>

        <div className="chat-header">
          {activeSection === "chat" && messages.length === 0 && (
            <div className="welcome-container">
              <h1 className="welcome-title">Hello there!</h1>
              <p className="welcome-subtitle">Shall we try out a few things?</p>
            </div>
          )}
          {activeSection === "search" && (
            <>
              <div className="search-header">
                <h2 className="section-title">Search Chats</h2>
                {selectedChats.length > 0 && (
                  <button
                    onClick={handleDeleteSelected}
                    className="bulk-action-btn delete-btn"
                  >
                    Delete Selected ({selectedChats.length})
                  </button>
                )}
              </div>
              <input
                type="text"
                placeholder="Search your conversations..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="search-input"
              />
            </>
          )}
          {activeSection === "library" && (
            <>
              <div className="library-header">
                <div>
                  <h2 className="section-title">Library</h2>
                  <p className="section-subtitle">
                    Your bookmarked & saved conversations
                  </p>
                </div>
                {selectedChats.length > 0 && (
                  <button
                    onClick={handleDeleteSelected}
                    className="bulk-action-btn delete-btn"
                  >
                    Remove from Library ({selectedChats.length})
                  </button>
                )}
              </div>
            </>
          )}
          {activeSection === "recents" && (
            <>
              <div className="recents-header">
                <div>
                  <h2 className="section-title">Recent Chats</h2>
                  <p className="section-subtitle">Your conversation history</p>
                </div>
                <div className="bulk-actions">
                  {selectedChats.length > 0 && (
                    <>
                      <button
                        onClick={() => {
                          selectedChats.forEach((chatId) =>
                            handleSaveToLibrary(chatId)
                          );
                          setSelectedChats([]);
                        }}
                        className="bulk-action-btn save-btn"
                      >
                         Save to Library ({selectedChats.length})
                      </button>
                      <button
                        onClick={handleDeleteSelected}
                        className="bulk-action-btn delete-btn"
                      >
                         Delete Selected ({selectedChats.length})
                      </button>
                    </>
                  )}
                  {chatHistory.length > 0 && (
                    <button
                      onClick={() => {
                        if (
                          window.confirm(
                            "Clear ALL chat history permanently? This will delete everything including Library. This cannot be undone!"
                          )
                        ) {
                          handleClearAllHistory();
                        }
                      }}
                      className="bulk-action-btn clear-btn"
                    >
                       Clear All History
                    </button>
                  )}
                </div>
              </div>
            </>
          )}
          {activeSection === "settings" && (
            <>
              <h2 className="section-title">Settings</h2>
              <p className="section-subtitle">Manage your preferences</p>
            </>
          )}
        </div>

        <div ref={chatBoxRef} className="chat-messages">
          {activeSection === "chat" &&
            messages.map((msg, idx) => renderMessage(msg, idx))}

          {(activeSection === "recents" ||
            activeSection === "library" ||
            activeSection === "search") && (
            <div className="chat-history-container">
              {(activeSection === "library"
                ? libraryChats
                : activeSection === "search"
                ? filteredHistory
                : chatHistory
              ).length === 0 ? (
                <p className="empty-state">
                  {activeSection === "library"
                    ? "No saved chats in library yet. Save chats from Recents to see them here!"
                    : activeSection === "search"
                    ? "No chats found"
                    : "No chat history yet"}
                </p>
              ) : (
                (activeSection === "library"
                  ? libraryChats
                  : activeSection === "search"
                  ? filteredHistory
                  : chatHistory
                ).map((chat) => (
                  <div key={chat.id} className="chat-item">
                    <input
                      type="checkbox"
                      checked={selectedChats.includes(chat.id)}
                      onChange={() => handleToggleSelect(chat.id)}
                      className="chat-checkbox"
                    />
                    <div
                      className="chat-content"
                      onClick={() => handleLoadChat(chat.id)}
                    >
                      <div className="chat-title">
                        <h4>{chat.title}</h4>
                        {savedToLibrary.includes(chat.id) && (
                          <span className="library-indicator"></span>
                        )}
                      </div>
                      <p className="chat-timestamp">{chat.timestamp}</p>
                      <p className="chat-message-count">
                        {chat.messages.length} messages
                      </p>
                    </div>
                    <div className="chat-actions">
                      {activeSection === "recents" &&
                        !savedToLibrary.includes(chat.id) && (
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              handleSaveToLibrary(chat.id);
                            }}
                            className="action-btn save-btn"
                          >
                             Save
                          </button>
                        )}
                      {activeSection === "recents" && (
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            if (
                              window.confirm("Delete this chat from Recents?")
                            ) {
                              handleDeleteFromRecents(chat.id);
                            }
                          }}
                          className="action-btn delete-btn"
                        >
                           Delete
                        </button>
                      )}
                      {activeSection === "library" && (
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            if (
                              window.confirm("Remove this chat from Library?")
                            ) {
                              handleRemoveFromLibrary(chat.id);
                            }
                          }}
                          className="action-btn delete-btn"
                        >
                          Remove
                        </button>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {activeSection === "settings" && (
            <div className="settings-content">
              {/* Account Settings */}
              <div className="settings-section">
                <h3 className="settings-title"> Account Settings</h3>
                <div className="setting-item">
                  <label className="setting-label">Username:</label>
                  <p className="setting-value">Keshav Mundada</p>
                </div>
                <div className="setting-item">
                  <label className="setting-label">Email:</label>
                  <p className="setting-value">keshav@motivitylabs.com</p>
                </div>
                <button
                  className="action-btn profile-btn"
                >
                  Edit Profile
                </button>
              </div>

              {/* Theme Preferences */}
              <div className="settings-section">
                <h3 className="settings-title"> Theme Preferences</h3>
                <div className="setting-item">
                  <label className="setting-label">Choose Theme:</label>
                  <div className="theme-buttons">
                    {[
                      "light",
                      "dark",
                      "darkblue",
                      "blue",
                      "green",
                      "purple",
                    ].map((t) => (
                      <button
                        key={t}
                        onClick={() => setTheme(t)}
                        className={`theme-btn ${theme === t ? "active" : ""}`}
                      >
                        {t === "light"
                          ? " Light"
                          : t === "dark"
                          ? " Dark"
                          : t === "darkblue"
                          ? " Dark Blue"
                          : t === "blue"
                          ? " Blue"
                          : t === "green"
                          ? " Green"
                          : " Purple"}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="setting-item">
                  {/* <label className="setting-label">Font Size:</label>
                  <div className="font-size-buttons">
                    {["small", "medium", "large"].map((size) => (
                      <button
                        key={size}
                        onClick={() => setFontSize(size)}
                        className={`font-size-btn ${size} ${
                          fontSize === size ? "active" : ""
                        }`}
                      >
                        {size}
                      </button>
                    ))}
                  </div> */}
                </div>

                <div className="notification-setting">
                  <label className="checkbox-label">
                    <input
                      type="checkbox"
                      checked={notifications}
                      onChange={(e) => setNotifications(e.target.checked)}
                      className="checkbox-input"
                    />
                    Enable Notifications
                  </label>
                </div>
              </div>

              {/* Real-time Data */}
              <div className="settings-section">
                <h3 className="settings-title"> Real-time Data</h3>
                <div className="stats-grid">
                  <div className="stat-card">
                    <p className="stat-label">Total Chats</p>
                    <p className="stat-value primary">{chatHistory.length}</p>
                  </div>
                  {/* <div className="stat-card">
                    <p className="stat-label">Total Messages</p>
                    <p className="stat-value success">
                      {chatHistory.reduce(
                        (sum, chat) => sum + chat.messages.length,
                        0
                      ) + messages.length}
                    </p>
                  </div> */}
                  <div className="stat-card">
                    <p className="stat-label">Current Theme</p>
                    <p className="stat-value info">
                      {theme.charAt(0).toUpperCase() + theme.slice(1)}
                    </p>
                  </div>
                  {/* <div className="stat-card">
                    <p className="stat-label">Active Session</p>
                    <p className="stat-value warning">
                      {new Date().toLocaleTimeString()}
                    </p>
                  </div> */}
                </div>
              </div>

              {/* Data Management */}
              <div className="settings-section">
                <h3 className="settings-title"> Data Management</h3>
                <div className="data-management-buttons">
                  <button
                    className="action-btn delete-btn"
                    onClick={() => {
                      if (
                        window.confirm(
                          "Are you sure you want to clear all chat history?"
                        )
                      ) {
                        handleClearAllHistory();
                      }
                    }}
                  >
                    Clear All Data
                  </button>
                  <button
                    className="action-btn save-btn"
                  >
                    Export Data
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Input Area */}
        <div className="input-area">
          <label htmlFor="file-upload" className="file-upload-label">
            <div className="file-upload-btn">
              <Plus size={16} />
            </div>
          </label>
          <input
            id="file-upload"
            type="file"
            className="file-input"
            onChange={handleUpload}
          />

          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder={isLoading ? "Waiting for response..." : "Type your message..."}
            disabled={isLoading}
            className="message-input"
            rows={1}
          />
          <button className="voice-btn" disabled={isLoading}>
            <Mic size={16} />
          </button>
          <button 
            onClick={handleSend} 
            className="send-btn"
            disabled={isLoading}
          >
            {isLoading ? "..." : <Send size={16} />}
          </button>
        </div>
      </div>
    </div>
  );
};

export default App;