// src/pages/ActionLog.tsx
import { useState, useEffect } from 'react'
import { api } from '../lib/api'
import { Activity, RefreshCw, CheckCircle, XCircle, Clock, Shield } from 'lucide-react'
import { formatDistanceToNow, format } from 'date-fns'

export default function ActionLog({ addNotification }: any) {
    const [actions, setActions] = useState<any[]>([])
    const [loading, setLoading] = useState(true)
    const [filter, setFilter] = useState<'all' | 'autonomous' | 'pending'>('all')

    const load = async () => {
        setLoading(true)
        try {
            const data = await api.actions(100)
            setActions(data.actions)
        } catch {
            setActions(MOCK_ACTIONS)
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => { load() }, [])

    const resolve = async (actionId: string, approved: boolean) => {
        try {
            await api.approveAction(actionId, approved)
            setActions(prev => prev.map(a =>
                a.id === actionId
                    ? { ...a, status: approved ? 'completed' : 'rolled_back', user_feedback: approved ? 'approved' : 'rejected' }
                    : a
            ))
            addNotification(approved ? 'Action approved' : 'Action rejected', approved ? 'success' : 'info')
        } catch {
            addNotification('Could not resolve action', 'error')
        }
    }

    const filtered = actions.filter(a => {
        if (filter === 'autonomous') return a.status === 'completed' && !a.requires_approval
        if (filter === 'pending') return a.status === 'pending_approval'
        return true
    })

    const pendingCount = actions.filter(a => a.status === 'pending_approval').length

    return (
        <div className="p-8 max-w-4xl mx-auto">
            <div className="flex items-center justify-between mb-8">
                <div>
                    <h1 className="font-display text-3xl font-semibold text-ink-900">Action Log</h1>
                    <p className="text-ink-500 mt-1 text-sm">
                        Every autonomous action the agent took — and why
                    </p>
                </div>
                <button onClick={load} className="btn-secondary">
                    <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
                    Refresh
                </button>
            </div>

            {/* Pending approvals banner */}
            {pendingCount > 0 && (
                <div className="mb-6 px-5 py-4 bg-gold-50 border border-gold-200 rounded-2xl flex items-center gap-3">
                    <Clock size={15} className="text-gold-600 shrink-0" />
                    <span className="text-sm text-gold-800 font-medium">
                        {pendingCount} action{pendingCount > 1 ? 's' : ''} waiting for your approval
                    </span>
                    <button onClick={() => setFilter('pending')} className="ml-auto text-xs text-gold-700 font-medium hover:text-gold-900">
                        Review →
                    </button>
                </div>
            )}

            {/* Filter tabs */}
            <div className="flex items-center gap-2 mb-6">
                {[
                    { id: 'all', label: 'All actions' },
                    { id: 'pending', label: `Pending approval ${pendingCount > 0 ? `(${pendingCount})` : ''}` },
                    { id: 'autonomous', label: 'Autonomous' },
                ].map(f => (
                    <button
                        key={f.id}
                        onClick={() => setFilter(f.id as any)}
                        className={`px-3 py-1.5 rounded-xl text-xs font-medium transition-all
              ${filter === f.id ? 'bg-ink-900 text-white' : 'bg-white border border-ink-200 text-ink-500 hover:border-ink-300'}`}
                    >
                        {f.label}
                    </button>
                ))}
            </div>

            {loading ? (
                <div className="space-y-3">
                    {[...Array(6)].map((_, i) => (
                        <div key={i} className="h-20 bg-ink-100 rounded-2xl animate-pulse" />
                    ))}
                </div>
            ) : (
                <div className="space-y-3">
                    {filtered.map(action => (
                        <ActionCard key={action.id} action={action} onResolve={resolve} />
                    ))}
                    {filtered.length === 0 && (
                        <div className="text-center py-16 text-ink-400">
                            <Activity size={32} className="mx-auto mb-3 opacity-30" />
                            <p className="text-sm">No actions in this view</p>
                            <p className="text-xs mt-1">Run a cycle to see the agent work</p>
                        </div>
                    )}
                </div>
            )}
        </div>
    )
}

function ActionCard({ action, onResolve }: any) {
    const [expanded, setExpanded] = useState(false)
    const isPending = action.status === 'pending_approval'
    const isRolledBack = action.status === 'rolled_back'
    const conf = parseFloat(action.confidence || 0)

    const confColor = conf > 0.9 ? 'text-sage-600 bg-sage-50 border-sage-200'
        : conf > 0.7 ? 'text-gold-700 bg-gold-50 border-gold-200'
            : 'text-red-600 bg-red-50 border-red-200'

    return (
        <div className={`card transition-all duration-200
      ${isPending ? 'border-gold-300 bg-gold-50/20' : ''}
      ${isRolledBack ? 'opacity-60' : ''}`}>
            <div className="p-5">
                <div className="flex items-start gap-4">
                    {/* Icon */}
                    <div className={`shrink-0 w-8 h-8 rounded-xl flex items-center justify-center
            ${isPending ? 'bg-gold-100' : action.user_feedback === 'approved' ? 'bg-sage-100' :
                            isRolledBack ? 'bg-red-100' : 'bg-ink-100'}`}>
                        {isPending
                            ? <Clock size={14} className="text-gold-600" />
                            : action.user_feedback === 'approved'
                                ? <CheckCircle size={14} className="text-sage-600" />
                                : isRolledBack
                                    ? <XCircle size={14} className="text-red-500" />
                                    : <Shield size={14} className="text-ink-500" />
                        }
                    </div>

                    <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-xs font-mono text-ink-400 uppercase tracking-wider">
                                {action.action_type?.replace(/_/g, ' ')}
                            </span>
                            {action.confidence && (
                                <span className={`text-xs font-mono px-2 py-0.5 rounded-full border ${confColor}`}>
                                    {(conf * 100).toFixed(0)}%
                                </span>
                            )}
                            {action.reversible === false && (
                                <span className="badge bg-red-50 text-red-600 border-red-200">irreversible</span>
                            )}
                        </div>
                        <p className="text-sm font-medium text-ink-800 mt-0.5 leading-snug">
                            {action.description}
                        </p>
                        <p className="text-xs text-ink-400 mt-1">
                            {action.timestamp
                                ? formatDistanceToNow(new Date(action.timestamp), { addSuffix: true })
                                : ''}
                        </p>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                        {isPending && (
                            <>
                                <button
                                    onClick={() => onResolve(action.id, false)}
                                    className="w-7 h-7 rounded-lg border border-red-200 text-red-500 hover:bg-red-50 flex items-center justify-center transition-colors"
                                >
                                    <XCircle size={13} />
                                </button>
                                <button
                                    onClick={() => onResolve(action.id, true)}
                                    className="w-7 h-7 rounded-lg border border-sage-200 text-sage-600 hover:bg-sage-50 flex items-center justify-center transition-colors"
                                >
                                    <CheckCircle size={13} />
                                </button>
                            </>
                        )}
                        {action.reasoning && (
                            <button
                                onClick={() => setExpanded(!expanded)}
                                className="text-xs text-ink-400 hover:text-ink-600 px-2"
                            >
                                {expanded ? 'Less' : 'Why?'}
                            </button>
                        )}
                    </div>
                </div>

                {expanded && action.reasoning && (
                    <div className="mt-3 pt-3 border-t border-ink-100 animate-slide-up">
                        <p className="text-xs text-ink-500 leading-relaxed">
                            <span className="font-medium text-ink-700">Reasoning: </span>
                            {action.reasoning}
                        </p>
                    </div>
                )}
            </div>
        </div>
    )
}

const MOCK_ACTIONS = [
    {
        id: 'a1', action_type: 'triage_email', status: 'completed',
        description: 'Triaged 6 emails — surfaced 2 urgent, 3 waiting, 1 ignore',
        confidence: '0.91', reasoning: 'Confidence above threshold (0.91 > 0.82). Email classification is read-only and reversible.',
        reversible: true, timestamp: new Date(Date.now() - 1800000).toISOString(),
    },
    {
        id: 'a2', action_type: 'commitment_reminder', status: 'pending_approval',
        description: 'Draft notification: "Roadmap review to Priya is overdue by 1 hour"',
        confidence: '0.97', reasoning: 'High confidence commitment is overdue. Requesting approval before sending notification.',
        reversible: true, timestamp: new Date(Date.now() - 600000).toISOString(),
    },
    {
        id: 'a3', action_type: 'draft_email', status: 'completed',
        description: 'Drafted reply to alex@partner.com re: auth flow (voice match: 84%)',
        confidence: '0.84', reasoning: 'Email has awaiting question. Draft only — never sent without user approval.',
        reversible: true, timestamp: new Date(Date.now() - 7200000).toISOString(),
    },
    {
        id: 'a4', action_type: 'meeting_prep', status: 'completed',
        description: 'Prepared brief for Q2 Roadmap Review (30 min before meeting)',
        confidence: '0.99', reasoning: 'Meeting prep is scheduled, non-destructive, and time-sensitive.',
        reversible: true, timestamp: new Date(Date.now() - 10800000).toISOString(),
    },
    {
        id: 'a5', action_type: 'extract_commitments', status: 'completed',
        description: 'Found 3 new commitments in Priya\'s email thread',
        confidence: '0.88', reasoning: 'Commitment extraction is read-only. Added to tracker.',
        reversible: true, timestamp: new Date(Date.now() - 14400000).toISOString(),
    },
]