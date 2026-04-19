
import { useState, useEffect } from 'react'
import { api } from '../lib/api'
import { Page } from '../App'
import {
    RefreshCw, AlertTriangle, Clock, Mail, Calendar, CheckCircle,
    TrendingUp, Zap, ArrowRight
} from 'lucide-react'
import { formatDistanceToNow } from 'date-fns'

interface Props {
    onNavigate: (p: Page) => void
    addNotification: (msg: string, type?: any) => void
}

export default function Dashboard({ onNavigate, addNotification }: Props) {
    const [status, setStatus] = useState<any>(null)
    const [loading, setLoading] = useState(true)
    const [cycling, setCycling] = useState(false)

    const load = async () => {
        try {
            const data = await api.status()
            setStatus(data)
        } catch (e) {
            // Show mock data in offline mode
            setStatus(getMockStatus())
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => { load() }, [])

    const triggerCycle = async () => {
        setCycling(true)
        try {
            await api.triggerCycle('manual_dashboard')
            addNotification('Agent cycle triggered — checking your world...', 'info')
            setTimeout(load, 3000)
        } catch {
            addNotification('Could not trigger cycle — is the backend running?', 'error')
        } finally {
            setTimeout(() => setCycling(false), 2000)
        }
    }

    if (loading) return <PageSkeleton />

    const commitments = status?.commitments || {}
    const recentActions = status?.recent_actions || []
    const voiceProfile = status?.voice_profile || {}

    return (
        <div className="p-8 max-w-5xl mx-auto">
            {/* Header */}
            <div className="flex items-start justify-between mb-8">
                <div>
                    <h1 className="font-display text-3xl font-semibold text-ink-900 tracking-tight">
                        Good {getTimeOfDay()}
                    </h1>
                    <p className="text-ink-500 mt-1 font-body">
                        {new Date().toLocaleDateString('en-IN', { weekday: 'long', month: 'long', day: 'numeric' })}
                    </p>
                </div>
                <button
                    onClick={triggerCycle}
                    disabled={cycling}
                    className="btn-primary"
                >
                    <RefreshCw size={14} className={cycling ? 'animate-spin' : ''} />
                    {cycling ? 'Running...' : 'Run cycle'}
                </button>
            </div>

            {/* Alert banner if overdue */}
            {commitments.overdue > 0 && (
                <div className="mb-6 px-5 py-4 bg-red-50 border border-red-200 rounded-2xl flex items-center gap-3 animate-slide-up">
                    <AlertTriangle size={16} className="text-red-500 shrink-0" />
                    <span className="text-sm text-red-700 font-medium">
                        {commitments.overdue} commitment{commitments.overdue > 1 ? 's are' : ' is'} overdue
                    </span>
                    <button
                        onClick={() => onNavigate('commitments')}
                        className="ml-auto text-xs text-red-600 hover:text-red-800 font-medium flex items-center gap-1"
                    >
                        View <ArrowRight size={12} />
                    </button>
                </div>
            )}

            {/* Stats grid */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
                <StatCard
                    icon={<AlertTriangle size={14} className="text-red-500" />}
                    label="Overdue"
                    value={commitments.overdue ?? 0}
                    sub="commitments"
                    urgent={commitments.overdue > 0}
                    onClick={() => onNavigate('commitments')}
                />
                <StatCard
                    icon={<Clock size={14} className="text-gold-500" />}
                    label="Due today"
                    value={commitments.due_today ?? 0}
                    sub="commitments"
                    onClick={() => onNavigate('commitments')}
                />
                <StatCard
                    icon={<CheckCircle size={14} className="text-sage-500" />}
                    label="Completed"
                    value={commitments.done ?? 0}
                    sub="this week"
                    positive
                />
                <StatCard
                    icon={<TrendingUp size={14} className="text-ink-400" />}
                    label="Total tracked"
                    value={commitments.total ?? 0}
                    sub="commitments"
                />
            </div>

            {/* Two-column layout */}
            <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
                {/* Recent actions — wider */}
                <div className="lg:col-span-3 card p-6">
                    <div className="flex items-center justify-between mb-5">
                        <h2 className="font-display font-semibold text-ink-900 text-lg">Recent agent actions</h2>
                        <button onClick={() => onNavigate('actions')} className="btn-ghost text-xs">
                            View all <ArrowRight size={12} />
                        </button>
                    </div>

                    {recentActions.length === 0 ? (
                        <EmptyState
                            icon={<Zap size={20} className="text-ink-300" />}
                            title="No actions yet"
                            subtitle="Trigger a cycle to let the agent get to work"
                        />
                    ) : (
                        <div className="space-y-3">
                            {recentActions.slice(0, 6).map((action: any, i: number) => (
                                <ActionRow key={i} action={action} />
                            ))}
                        </div>
                    )}
                </div>

                {/* Right column */}
                <div className="lg:col-span-2 space-y-4">
                    {/* Quick actions */}
                    <div className="card p-5">
                        <h2 className="font-display font-semibold text-ink-900 mb-4">Quick actions</h2>
                        <div className="space-y-2">
                            <QuickAction icon={<Mail size={13} />} label="Triage inbox" onClick={() => onNavigate('inbox')} />
                            <QuickAction icon={<Calendar size={13} />} label="Today's meetings" onClick={() => onNavigate('calendar')} />
                            <QuickAction icon={<CheckCircle size={13} />} label="Commitments" onClick={() => onNavigate('commitments')} />
                        </div>
                    </div>

                    {/* Agent intelligence */}
                    <div className="card p-5">
                        <h2 className="font-display font-semibold text-ink-900 mb-4">Agent intelligence</h2>
                        <div className="space-y-3">
                            <IntelRow
                                label="Voice profile"
                                value={voiceProfile.trained_on ? `Trained on ${voiceProfile.trained_on} emails` : 'Not trained'}
                                badge={voiceProfile.formality}
                            />
                            <IntelRow
                                label="Confidence threshold"
                                value={`${((status?.confidence_threshold || 0.82) * 100).toFixed(0)}%`}
                                badge="autonomy"
                            />
                            <IntelRow
                                label="Next check"
                                value={status?.next_scheduled_check
                                    ? formatDistanceToNow(new Date(status.next_scheduled_check), { addSuffix: true })
                                    : 'Unscheduled'}
                            />
                        </div>
                    </div>
                </div>
            </div>
        </div>
    )
}

// ── Sub-components ─────────────────────────────────────────────────────────────

function StatCard({ icon, label, value, sub, urgent, positive, onClick }: any) {
    return (
        <div
            onClick={onClick}
            className={`stat-card ${onClick ? 'cursor-pointer hover:shadow-sm hover:-translate-y-0.5 transition-all duration-150' : ''}
        ${urgent ? 'bg-red-50 border-red-200' : ''}`}
        >
            <div className="flex items-center gap-2 text-xs text-ink-500 font-medium">
                {icon}
                {label}
            </div>
            <div className={`text-3xl font-display font-semibold mt-1
        ${urgent ? 'text-red-600' : positive ? 'text-sage-700' : 'text-ink-900'}`}>
                {value}
            </div>
            <div className="text-xs text-ink-400">{sub}</div>
        </div>
    )
}

function ActionRow({ action }: { action: any }) {
    const conf = parseFloat(action.confidence || 0)
    return (
        <div className="flex items-start gap-3 py-2 border-b border-ink-100 last:border-0">
            <div className={`mt-0.5 w-1.5 h-1.5 rounded-full shrink-0 mt-2
        ${conf > 0.9 ? 'bg-sage-500' : conf > 0.7 ? 'bg-gold-400' : 'bg-ink-300'}`} />
            <div className="flex-1 min-w-0">
                <p className="text-sm text-ink-700 truncate">{action.description || action.action_type}</p>
                <p className="text-xs text-ink-400 mt-0.5 font-mono">
                    {action.timestamp ? formatDistanceToNow(new Date(action.timestamp), { addSuffix: true }) : ''}
                    {action.confidence ? ` · ${(conf * 100).toFixed(0)}% confidence` : ''}
                </p>
            </div>
        </div>
    )
}

function QuickAction({ icon, label, onClick }: any) {
    return (
        <button
            onClick={onClick}
            className="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl hover:bg-ink-50 transition-colors text-left group"
        >
            <span className="text-ink-400 group-hover:text-ink-600">{icon}</span>
            <span className="text-sm text-ink-600 group-hover:text-ink-800 font-medium">{label}</span>
            <ArrowRight size={11} className="ml-auto text-ink-300 group-hover:text-ink-500" />
        </button>
    )
}

function IntelRow({ label, value, badge }: any) {
    return (
        <div className="flex items-center justify-between py-1">
            <span className="text-xs text-ink-500">{label}</span>
            <div className="flex items-center gap-2">
                {badge && (
                    <span className="badge bg-ink-100 text-ink-500 border-ink-200 text-xs">{badge}</span>
                )}
                <span className="text-xs font-medium text-ink-700">{value}</span>
            </div>
        </div>
    )
}

function EmptyState({ icon, title, subtitle }: any) {
    return (
        <div className="py-10 flex flex-col items-center gap-2 text-center">
            {icon}
            <p className="text-sm font-medium text-ink-600">{title}</p>
            <p className="text-xs text-ink-400">{subtitle}</p>
        </div>
    )
}

function PageSkeleton() {
    return (
        <div className="p-8 max-w-5xl mx-auto space-y-6 animate-pulse">
            <div className="h-10 bg-ink-200 rounded-xl w-48" />
            <div className="grid grid-cols-4 gap-4">
                {[...Array(4)].map((_, i) => (
                    <div key={i} className="h-24 bg-ink-100 rounded-2xl" />
                ))}
            </div>
            <div className="grid grid-cols-5 gap-6">
                <div className="col-span-3 h-72 bg-ink-100 rounded-2xl" />
                <div className="col-span-2 space-y-4">
                    <div className="h-32 bg-ink-100 rounded-2xl" />
                    <div className="h-32 bg-ink-100 rounded-2xl" />
                </div>
            </div>
        </div>
    )
}

function getTimeOfDay() {
    const h = new Date().getHours()
    if (h < 12) return 'morning'
    if (h < 17) return 'afternoon'
    return 'evening'
}

function getMockStatus() {
    return {
        status: 'online',
        commitments: { total: 12, pending: 7, done: 5, overdue: 2, due_today: 3, due_this_week: 4 },
        recent_actions: [
            { action_type: 'triage_email', description: 'Triaged 5 emails — 2 urgent surfaced', confidence: '0.91', timestamp: new Date(Date.now() - 1800000).toISOString() },
            { action_type: 'commitment_reminder', description: 'Reminded: Send roadmap review by EOD', confidence: '0.97', timestamp: new Date(Date.now() - 3600000).toISOString() },
            { action_type: 'draft_email', description: 'Drafted reply to Priya re: API spec', confidence: '0.84', timestamp: new Date(Date.now() - 7200000).toISOString() },
        ],
        voice_profile: { trained_on: 234, formality: 'semi-formal', last_updated: new Date(Date.now() - 86400000).toISOString() },
        confidence_threshold: 0.82,
        next_scheduled_check: new Date(Date.now() + 1200000).toISOString(),
    }
}