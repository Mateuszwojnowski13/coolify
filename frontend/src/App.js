import React, { useState, useEffect, useCallback } from "react";
import "./App.css";
import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Main App Component
function App() {
  const [currentView, setCurrentView] = useState('upload');
  const [walletInfo, setWalletInfo] = useState(null);
  const [sessionId, setSessionId] = useState(null);
  const [recoveryStatus, setRecoveryStatus] = useState(null);
  
  return (
    <div className="App min-h-screen bg-gradient-to-br from-gray-900 via-blue-900 to-gray-900">
      <div className="container mx-auto px-4 py-8">
        {/* Header */}
        <div className="text-center mb-12">
          <div className="inline-flex items-center space-x-3 mb-4">
            <div className="w-12 h-12 bg-gradient-to-r from-blue-500 to-purple-600 rounded-lg flex items-center justify-center">
              <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
              </svg>
            </div>
            <h1 className="text-4xl font-bold bg-gradient-to-r from-blue-400 to-purple-400 bg-clip-text text-transparent">
              Wallet Password Recovery
            </h1>
          </div>
          <p className="text-gray-300 text-lg max-w-2xl mx-auto">
            Powerful tool to recover lost passwords for cryptocurrency wallets using advanced recovery methods
          </p>
        </div>

        {/* Navigation */}
        <div className="flex justify-center mb-8">
          <div className="inline-flex bg-gray-800 rounded-lg p-1">
            <button
              onClick={() => setCurrentView('upload')}
              className={`px-6 py-3 rounded-md font-medium transition-all ${
                currentView === 'upload'
                  ? 'bg-blue-600 text-white shadow-lg'
                  : 'text-gray-300 hover:text-white hover:bg-gray-700'
              }`}
            >
              Upload Wallet
            </button>
            <button
              onClick={() => setCurrentView('recovery')}
              className={`px-6 py-3 rounded-md font-medium transition-all ${
                currentView === 'recovery'
                  ? 'bg-blue-600 text-white shadow-lg'
                  : 'text-gray-300 hover:text-white hover:bg-gray-700'
              } ${!sessionId ? 'opacity-50 cursor-not-allowed' : ''}`}
              disabled={!sessionId}
            >
              Recovery Methods
            </button>
            <button
              onClick={() => setCurrentView('progress')}
              className={`px-6 py-3 rounded-md font-medium transition-all ${
                currentView === 'progress'
                  ? 'bg-blue-600 text-white shadow-lg'
                  : 'text-gray-300 hover:text-white hover:bg-gray-700'
              } ${!sessionId ? 'opacity-50 cursor-not-allowed' : ''}`}
              disabled={!sessionId}
            >
              Progress Monitor
            </button>
          </div>
        </div>

        {/* Main Content */}
        <div className="max-w-4xl mx-auto">
          {currentView === 'upload' && (
            <WalletUpload
              onUploadSuccess={(info, id) => {
                setWalletInfo(info);
                setSessionId(id);
                setCurrentView('recovery');
              }}
            />
          )}
          
          {currentView === 'recovery' && sessionId && (
            <RecoveryMethods
              sessionId={sessionId}
              walletInfo={walletInfo}
              onRecoveryStart={() => setCurrentView('progress')}
            />
          )}
          
          {currentView === 'progress' && sessionId && (
            <ProgressMonitor
              sessionId={sessionId}
              recoveryStatus={recoveryStatus}
              setRecoveryStatus={setRecoveryStatus}
            />
          )}
        </div>
      </div>
    </div>
  );
}

