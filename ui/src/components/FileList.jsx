import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Clock, ShieldAlert, FileText, Key, Lock, ArrowRight } from 'lucide-react';
import axios from 'axios';

const FileList = ({ files, onAccessConfig }) => {

    const [shardsMap, setShardsMap] = useState({});
    const [accessPrompt, setAccessPrompt] = useState(null); // File ID to prompt for
    const [inputKey, setInputKey] = useState("");
    const [error, setError] = useState("");

    useEffect(() => {
        files.forEach(async (file) => {
            if (file.active) {
                try {
                    const res = await axios.get(`http://127.0.0.1:8000/shards/${file.id}`);
                    setShardsMap(prev => ({ ...prev, [file.id]: res.data }));
                } catch (e) {
                    console.error("Failed to fetch shards for", file.id);
                }
            }
        });
    }, [files]);

    const initiateAccess = (fileId) => {
        setAccessPrompt(fileId);
        setInputKey("");
        setError("");
    }

    const cancelAccess = () => {
        setAccessPrompt(null);
        setInputKey("");
        setError("");
    }

    const handleAccess = async () => {
        if (!accessPrompt || !inputKey) return;

        try {
            await axios.post(`http://127.0.0.1:8000/access/${accessPrompt}`);
            // Attempt to read just to check key validity (using a HEAD/GET request or just opening it)
            // But we know the URL requirement from main.py

            // Construct the secure URL
            const url = `http://127.0.0.1:8000/read/${accessPrompt}?key=${inputKey}`;

            // Open it
            window.open(url, '_blank');

            onAccessConfig();
            setAccessPrompt(null);
            setInputKey("");

        } catch (e) {
            console.error(e);
            setError("Invalid Key or Access Failed");
        }
    };

    if (!files.length) {
        return (
            <div className="text-center py-20 opacity-40">
                <p className="text-slate-800 font-medium tracking-wide">VAULT EMPTY</p>
            </div>
        );
    }

    return (
        <div className="w-full max-w-4xl mx-auto space-y-4">
            <AnimatePresence>
                {files.map((file) => (
                    <motion.div
                        key={file.id}
                        layout
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: file.active ? 1 : 0.5, y: 0 }}
                        exit={{ opacity: 0, filter: 'blur(10px)' }}
                        className={`
              group relative overflow-hidden glass-panel p-6 
              flex items-center justify-between transition-all hover:scale-[1.01]
              ${!file.active ? 'grayscale opacity-60' : ''}
            `}
                    >
                        {/* Visual Decay Indicator */}
                        <div
                            className="absolute bottom-0 left-0 h-1 bg-slate-800 transition-all duration-1000"
                            style={{ width: `${file.rq_score}%`, opacity: file.active ? 0.2 : 0 }}
                        />

                        {/* ACCESS KEY PROMPT OVERLAY */}
                        <AnimatePresence>
                            {accessPrompt === file.id && (
                                <motion.div
                                    initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
                                    className="absolute inset-0 z-50 bg-white/90 backdrop-blur-md flex items-center justify-center gap-4 px-6"
                                >
                                    <Lock className="w-5 h-5 text-slate-800" />
                                    <input
                                        type="text"
                                        value={inputKey}
                                        onChange={(e) => setInputKey(e.target.value)}
                                        placeholder="Enter Access Key..."
                                        className="bg-transparent border-b-2 border-slate-300 focus:border-slate-800 outline-none px-2 py-1 font-mono text-slate-800 w-40 text-center"
                                        autoFocus
                                    />
                                    <button
                                        onClick={handleAccess}
                                        className="glass-button text-xs py-2"
                                    >
                                        Unlock
                                    </button>
                                    <button onClick={cancelAccess} className="text-slate-400 hover:text-slate-600">
                                        Cancel
                                    </button>
                                    {error && <span className="text-red-500 text-xs font-semibold">{error}</span>}
                                </motion.div>
                            )}
                        </AnimatePresence>

                        <div className="flex items-center gap-6 z-10 w-full">
                            <div className={`
                 p-3 rounded-xl flex-shrink-0
                 ${file.active ? 'bg-slate-100 text-slate-700' : 'bg-red-50 text-red-300'}
              `}>
                                {file.active ? <FileText className="w-6 h-6" /> : <ShieldAlert className="w-6 h-6" />}
                            </div>

                            <div className="flex-grow min-w-0">
                                <div className="flex justify-between items-start">
                                    <h3 className="text-slate-800 font-semibold text-lg truncate pr-4">{file.filename}</h3>
                                    <div className="flex items-center gap-2 text-xs font-mono text-slate-400">
                                        <Clock className="w-3 h-3" />
                                        <span>R_Q: {file.rq_score}</span>
                                    </div>
                                </div>

                                <div className="mt-3 flex items-center gap-2">
                                    <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider mr-2">Keys</div>
                                    <div className="flex gap-1">
                                        {[1, 2, 3, 4, 5].map((i) => {
                                            const shard = shardsMap[file.id]?.find(s => s.id === i);
                                            const isActive = shard?.status === 'active';
                                            return (
                                                <div
                                                    key={i}
                                                    title={isActive ? `Key Fragment ${i}: Active` : `Key Fragment ${i}: Decayed`}
                                                    className={`
                                                        w-8 h-8 rounded-lg flex items-center justify-center transition-all duration-500
                                                        ${isActive
                                                            ? 'bg-slate-800 text-white shadow-md scale-100'
                                                            : 'bg-slate-200 text-slate-300 scale-90 opacity-50'}
                                                    `}
                                                >
                                                    <Key className="w-3 h-3" />
                                                </div>
                                            );
                                        })}
                                    </div>
                                    <div className="text-xs text-slate-400 ml-2">
                                        {file.active ? (shardsMap[file.id]?.filter(s => s.status === 'active').length || 0) : 0}/5 Active
                                    </div>
                                </div>
                            </div>

                            <button
                                onClick={() => initiateAccess(file.id)}
                                disabled={!file.active}
                                className="opacity-0 group-hover:opacity-100 transition-opacity bg-slate-900 text-white px-5 py-2.5 rounded-lg text-sm font-medium disabled:hidden whitespace-nowrap shadow-lg shadow-slate-900/20"
                            >
                                Access File
                            </button>
                        </div>
                    </motion.div>
                ))}
            </AnimatePresence>
        </div>
    );
};

export default FileList;
