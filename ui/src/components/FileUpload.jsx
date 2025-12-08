import React, { useState, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { motion, AnimatePresence } from 'framer-motion';
import { Upload, Lock, Shield, X, ArrowRight } from 'lucide-react';
import axios from 'axios';

const FileUpload = ({ onUploadSuccess }) => {
    const [file, setFile] = useState(null);
    const [uploading, setUploading] = useState(false);
    const [step, setStep] = useState('idle'); // idle -> selected -> uploading -> success

    const onDrop = useCallback((acceptedFiles) => {
        if (acceptedFiles?.length) {
            setFile(acceptedFiles[0]);
            setStep('selected');
        }
    }, []);

    const handleClear = (e) => {
        e.stopPropagation();
        setFile(null);
        setStep('idle');
    };

    const [uploadedKey, setUploadedKey] = useState('');

    const handleProtect = async () => {
        if (!file) return;
        setUploading(true);
        setStep('uploading');

        const formData = new FormData();
        formData.append('file', file);

        try {
            const res = await axios.post('http://127.0.0.1:8000/upload', formData, {
                headers: { 'Content-Type': 'multipart/form-data' },
            });
            setUploadedKey(res.data.access_key); // Store Key
            setStep('success');
            onUploadSuccess();
            // Don't auto-clear immediately so user can copy key
        } catch (error) {
            console.error('Upload failed', error);
            setStep('error');
            setUploading(false);
        }
    };

    const handleDone = () => {
        setFile(null);
        setStep('idle');
        setUploading(false);
        setUploadedKey('');
    }

    // ... (rest of component until return) ...
    // Note: I will replace the component body below to include these new handlers and the UI

    const { getRootProps, getInputProps, isDragActive } = useDropzone({
        onDrop,
        disabled: step !== 'idle',
        noClick: step !== 'idle'
    });

    return (
        <div className="w-full max-w-xl mx-auto mb-12">
            <div
                {...getRootProps()}
                className={`relative glass-panel p-8 transition-all duration-300 ease-out
          ${isDragActive ? 'scale-[1.02] ring-2 ring-indigo-500/20' : ''}
          ${step === 'idle' ? 'cursor-pointer hover:bg-white/70' : ''}
        `}
            >
                <input {...getInputProps()} />

                <AnimatePresence mode="wait">
                    {step === 'idle' && (
                        <motion.div
                            key="idle"
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            exit={{ opacity: 0 }}
                            className="flex flex-col items-center justify-center gap-4 py-8"
                        >
                            <div className="p-4 rounded-2xl bg-slate-100 text-slate-400">
                                <Upload className="w-6 h-6" />
                            </div>
                            <div className="text-center">
                                <p className="text-slate-600 font-medium">Drop file to secure</p>
                                <p className="text-slate-400 text-sm mt-1">or click to browse</p>
                            </div>
                        </motion.div>
                    )}

                    {step === 'selected' && (
                        <motion.div
                            key="selected"
                            initial={{ opacity: 0, y: 10 }}
                            animate={{ opacity: 1, y: 0 }}
                            exit={{ opacity: 0, y: -10 }}
                            className="flex flex-col gap-6"
                        >
                            <div className="flex items-center justify-between p-4 bg-white/50 rounded-xl border border-white/60">
                                <div className="flex items-center gap-3">
                                    <div className="p-2 bg-slate-100 rounded-lg">
                                        <Shield className="w-5 h-5 text-slate-600" />
                                    </div>
                                    <div className="max-w-[200px]">
                                        <p className="text-slate-800 font-medium truncate">{file?.name}</p>
                                        <p className="text-slate-400 text-xs">{(file?.size / 1024).toFixed(1)} KB</p>
                                    </div>
                                </div>
                                <button
                                    onClick={handleClear}
                                    className="p-2 hover:bg-slate-100 rounded-full text-slate-400 transition-colors"
                                >
                                    <X className="w-4 h-4" />
                                </button>
                            </div>

                            <div className="flex gap-3">
                                <button
                                    onClick={handleProtect}
                                    className="glass-button w-full flex items-center justify-center gap-2 group"
                                >
                                    <Lock className="w-4 h-4" />
                                    <span>Protect & Start Decay</span>
                                    <ArrowRight className="w-4 h-4 opacity-50 group-hover:translate-x-1 transition-transform" />
                                </button>
                            </div>
                        </motion.div>
                    )}

                    {step === 'uploading' && (
                        <motion.div
                            key="uploading"
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            className="flex flex-col items-center justify-center py-8 gap-4"
                        >
                            <div className="w-12 h-12 border-4 border-slate-100 border-t-slate-800 rounded-full animate-spin" />
                            <p className="text-slate-600 font-medium">Encrypting & Sharding...</p>
                        </motion.div>
                    )}

                    {step === 'success' && (
                        <motion.div
                            key="success"
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            className="flex flex-col items-center justify-center py-4 gap-4 text-center"
                        >
                            <div className="p-3 bg-green-50 text-green-600 rounded-full">
                                <Lock className="w-6 h-6" />
                            </div>
                            <div>
                                <h3 className="text-slate-800 font-bold mb-1">File Secured!</h3>
                                <p className="text-slate-500 text-sm">Save your access key securely:</p>
                            </div>

                            <div className="bg-slate-900 text-white font-mono text-xl px-6 py-3 rounded-xl tracking-widest select-all">
                                {uploadedKey}
                            </div>

                            <button
                                onClick={handleDone}
                                className="text-sm text-slate-400 hover:text-slate-600 underline"
                            >
                                I have saved the key
                            </button>
                        </motion.div>
                    )}
                </AnimatePresence>
            </div>
        </div>
    );
};

export default FileUpload;
