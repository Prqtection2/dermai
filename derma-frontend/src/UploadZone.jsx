import { useState, useRef } from 'react';

const MAX_FILE_SIZE_MB = 10;
const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];

function validateImage(file) {
    if (!ALLOWED_TYPES.includes(file.type)) {
        return 'Please upload a JPG, PNG, or WebP image.';
    }
    if (file.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
        return 'Image must be under 10MB.';
    }
    return null;
}

async function resizeImage(file, maxDimension = 1024) {
    return new Promise((resolve) => {
        const img = new Image();
        const url = URL.createObjectURL(file);
        img.onload = () => {
            const canvas = document.createElement('canvas');
            const scale = Math.min(1, maxDimension / Math.max(img.width, img.height));
            canvas.width = img.width * scale;
            canvas.height = img.height * scale;
            canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
            canvas.toBlob(resolve, 'image/jpeg', 0.85);
            URL.revokeObjectURL(url);
        };
        img.src = url;
    });
}

export default function UploadZone({ onResult }) {
    const [dragActive, setDragActive] = useState(false);
    const [file, setFile] = useState(null);
    const [preview, setPreview] = useState(null);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);

    const inputRef = useRef(null);

    const handleDrag = (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (e.type === 'dragenter' || e.type === 'dragover') {
            setDragActive(true);
        } else if (e.type === 'dragleave') {
            setDragActive(false);
        }
    };

    const handleDrop = (e) => {
        e.preventDefault();
        e.stopPropagation();
        setDragActive(false);

        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            processFile(e.dataTransfer.files[0]);
        }
    };

    const handleChange = (e) => {
        e.preventDefault();
        if (e.target.files && e.target.files[0]) {
            processFile(e.target.files[0]);
        }
    };

    const processFile = (selectedFile) => {
        setError(null);
        const validationError = validateImage(selectedFile);
        if (validationError) {
            setError(validationError);
            return;
        }

        setFile(selectedFile);
        const objectUrl = URL.createObjectURL(selectedFile);
        setPreview(objectUrl);
    };

    const handleAnalyze = async () => {
        if (!file) return;

        setLoading(true);
        setError(null);

        try {
            const resized = await resizeImage(file);
            const formData = new FormData();
            formData.append('image', resized, 'skin.jpg');

            const response = await fetch('http://localhost:8000/analyze', {
                method: 'POST',
                body: formData,
            });

            if (!response.ok) {
                const errData = await response.json().catch(() => ({}));
                throw new Error(errData.detail || 'Analysis failed');
            }

            const data = await response.json();
            onResult(data);
        } catch (err) {
            console.error(err);
            setError(err.message || 'Something went wrong, try again.');
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="w-full">
            {/* Upload Zone */}
            {!preview ? (
                <div
                    className={`relative border-2 border-dashed rounded-xl p-10 text-center transition-colors ${dragActive ? 'border-blue-500 bg-blue-50' : 'border-gray-300 hover:border-gray-400 bg-gray-50'
                        }`}
                    onDragEnter={handleDrag}
                    onDragLeave={handleDrag}
                    onDragOver={handleDrag}
                    onDrop={handleDrop}
                    onClick={() => inputRef.current?.click()}
                >
                    <input
                        ref={inputRef}
                        type="file"
                        accept="image/jpeg, image/png, image/webp"
                        capture="user"
                        onChange={handleChange}
                        className="hidden"
                    />
                    <div className="flex flex-col items-center justify-center cursor-pointer">
                        <svg className="w-12 h-12 text-gray-400 mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"></path>
                        </svg>
                        <p className="text-lg font-medium text-gray-700">Click to upload or drag and drop</p>
                        <p className="text-sm text-gray-500 mt-1">JPG, PNG or WEBP (max. 10MB)</p>
                    </div>
                </div>
            ) : (
                /* Preview State */
                <div className="flex flex-col items-center w-full">
                    <div className="relative w-full rounded-xl overflow-hidden shadow-sm mb-6 border border-gray-200">
                        <img src={preview} alt="Preview" className="w-full h-auto object-contain max-h-[500px]" />
                        {loading && (
                            <div className="absolute inset-0 bg-white/70 backdrop-blur-sm flex flex-col items-center justify-center z-10">
                                <svg className="animate-spin h-10 w-10 text-blue-600 mb-4" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                                </svg>
                                <p className="font-medium text-gray-800 text-lg">Analyzing your skin...</p>
                            </div>
                        )}
                    </div>

                    <div className="flex gap-4 w-full">
                        <button
                            onClick={(e) => {
                                e.stopPropagation();
                                setFile(null);
                                setPreview(null);
                                setError(null);
                                if (inputRef.current) inputRef.current.value = '';
                            }}
                            disabled={loading}
                            className="flex-1 py-3 px-4 bg-gray-100 hover:bg-gray-200 text-gray-700 font-medium rounded-lg transition-colors disabled:opacity-50"
                        >
                            Change Photo
                        </button>
                        <button
                            onClick={(e) => {
                                e.stopPropagation();
                                handleAnalyze();
                            }}
                            disabled={loading}
                            className="flex-1 py-3 px-4 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg transition-colors disabled:opacity-50"
                        >
                            Analyze
                        </button>
                    </div>
                </div>
            )}

            {/* Error Message */}
            {error && (
                <div className="mt-4 p-3 bg-red-50 text-red-700 text-sm rounded-lg border border-red-200 text-center">
                    {error}
                </div>
            )}

            {/* Privacy Note */}
            <p className="text-center text-xs text-gray-400 mt-6">
                Your photo is analyzed and immediately discarded. We don't store images.
            </p>
        </div>
    );
}
