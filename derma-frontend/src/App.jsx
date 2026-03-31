import { useState } from 'react';
import UploadZone from './UploadZone';
import ResultsPanel from './ResultsPanel';

function App() {
  const [result, setResult] = useState(null);

  return (
    <div className="min-h-screen flex flex-col items-center justify-center p-4">
      <div className="w-full max-w-2xl bg-white rounded-2xl shadow-xl overflow-hidden p-8">
        <h1 className="text-3xl font-bold text-center text-gray-800 mb-2">Dermatology AI</h1>
        <p className="text-center text-gray-500 mb-8">Upload a photo of your skin concern for analysis.</p>

        {!result ? (
          <UploadZone onResult={setResult} />
        ) : (
          <ResultsPanel result={result} onReset={() => setResult(null)} />
        )}
      </div>
    </div>
  );
}

export default App;