// Wallet Upload Component
function WalletUpload({ onUploadSuccess }) {
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  
  const handleDrag = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  }, []);
  
  const handleDrop = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFile(e.dataTransfer.files[0]);
    }
  }, []);
  
  const handleFileInput = (e) => {
    if (e.target.files && e.target.files[0]) {
      handleFile(e.target.files[0]);
    }
  };
  
  const handleFile = async (file) => {
    setUploading(true);
    setError(null);
    
    try {
      const formData = new FormData();
      formData.append('file', file);
      
      const response = await axios.post(`${API}/upload-wallet`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      
      onUploadSuccess(response.data.wallet_info, response.data.session_id);
    } catch (error) {
      console.error('Upload error:', error);
      setError(error.response?.data?.detail || 'Failed to upload wallet file');
    } finally {
      setUploading(false);
    }
  };
  
  return (
    <div className="bg-gray-800 rounded-xl p-8 shadow-2xl border border-gray-700">
      <h2 className="text-2xl font-bold text-white mb-6 text-center">Upload Your Wallet File</h2>
      
      <div
        className={`border-2 border-dashed rounded-lg p-12 text-center transition-all ${
          dragActive
            ? 'border-blue-500 bg-blue-500/10'
            : 'border-gray-600 hover:border-gray-500'
        }`}
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
      >
        {uploading ? (
          <div className="flex flex-col items-center">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500 mb-4"></div>
            <p className="text-gray-300">Analyzing wallet file...</p>
          </div>
        ) : (
          <div className="flex flex-col items-center">
            <svg className="w-16 h-16 text-gray-400 mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
            </svg>
            <p className="text-xl text-gray-300 mb-2">Drop your wallet file here</p>
            <p className="text-gray-500 mb-4">or click to browse</p>
            <input
              type="file"
              onChange={handleFileInput}
              accept=".dat,.json,.keystore"
              className="hidden"
              id="file-upload"
            />
            <label
              htmlFor="file-upload"
              className="px-6 py-3 bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-lg font-medium cursor-pointer hover:from-blue-700 hover:to-purple-700 transition-all"
            >
              Select Wallet File
            </label>
          </div>
        )}
      </div>
      
      {error && (
        <div className="mt-4 p-4 bg-red-900/50 border border-red-500 rounded-lg">
          <p className="text-red-300">{error}</p>
        </div>
      )}
      
      <div className="mt-6 text-sm text-gray-400">
        <h3 className="font-semibold mb-2">Supported Formats:</h3>
        <ul className="space-y-1">
          <li>• Bitcoin Core wallet.dat files</li>
          <li>• Electrum wallet files (.json)</li>
          <li>• Ethereum keystore files (.json)</li>
          <li>• Other JSON-based wallet formats</li>
        </ul>
      </div>
    </div>
  );
}

