import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { RefreshCw } from 'lucide-react';
import FileUpload from './components/FileUpload';
import FileList from './components/FileList';

function App() {
  const [files, setFiles] = useState([]);
  const [loading, setLoading] = useState(false);

  const fetchFiles = async () => {
    try {
      const res = await axios.get('http://127.0.0.1:8000/files');
      setFiles(res.data);
    } catch (error) {
      console.error(error);
    }
  };

  useEffect(() => {
    fetchFiles();
    const interval = setInterval(fetchFiles, 5000);
    return () => clearInterval(interval);
  }, []);

  const runMonitor = async () => {
    setLoading(true);
    await axios.post('http://127.0.0.1:8000/monitor');
    await fetchFiles();
    setLoading(false);
  };

  return (
    <div className="min-h-screen py-20 px-6">
      <div className="max-w-4xl mx-auto">
        <header className="mb-20 text-center space-y-2">
          <h1 className="text-4xl font-semibold tracking-tight text-slate-900 selection:bg-slate-200">
            CSED Vault
          </h1>
          <p className="text-slate-400 font-medium">Contextual Self-Expiring Data</p>
        </header>

        <section className="relative z-10">
          <FileUpload onUploadSuccess={fetchFiles} />
        </section>

        <div className="flex justify-between items-end mb-8 border-b border-slate-200 pb-4">
          <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-widest">
            Protected Files
          </h2>
          <button
            onClick={runMonitor}
            disabled={loading}
            className="text-xs font-mono text-slate-400 hover:text-slate-600 flex items-center gap-2 transition-colors"
          >
            <RefreshCw className={`w-3 h-3 ${loading ? 'animate-spin' : ''}`} />
            {loading ? 'PROCESSING...' : 'TRIGGER DECAY'}
          </button>
        </div>

        <section>
          <FileList files={files} onAccessConfig={fetchFiles} />
        </section>
      </div>
    </div>
  );
}

export default App;
