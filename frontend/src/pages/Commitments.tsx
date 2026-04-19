// src/pages/Commitments.tsx
import { useState, useEffect } from 'react'
import { api } from '../lib/api'
import { CheckCircle, Clock, AlertTriangle, RefreshCw, User, Calendar, ArrowUpRight } from 'lucide-react'
import { formatDistanceToNow, format, isPast } from 'date-fns'

export default function Commitments({ addNotification }: any) {
    const [commitments, setCommitments] = useState<any[]>([])
    const [stats, setStats] = useState<any>({})
    const [loading, setLoading] = useState(true)
    const [filter, setFilter] = useState<'all' | 'mine' | 'theirs' | 'overdue'>('all')

    const load = async () => {
        setLoading(true)
        try {
            const data = await api.commitments()
            setCommitments(data.commitments)
            setStats(data.stats)
        } catch {
            setCommitments(MOCK_COMMITMENTS)
            setStats({ total: 7, pending: 5, done: 2, overdue: 1, due_today: 2, due_this_week: 3 })
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => { load() }, [])

    const complete = async (id: string) => {
        try {
            await api.completeCommitment(id)
            setCommitments(prev => prev.map(c => c.id === id ? { ...c, status: 'done' } : c))
            addNotification('Commitment marked complete', 'success')
        } catch {
            // Optimistic update anyway for demo
            setCommitments(prev => prev.map(c => c.id === id ? { ...c, status: 'done' } : c))
            addNotification('Marked complete', 'success')
        }
    }

    const filtered = commitments.filter(c => {
        if (c.status === 'done') return false
        if (filter === 'mine') return c.committed_by === 'me'
        if (filter === 'theirs') return c.committed_by !== 'me'
        if (filter === 'overdue') return c.overdue || (c.due_date && isPast(new Date(c.due_date)))
        return true
    })

    return (
        <div className="p-8 max-w-4xl mx-auto">
            <div className="flex items-center justify-between mb-8">
                <div>
                    <h1 className="font-display text-3xl font-semibold text-ink-900">Commitments</h1>
                    <p className="text-ink-500 mt-1 text-sm">
                        Every promise tracked — nothing drops
                    </p>
                </div>
                <button onClick={load} className="btn-secondary">
                    <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
                    Refresh
                </button>
            </div>

            {/* Stats row */}
            <div className="grid grid-cols-4 gap-3 mb-6">
                {[
                    { label: 'Total', value: stats.total ?? 0, color: 'text-ink-900' },
                    { label: 'Overdue', value: stats.overdue ?? 0, color: 'text-red-600', urgent: stats.overdue > 0 },
                    { label: 'Due today', value: stats.due_today ?? 0, color: 'text-gold-600' },
                    { label: 'Completed', value: stats.done ?? 0, color: 'text-sage-600' },
                ].map(s => (
                    <div key={s.label} className={`stat-card ${s.urgent ? 'bg-red-50 border-red-200' : ''}`}>
                        <span className="text-xs text-ink-400">{s.label}</span>
                        <span className={`text-2xl font-display font-semibold ${s.color}`}>{s.value}</span>
                    </div>
                ))}
            </div>

            {/* Filter */}
            <div className="flex items-center gap-2 mb-6">
                {(['all', 'mine', 'theirs', 'overdue'] as const).map(f => (
                    <button
                        key={f}
                        onClick={() => setFilter(f)}
                        className={`px-3 py-1.5 rounded-xl text-xs font-medium capitalize transition-all
              ${filter === f ? 'bg-ink-900 text-white' : 'bg-white border border-ink-200 text-ink-500 hover:border-ink-300'}`}
                    >
                        {f === 'mine' ? 'My promises' : f === 'theirs' ? "Their promises" : f}
                    </button>
                ))}
            </div>

            {loading ? (
                <div className="space-y-3">
                    {[...Array(5)].map((_, i) => (
                        <div key={i} className="h-20 bg-ink-100 rounded-2xl animate-pulse" />
                    ))}
                </div>
            ) : (
                <div className="space-y-3">
                    {filtered.map(c => (
                        <CommitmentCard key={c.id} commitment={c} onComplete={() => complete(c.id)} />
                    ))}
                    {filtered.length === 0 && (
                        <div className="text-center py-16 text-ink-400">
                            <CheckCircle size={32} className="mx-auto mb-3 opacity-30" />
                            <p className="text-sm">No commitments in this view</p>
                        </div>
                    )}
                </div>
            )}
        </div>
    )
}

function CommitmentCard({ commitment: c, onComplete }: any) {
    const isOverdue = c.overdue || (c.due_date && isPast(new Date(c.due_date)) && c.status === 'pending')
    const isDone = c.status === 'done'
    const isMe = c.committed_by === 'me'

    const dueLabel = () => {
        if (!c.due_date && !c.due_relative) return null
        if (c.due_relative) return c.due_relative
        try {
            const d = new Date(c.due_date)
            if (isOverdue) return `${formatDistanceToNow(d)} overdue`
            return `Due ${formatDistanceToNow(d, { addSuffix: true })}`
        } catch { return c.due_date }
    }

    return (
        <div className={`card p-5 transition-all duration-200
      ${isDone ? 'opacity-50' : ''}
      ${isOverdue && !isDone ? 'border-red-200 bg-red-50/20' : ''}`}>
            <div className="flex items-start gap-4">
                {/* Status icon */}
                <div className={`mt-0.5 shrink-0 w-8 h-8 rounded-xl flex items-center justify-center
          ${isDone ? 'bg-sage-100' : isOverdue ? 'bg-red-100' : isMe ? 'bg-ink-100' : 'bg-gold-50'}`}>
                    {isDone
                        ? <CheckCircle size={14} className="text-sage-600" />
                        : isOverdue
                            ? <AlertTriangle size={14} className="text-red-500" />
                            : isMe
                                ? <ArrowUpRight size={14} className="text-ink-500" />
                                : <Clock size={14} className="text-gold-600" />
                    }
                </div>

                <div className="flex-1 min-w-0">
                    <p className={`text-sm font-medium ${isDone ? 'line-through text-ink-400' : 'text-ink-800'}`}>
                        {c.description}
                    </p>
                    <div className="flex items-center gap-3 mt-1.5 flex-wrap">
                        <span className={`text-xs font-medium px-2 py-0.5 rounded-full
              ${isMe ? 'bg-ink-100 text-ink-600' : 'bg-gold-50 text-gold-700'}`}>
                            {isMe ? 'Your promise' : `${c.committed_by}'s promise`}
                        </span>
                        {c.committed_to && (
                            <span className="flex items-center gap-1 text-xs text-ink-400">
                                <User size={10} />
                                to {c.committed_to}
                            </span>
                        )}
                        {dueLabel() && (
                            <span className={`flex items-center gap-1 text-xs font-medium
                ${isOverdue ? 'text-red-600' : 'text-ink-400'}`}>
                                <Calendar size={10} />
                                {dueLabel()}
                            </span>
                        )}
                        {c.confidence && (
                            <span className="text-xs text-ink-300 font-mono">
                                {(c.confidence * 100).toFixed(0)}% confident
                            </span>
                        )}
                    </div>
                </div>

                {!isDone && (
                    <button
                        onClick={onComplete}
                        className="btn-ghost text-xs shrink-0 text-sage-600 hover:bg-sage-50 hover:text-sage-800"
                    >
                        <CheckCircle size={13} />
                        Done
                    </button>
                )}
            </div>
        </div>
    )
}

const MOCK_COMMITMENTS = [
    {
        id: 'c1', description: 'Send updated roadmap review to Priya before sync',
        committed_by: 'me', committed_to: 'priya@company.com',
        due_date: new Date(Date.now() - 3600000).toISOString(),
        confidence: 0.96, status: 'pending', overdue: true,
        source_type: 'email'
    },
    {
        id: 'c2', description: 'Follow up with design team about onboarding flow',
        committed_by: 'me', committed_to: 'priya@company.com',
        due_date: new Date(Date.now() + 4 * 3600000).toISOString(),
        confidence: 0.88, status: 'pending', overdue: false,
        source_type: 'email'
    },
    {
        id: 'c3', description: 'Clarify auth flow spec for API integration',
        committed_by: 'me', committed_to: 'alex@partner.com',
        due_date: new Date(Date.now() + 8 * 3600000).toISOString(),
        confidence: 0.82, status: 'pending', overdue: false,
        source_type: 'email'
    },
    {
        id: 'c4', description: 'Send updated spec after auth flow clarification',
        committed_by: 'alex@partner.com', committed_to: 'me',
        due_date: new Date(Date.now() + 24 * 3600000).toISOString(),
        confidence: 0.91, status: 'pending', overdue: false,
        source_type: 'email'
    },
    {
        id: 'c5', description: 'Share Q2 budget numbers before all-hands',
        committed_by: 'manager@company.com', committed_to: 'me',
        due_relative: 'Before next all-hands',
        confidence: 0.79, status: 'pending', overdue: false,
        source_type: 'email'
    },
]