// Recovery Methods Component
function RecoveryMethods({ sessionId, walletInfo, onRecoveryStart }) {
  const [recoveryMethod, setRecoveryMethod] = useState('dictionary');
  const [customDictionary, setCustomDictionary] = useState('');
  const [pattern, setPattern] = useState('');
  const [charset, setCharset] = useState('abcdefghijklmnopqrstuvwxyz0123456789');
  const [minLength, setMinLength] = useState(4);
  const [maxLength, setMaxLength] = useState(8);
  const [testPassword, setTestPassword] = useState('');
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState(null);
  const [testResult, setTestResult] = useState(null);
  
  const handleStartRecovery = async () => {
    setStarting(true);
    setError(null);
    
    try {
      const request = {
        session_id: sessionId,
        recovery_method: recoveryMethod,
        custom_dictionary: customDictionary ? customDictionary.split('\n').filter(p => p.trim()) : null,
        pattern: pattern || null,
        charset,
        min_length: minLength,
        max_length: maxLength
      };
      
      await axios.post(`${API}/start-recovery`, request);
      await axios.post(`${API}/start-background-recovery/${sessionId}`);
      
      onRecoveryStart();
    } catch (error) {
      console.error('Recovery start error:', error);
      setError(error.response?.data?.detail || 'Failed to start recovery');
    } finally {
      setStarting(false);
    }
  };
  
  const handleTestPassword = async () => {
    if (!testPassword) return;
    
    try {
      const response = await axios.post(`${API}/test-password?session_id=${sessionId}&password=${encodeURIComponent(testPassword)}`);
      setTestResult(response.data);
    } catch (error) {
      console.error('Password test error:', error);
      setTestResult({ success: false, message: 'Error testing password' });
    }
  };
  
  return (
    <div className="space-y-8">
      {/* Wallet Info */}
      <div className="bg-gray-800 rounded-xl p-6 shadow-xl border border-gray-700">
        <h3 className="text-xl font-bold text-white mb-4">Wallet Information</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
          <div>
            <span className="text-gray-400">Type:</span>
            <span className="ml-2 text-white font-medium">{walletInfo.type}</span>
          </div>
          <div>
            <span className="text-gray-400">Encrypted:</span>
            <span className={`ml-2 font-medium ${walletInfo.encrypted ? 'text-red-400' : 'text-green-400'}`}>
              {walletInfo.encrypted ? 'Yes' : 'No'}
            </span>
          </div>
          <div>
            <span className="text-gray-400">Needs Password:</span>
            <span className={`ml-2 font-medium ${walletInfo.needs_password ? 'text-yellow-400' : 'text-green-400'}`}>
              {walletInfo.needs_password ? 'Yes' : 'No'}
            </span>
          </div>
        </div>
      </div>
      
      {/* Test Single Password */}
      <div className="bg-gray-800 rounded-xl p-6 shadow-xl border border-gray-700">
        <h3 className="text-xl font-bold text-white mb-4">Quick Password Test</h3>
        <div className="flex gap-3">
          <input
            type="password"
            placeholder="Enter password to test"
            value={testPassword}
            onChange={(e) => setTestPassword(e.target.value)}
            className="flex-1 px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-white placeholder-gray-400 focus:outline-none focus:border-blue-500"
          />
          <button
            onClick={handleTestPassword}
            className="px-6 py-2 bg-green-600 text-white rounded-lg font-medium hover:bg-green-700 transition-colors"
          >
            Test
          </button>
        </div>
        {testResult && (
          <div className={`mt-3 p-3 rounded-lg ${testResult.success ? 'bg-green-900/50 border border-green-500' : 'bg-red-900/50 border border-red-500'}`}>
            <p className={testResult.success ? 'text-green-300' : 'text-red-300'}>
              {testResult.message}
            </p>
          </div>
        )}
      </div>
      
      {/* Recovery Methods */}
      <div className="bg-gray-800 rounded-xl p-6 shadow-xl border border-gray-700">
        <h3 className="text-xl font-bold text-white mb-6">Recovery Methods</h3>
        
        <div className="space-y-6">
          {/* Method Selection */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <button
              onClick={() => setRecoveryMethod('dictionary')}
              className={`p-4 rounded-lg border-2 transition-all ${
                recoveryMethod === 'dictionary'
                  ? 'border-blue-500 bg-blue-500/10'
                  : 'border-gray-600 hover:border-gray-500'
              }`}
            >
              <div className="text-white font-medium mb-2">Dictionary Attack</div>
              <div className="text-gray-400 text-sm">Common passwords and variations</div>
            </button>
            
            <button
              onClick={() => setRecoveryMethod('pattern')}
              className={`p-4 rounded-lg border-2 transition-all ${
                recoveryMethod === 'pattern'
                  ? 'border-blue-500 bg-blue-500/10'
                  : 'border-gray-600 hover:border-gray-500'
              }`}
            >
              <div className="text-white font-medium mb-2">Pattern-Based</div>
              <div className="text-gray-400 text-sm">Follow specific patterns</div>
            </button>
            
            <button
              onClick={() => setRecoveryMethod('brute_force')}
              className={`p-4 rounded-lg border-2 transition-all ${
                recoveryMethod === 'brute_force'
                  ? 'border-blue-500 bg-blue-500/10'
                  : 'border-gray-600 hover:border-gray-500'
              }`}
            >
              <div className="text-white font-medium mb-2">Brute Force</div>
              <div className="text-gray-400 text-sm">Try all combinations</div>
            </button>
          </div>
          
          {/* Method-specific settings */}
          {recoveryMethod === 'dictionary' && (
            <div>
              <label className="block text-white font-medium mb-2">Custom Dictionary (optional)</label>
              <textarea
                placeholder="Enter additional passwords, one per line"
                value={customDictionary}
                onChange={(e) => setCustomDictionary(e.target.value)}
                rows="6"
                className="w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-white placeholder-gray-400 focus:outline-none focus:border-blue-500"
              />
            </div>
          )}
          
          {recoveryMethod === 'pattern' && (
            <div>
              <label className="block text-white font-medium mb-2">Password Pattern</label>
              <input
                type="text"
                placeholder="e.g., 'password####' where # = digit, ? = letter"
                value={pattern}
                onChange={(e) => setPattern(e.target.value)}
                className="w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-white placeholder-gray-400 focus:outline-none focus:border-blue-500"
              />
              <p className="text-gray-400 text-sm mt-1">
                Use # for digits, ? for letters. Example: "mypassword###" will try mypassword000 to mypassword999
              </p>
            </div>
          )}
          
          {recoveryMethod === 'brute_force' && (
            <div className="space-y-4">
              <div>
                <label className="block text-white font-medium mb-2">Character Set</label>
                <input
                  type="text"
                  value={charset}
                  onChange={(e) => setCharset(e.target.value)}
                  className="w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-white placeholder-gray-400 focus:outline-none focus:border-blue-500"
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-white font-medium mb-2">Min Length</label>
                  <input
                    type="number"
                    value={minLength}
                    onChange={(e) => setMinLength(parseInt(e.target.value) || 1)}
                    min="1"
                    max="10"
                    className="w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-white focus:outline-none focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-white font-medium mb-2">Max Length</label>
                  <input
                    type="number"
                    value={maxLength}
                    onChange={(e) => setMaxLength(parseInt(e.target.value) || 1)}
                    min="1"
                    max="10"
                    className="w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-white focus:outline-none focus:border-blue-500"
                  />
                </div>
              </div>
            </div>
          )}
        </div>
        
        {error && (
          <div className="mt-4 p-4 bg-red-900/50 border border-red-500 rounded-lg">
            <p className="text-red-300">{error}</p>
          </div>
        )}
        
        <div className="mt-6 flex justify-center">
          <button
            onClick={handleStartRecovery}
            disabled={starting}
            className="px-8 py-3 bg-gradient-to-r from-green-600 to-blue-600 text-white rounded-lg font-medium hover:from-green-700 hover:to-blue-700 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {starting ? (
              <span className="flex items-center">
                <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2"></div>
                Starting Recovery...
              </span>
            ) : (
              'Start Password Recovery'
            )}
          </button>
        </div>
      </div>
    </div>
  );
}

