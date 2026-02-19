import { PieChart, Pie, Cell, ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip } from 'recharts';

export default function DashboardCharts({ stats }) {
    if (!stats) return null;

    const pieData = [
        { name: 'Safe', value: stats.safe_cases, color: '#10b981' }, // Emerald
        { name: 'Fraud', value: stats.fraud_cases, color: '#ef4444' }, // Red
    ];

    return (
        <div className="glass-panel p-6">
            <h3 className="text-lg font-semibold mb-6 flex items-center gap-2">
                <div className="w-1 h-6 bg-purple-500 rounded-full"></div>
                Fraud Ratio
            </h3>

            <div className="h-[200px] w-full flex items-center justify-center relative">
                <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                        <Pie
                            data={pieData}
                            innerRadius={60}
                            outerRadius={80}
                            paddingAngle={5}
                            dataKey="value"
                        >
                            {pieData.map((entry, index) => (
                                <Cell key={`cell-${index}`} fill={entry.color} />
                            ))}
                        </Pie>
                        <Tooltip
                            contentStyle={{ backgroundColor: '#1e293b', border: 'none', borderRadius: '8px' }}
                            itemStyle={{ color: '#fff' }}
                        />
                    </PieChart>
                </ResponsiveContainer>

                <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                    <span className="text-3xl font-bold text-white">{stats.total}</span>
                    <span className="text-xs text-gray-400 uppercase tracking-widest">Total</span>
                </div>
            </div>

            <div className="flex justify-center gap-6 mt-4">
                {pieData.map((item) => (
                    <div key={item.name} className="flex items-center gap-2">
                        <div className="w-3 h-3 rounded-full" style={{ backgroundColor: item.color }}></div>
                        <span className="text-sm text-gray-300">{item.name}: {item.value}</span>
                    </div>
                ))}
            </div>
        </div>
    );
}
