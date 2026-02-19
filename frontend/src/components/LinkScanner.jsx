import { useState } from 'react';
import axios from 'axios';

const API_URL = 'http://127.0.0.1:8001';

export default function LinkScanner() {
    const [url, setUrl] = useState('');
    const [result, setResult] = useState(null);
    const [loading, setLoading] = useState(false);

    const handleScan = async () => {
        if (!url) return;
        setLoading(true);
        setResult(null);
        try {
            const res = await axios.post(`${API_URL}/scan-url`, { url });
            setResult(res.data);
        } catch (err) {
            console.error(err);
            alert("Scan failed. Make sure the backend is running.");
        } finally {
            setLoading(false);
        }
    };

    const clear = () => {
        setUrl('');
        setResult(null);
    };

    return (
        <section className="card">
            <div className="card-header">
                <div>
                    <h3>Fraud Link Scanner</h3>
                    <p className="card-desc">Paste suspicious URLs to check their risk level.</p>
                </div>
            </div>

            <div className="form">
                <div>
                    <label>Suspicious Link</label>
                    <input
                        type="text"
                        placeholder="https://example.com"
                        value={url}
                        onChange={(e) => setUrl(e.target.value)}
                    />
                </div>

                <div className="flex gap-3">
                    <button className="btn" onClick={handleScan} disabled={loading}>
                        {loading ? 'Scanning...' : 'Scan Link'}
                    </button>
                    <button className="btn ghost" onClick={clear}>Clear</button>
                    <div className="flex-1"></div>
                </div>

                <div className="result">
                    <div>
                        <div style={{ fontSize: '13px' }}>Result</div>
                        <div style={{ fontWeight: 800, fontSize: '15px', color: 'var(--accent)' }}>
                            {result ? `${result.risk_score}% Risk` : '—'}
                        </div>
                    </div>
                    {result && (
                        <div className={`badge ${result.is_high_risk ? 'unsafe' : 'safe'}`}>
                            {result.label}
                        </div>
                    )}
                </div>

                {result?.risk_factors?.length > 0 && (
                    <div className="risk-reasons">
                        {result.risk_factors.map((r, i) => <div key={i}>• {r}</div>)}
                    </div>
                )}
            </div>
        </section>
    );
}
