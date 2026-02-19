import { AlertTriangle, CheckCircle, ShieldAlert } from 'lucide-react';
import clsx from 'clsx';

export default function RiskScoreCard({ riskScore, isHighRisk, label, riskFactors = [] }) {
    if (riskScore === null) {
        return (
            <div className="glass-panel p-6 flex flex-col items-center justify-center text-gray-400 h-full min-h-[200px]">
                <span className="text-lg">Enter transaction details to analyze risk.</span>
            </div>
        );
    }

    const colorClass = isHighRisk ? "text-red-500" : "text-emerald-400";
    const bgClass = isHighRisk ? "bg-red-500/10 border-red-500/20" : "bg-emerald-500/10 border-emerald-500/20";
    const Icon = isHighRisk ? ShieldAlert : CheckCircle;

    return (
        <div className={clsx("glass-panel p-8 flex flex-col items-center justify-center transition-all duration-500", bgClass)}>
            <div className={clsx("p-4 rounded-full mb-4 bg-white/5", colorClass)}>
                <Icon size={48} />
            </div>

            <h2 className="text-xl font-medium text-gray-300">Risk Assessment</h2>

            <div className="text-6xl font-bold my-4 flex items-baseline gap-1">
                <span className={colorClass}>{Math.round(riskScore)}</span>
                <span className="text-xl text-gray-500">/ 100</span>
            </div>

            <div className={clsx("px-4 py-1 rounded-full text-sm font-bold tracking-wider", colorClass, "bg-white/5")}>
                {label}
            </div>

            {isHighRisk && (
                <div className="mt-6 flex flex-col gap-2 w-full">
                    <div className="flex items-center gap-2 text-red-400 text-sm bg-red-950/30 px-3 py-2 rounded justify-center">
                        <AlertTriangle size={16} />
                        <span>Automatic Flag: Admin Notified</span>
                    </div>
                    {riskFactors && riskFactors.map((reason, i) => (
                        <div key={i} className="text-xs text-red-300 bg-red-900/10 px-2 py-1 rounded text-center border border-red-500/10 opacity-80">
                            • {reason}
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
