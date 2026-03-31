export default function ResultsPanel({ result, onReset }) {
    return (
        <div className="text-left">
            <h2 className="text-2xl font-semibold mb-4 text-gray-800">Analysis Results</h2>
            <div className="bg-gray-50 p-4 rounded-lg overflow-auto max-h-96">
                <pre className="text-sm text-gray-700">{JSON.stringify(result, null, 2)}</pre>
            </div>
            <button
                onClick={onReset}
                className="mt-6 w-full bg-blue-600 hover:bg-blue-700 text-white font-medium py-3 px-4 rounded-lg transition-colors"
            >
                Analyze Another Photo
            </button>
        </div>
    );
}