// Progress Monitor Component
function ProgressMonitor({ sessionId, recoveryStatus, setRecoveryStatus }) {
  const [isPolling, setIsPolling] = useState(true);
  
  useEffect(() => {
    let interval;
    
    if (isPolling && sessionId) {
      interval = setInterval(async () => {
        try {
          const response = await axios.get(`${API}/recovery-status/${sessionId}`);
          setRecoveryStatus(response.data);
          
          if (response.data.status === 'completed' || response.data.status === 'failed') {
            setIsPolling(false);
          }
        } catch (error) {
          console.error('Status poll error:', error);
        }
      }, 1000);
    }
    
    return () => {
      if (interval) clearInterval(interval);
    };
  }, [sessionId, isPolling, setRecoveryStatus]);
  
  if (!recoveryStatus) {
    return (
      <div className="bg-gray-800 rounded-xl p-8 shadow-xl border border-gray-700 text-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500 mx-auto mb-4"></div>
        <p className="text-gray-300">Loading recovery status...</p>
      </div>
    );
  }
  
  const progressPercentage = recoveryStatus.progress || 0;
  const isRunning = recoveryStatus.status === 'running';
  const isCompleted = recoveryStatus.status === 'completed';
  const isFailed = recoveryStatus.status === 'failed';
  
  return (
    <div className="space-y-6">
      {/* Status Card */}
      <div className="bg-gray-800 rounded-xl p-8 shadow-xl border border-gray-700">
        <div className="flex items-center justify-between mb-6">
          <h3 className="text-2xl font-bold text-white">Recovery Progress</h3>
          <div className={`px-4 py-2 rounded-full text-sm font-medium ${
            isRunning ? 'bg-blue-500/20 text-blue-300' :
            isCompleted ? 'bg-green-500/20 text-green-300' :
            isFailed ? 'bg-red-500/20 text-red-300' :
            'bg-gray-500/20 text-gray-300'
          }`}>
            {recoveryStatus.status.charAt(0).toUpperCase() + recoveryStatus.status.slice(1)}
          </div>
        </div>
        
        {/* Progress Bar */}
        <div className="mb-6">
          <div className="flex justify-between text-sm text-gray-400 mb-2">
            <span>Progress</span>
            <span>{progressPercentage.toFixed(1)}%</span>
          </div>
          <div className="w-full bg-gray-700 rounded-full h-3">
            <div
              className={`h-3 rounded-full transition-all duration-300 ${
                isCompleted ? 'bg-green-500' :
                isFailed ? 'bg-red-500' :
                'bg-gradient-to-r from-blue-500 to-purple-500'
              }`}
              style={{ width: `${progressPercentage}%` }}
            />
          </div>
        </div>
        
        {/* Statistics */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
          <div className="text-center p-4 bg-gray-700 rounded-lg">
            <div className="text-2xl font-bold text-white">{recoveryStatus.attempts.toLocaleString()}</div>
            <div className="text-gray-400 text-sm">Passwords Tested</div>
          </div>
          <div className="text-center p-4 bg-gray-700 rounded-lg">
            <div className="text-2xl font-bold text-white">{recoveryStatus.total_passwords.toLocaleString()}</div>
            <div className="text-gray-400 text-sm">Total in Queue</div>
          </div>
          <div className="text-center p-4 bg-gray-700 rounded-lg">
            <div className="text-2xl font-bold text-white">
              {isRunning ? `~${Math.ceil((recoveryStatus.total_passwords - recoveryStatus.attempts) / 100)}s` : '---'}
            </div>
            <div className="text-gray-400 text-sm">Est. Time Remaining</div>
          </div>
        </div>
        
        {/* Result */}
        {isCompleted && recoveryStatus.result && (
          <div className="bg-green-900/50 border border-green-500 rounded-lg p-6 text-center">
            <div className="flex items-center justify-center mb-4">
              <svg className="w-12 h-12 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            </div>
            <h4 className="text-xl font-bold text-green-300 mb-2">Password Found!</h4>
            <div className="bg-gray-800 rounded-lg p-4 mb-4">
              <code className="text-green-300 font-mono text-lg">{recoveryStatus.result}</code>
            </div>
            <button
              onClick={() => navigator.clipboard.writeText(recoveryStatus.result)}
              className="px-6 py-2 bg-green-600 text-white rounded-lg font-medium hover:bg-green-700 transition-colors"
            >
              Copy Password
            </button>
          </div>
        )}
        
        {isFailed && (
          <div className="bg-red-900/50 border border-red-500 rounded-lg p-6 text-center">
            <div className="flex items-center justify-center mb-4">
              <svg className="w-12 h-12 text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L4.082 16.5c-.77.833.192 2.5 1.732 2.5z" />
              </svg>
            </div>
            <h4 className="text-xl font-bold text-red-300 mb-2">Recovery Failed</h4>
            <p className="text-red-200">Password not found in the tested combinations. Try a different recovery method or expand your search parameters.</p>
          </div>
        )}
        
        {isRunning && (
          <div className="text-center">
            <div className="animate-pulse flex items-center justify-center text-blue-300">
              <div className="w-2 h-2 bg-blue-300 rounded-full mx-1 animate-bounce" style={{ animationDelay: '0ms' }}></div>
              <div className="w-2 h-2 bg-blue-300 rounded-full mx-1 animate-bounce" style={{ animationDelay: '150ms' }}></div>
              <div className="w-2 h-2 bg-blue-300 rounded-full mx-1 animate-bounce" style={{ animationDelay: '300ms' }}></div>
              <span className="ml-3">Testing passwords...</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;