import { useState } from 'react';
import { ArrowRight, Loader2 } from 'lucide-react';

export default function TransactionForm({ onAnalyze, isLoading }) {
    const [formData, setFormData] = useState({
        type: 'PAYMENT',
        amount: '',
        oldbalanceOrg: '',
        newbalanceOrig: '',
        merchant_url: ''
    });

    const handleChange = (e) => {
        setFormData({ ...formData, [e.target.name]: e.target.value });
    };

    const handleSubmit = (e) => {
        e.preventDefault();
        onAnalyze(formData);
    };

    return (
        <div className="glass-panel p-6">
            <h3 className="text-lg font-semibold mb-6 flex items-center gap-2">
                <div className="w-1 h-6 bg-blue-500 rounded-full"></div>
                New Transaction Analysis
            </h3>

            <form onSubmit={handleSubmit} className="space-y-4">
                <div className="space-y-2">
                    <label className="text-sm text-gray-400">Transaction Type</label>
                    <select
                        name="type"
                        value={formData.type}
                        onChange={handleChange}
                        className="w-full bg-white/5 border border-white/10 rounded-lg p-3 focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                    >
                        <option value="PAYMENT">Payment</option>
                        <option value="TRANSFER">Transfer</option>
                        <option value="CASH_OUT">Cash Out</option>
                        <option value="DEBIT">Debit</option>
                    </select>
                </div>

                <div className="space-y-2">
                    <label className="text-sm text-gray-400">Amount ($)</label>
                    <input
                        type="number"
                        name="amount"
                        value={formData.amount}
                        onChange={handleChange}
                        placeholder="0.00"
                        required
                        className="w-full bg-white/5 border border-white/10 rounded-lg p-3 focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                    />
                </div>

                <div className="space-y-2">
                    <label className="text-sm text-gray-400">Merchant Website (Optional)</label>
                    <input
                        type="url"
                        name="merchant_url"
                        value={formData.merchant_url}
                        onChange={handleChange}
                        placeholder="e.g., http://suspicious-site.com"
                        className="w-full bg-white/5 border border-white/10 rounded-lg p-3 focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                    />
                </div>

                <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-2">
                        <label className="text-sm text-gray-400">Sender Balance (Before)</label>
                        <input
                            type="number"
                            name="oldbalanceOrg"
                            value={formData.oldbalanceOrg}
                            onChange={handleChange}
                            placeholder="0.00"
                            required
                            className="w-full bg-white/5 border border-white/10 rounded-lg p-3 focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                        />
                    </div>
                    <div className="space-y-2">
                        <label className="text-sm text-gray-400">Sender Balance (After)</label>
                        <input
                            type="number"
                            name="newbalanceOrig"
                            value={formData.newbalanceOrig}
                            onChange={handleChange}
                            placeholder="0.00"
                            required
                            className="w-full bg-white/5 border border-white/10 rounded-lg p-3 focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                        />
                    </div>
                </div>

                <button
                    type="submit"
                    disabled={isLoading}
                    className="w-full mt-6 bg-blue-600 hover:bg-blue-500 text-white font-medium py-3 rounded-lg transition-all flex items-center justify-center gap-2 disabled:opacity-50"
                >
                    {isLoading ? <Loader2 className="animate-spin" size={20} /> : 'Running AI Analysis'}
                    {!isLoading && <ArrowRight size={18} />}
                </button>
            </form>
        </div>
    );
}
