import { useState } from 'react';
import axios from 'axios';

const API_URL = 'http://127.0.0.1:8001';

export default function PaymentFraudChecker() {
    const [formData, setFormData] = useState({
        txnId: '',
        email: '',
        amount: '',
        type: 'PAYMENT',
        receiverId: '',
        accountNumber: '',
        dateInitiated: '',
        datePosted: ''
    });
    const [result, setResult] = useState(null);
    const [loading, setLoading] = useState(false);

    const handleChange = (e) => {
        setFormData({ ...formData, [e.target.name]: e.target.value });
    };

    // Payment method display labels
    const methodLabels = {
        'PAYMENT': 'UPI',
        'CASH_OUT': 'Credit Card',
        'DEBIT': 'Debit Card',
        'TRANSFER': 'NEFT',
        'RTGS': 'RTGS'
    };

    const handleVerify = async () => {
        if (!formData.amount) {
            alert("Please enter an amount");
            return;
        }
        setLoading(true);
        setResult(null);
        try {
            const amount = parseFloat(formData.amount);
            const oldBalance = amount * 2;
            const newBalance = oldBalance - amount;

            const res = await axios.post(`${API_URL}/predict`, {
                amount: amount,
                type: formData.type,
                oldbalanceOrg: oldBalance,
                newbalanceOrig: newBalance,
                merchant_url: '',
                transaction_id: formData.txnId || 'TXN_' + Math.floor(Math.random() * 999999),
                account_number: formData.accountNumber || 'XXXX' + Math.floor(1000 + Math.random() * 9000),
                date_initiated: formData.dateInitiated || new Date().toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }),
                date_posted: formData.datePosted || new Date().toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }),
                receiver_id: formData.receiverId || 'N/A',
                email: formData.email || 'N/A'
            });

            // Build full result with all fields
            setResult({
                ...res.data,
                txnId: formData.txnId || res.data.transaction_id || 'TXN_' + Math.floor(Math.random() * 999999),
                dateInitiated: formData.dateInitiated || new Date().toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }),
                datePosted: formData.datePosted || new Date().toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }),
                accountNumber: formData.accountNumber ? 'XXXX' + formData.accountNumber.slice(-4) : 'XXXX1234',
                paymentMethod: methodLabels[formData.type] || formData.type,
                amount: parseFloat(formData.amount),
                receiverId: formData.receiverId || 'N/A',
                status: 'Completed'
            });
        } catch (err) {
            console.error(err);
            alert("Verification failed. Make sure the backend is running on port 8001.");
        } finally {
            setLoading(false);
        }
    };

    const reset = () => {
        setFormData({
            txnId: '', email: '', amount: '', type: 'PAYMENT', receiverId: '',
            accountNumber: '', dateInitiated: '', datePosted: ''
        });
        setResult(null);
    };

    const getBadgeClass = () => {
        if (!result) return '';
        if (result.risk_score > 70) return 'unsafe';
        if (result.risk_score > 40) return 'suspicious';
        return 'safe';
    };

    const getFraudLabel = () => {
        if (!result) return '';
        if (result.risk_score > 70) return 'High Risk';
        if (result.risk_score > 40) return 'Suspicious';
        return 'Safe';
    };

    return (
        <section className="card">
            <div className="card-header">
                <div>
                    <h3>Payment Fraud Checker</h3>
                    <p className="card-desc">Verify transaction details before confirming payments.</p>
                </div>
            </div>

            <div className="form">
                <div className="grid-2">
                    <div>
                        <label>Transaction ID</label>
                        <input name="txnId" value={formData.txnId} onChange={handleChange} type="text" placeholder="TXN_987654" />
                    </div>

                    <div>
                        <label>Email</label>
                        <input name="email" value={formData.email} onChange={handleChange} type="email" placeholder="user@example.com" />
                    </div>

                    <div>
                        <label>Date (Initiated)</label>
                        <input name="dateInitiated" value={formData.dateInitiated} onChange={handleChange} type="date" />
                    </div>

                    <div>
                        <label>Date (Posted)</label>
                        <input name="datePosted" value={formData.datePosted} onChange={handleChange} type="date" />
                    </div>

                    <div>
                        <label>Account Number</label>
                        <input name="accountNumber" value={formData.accountNumber} onChange={handleChange} type="text" placeholder="XXXX1234" />
                    </div>

                    <div>
                        <label>Payment Method</label>
                        <select name="type" value={formData.type} onChange={handleChange}>
                            <option value="PAYMENT">UPI</option>
                            <option value="CASH_OUT">Credit Card</option>
                            <option value="DEBIT">Debit Card</option>
                            <option value="TRANSFER">NEFT</option>
                            <option value="RTGS">RTGS</option>
                        </select>
                    </div>

                    <div>
                        <label>Amount (₹)</label>
                        <input name="amount" value={formData.amount} onChange={handleChange} type="number" placeholder="2500" />
                    </div>

                    <div>
                        <label>Receiver ID</label>
                        <input name="receiverId" value={formData.receiverId} onChange={handleChange} type="text" placeholder="merchant@bank" />
                    </div>
                </div>

                <div className="flex gap-3">
                    <button className="btn" onClick={handleVerify} disabled={loading}>
                        {loading ? 'Verifying...' : 'Verify Payment'}
                    </button>
                    <button className="btn ghost" onClick={reset}>Reset</button>
                </div>

                {/* Result Table — Bank Transaction Pattern */}
                {result && (
                    <div className="result-table-wrap">
                        <table className="result-table">
                            <thead>
                                <tr>
                                    <th>Field</th>
                                    <th>Value</th>
                                </tr>
                            </thead>
                            <tbody>
                                <tr>
                                    <td>Transaction ID</td>
                                    <td>{result.txnId}</td>
                                </tr>
                                <tr>
                                    <td>Date (Initiated)</td>
                                    <td>{result.dateInitiated}</td>
                                </tr>
                                <tr>
                                    <td>Date (Posted)</td>
                                    <td>{result.datePosted}</td>
                                </tr>
                                <tr>
                                    <td>Account Number</td>
                                    <td>{result.accountNumber}</td>
                                </tr>
                                <tr>
                                    <td>Payment Method</td>
                                    <td>{result.paymentMethod}</td>
                                </tr>
                                <tr>
                                    <td>Amount</td>
                                    <td>₹{result.amount.toLocaleString('en-IN')}</td>
                                </tr>
                                <tr>
                                    <td>Receiver ID</td>
                                    <td>{result.receiverId}</td>
                                </tr>
                                <tr>
                                    <td>Status</td>
                                    <td>{result.status}</td>
                                </tr>
                                <tr>
                                    <td>Fraud Check Result</td>
                                    <td>
                                        <span className={`badge ${getBadgeClass()}`}>
                                            {getFraudLabel()}
                                        </span>
                                    </td>
                                </tr>
                                <tr>
                                    <td>Risk Score</td>
                                    <td>{result.risk_score}%</td>
                                </tr>
                            </tbody>
                        </table>
                    </div>
                )}

                {!result && (
                    <div className="result">
                        <div>
                            <div style={{ fontSize: '13px' }}>Verification</div>
                            <div style={{ fontWeight: 800, fontSize: '15px', color: 'var(--accent)' }}>—</div>
                        </div>
                    </div>
                )}

                {result?.risk_factors?.length > 0 && (
                    <div className="risk-reasons">
                        <div style={{ fontWeight: 700, marginBottom: '4px', color: '#ff6677' }}>Risk Factors:</div>
                        {result.risk_factors.map((r, i) => <div key={i}>• {r}</div>)}
                    </div>
                )}
            </div>
        </section>
    );
}
