// src/pages/Inbox.tsx
import { useState, useEffect } from 'react'
import { api } from '../lib/api'
import { RefreshCw, Mail, Sparkles, ChevronDown, ChevronUp, Send } from 'lucide-react'

const URGENCY_LABELS: Record<string, string> = {
    URGENT: 'badge-urgent',
    WAITING: 'badge-waiting',
    FYI: 'badge-fyi',
    IGNORE: 'badge-ignore',
}

export default function Inbox({ addNotification }: any) {
    const [emails, setEmails] = useState<any[]>([])
    const [loading, setLoading] = useState(true)
    const [expanded, setExpanded] = useState<string | null>(null)
    const [drafting, setDrafting] = useState<string | null>(null)
    const [draftIntent, setDraftIntent] = useState('')
    const [draft, setDraft] = useState<any>(null)
    const [filter, setFilter] = useState<string>('ALL')

    const load = async () => {
        setLoading(true)
        try {
            const data = await api.emails({ max_results: 20 })
            setEmails(data.emails)
        } catch {
            setEmails(MOCK_EMAILS)
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => { load() }, [])

    const draftReply = async (emailId: string) => {
        if (!draftIntent.trim()) return
        setDrafting(emailId)
        try {
            const result = await api.draftReply(emailId, draftIntent)
            setDraft(result)
            addNotification('Draft ready — review before sending', 'success')
        } catch {
            addNotification('Draft generation failed', 'error')
        } finally {
            setDrafting(null)
        }
    }

    const filtered = filter === 'ALL'
        ? emails
        : emails.filter(e => e.triage?.urgency === filter)

    const urgencyCounts = emails.reduce((acc: any, e: any) => {
        const u = e.triage?.urgency || 'FYI'
        acc[u] = (acc[u] || 0) + 1
        return acc
    }, {})

    return (
        <div className="p-8 max-w-4xl mx-auto">
            <div className="flex items-center justify-between mb-8">
                <div>
                    <h1 className="font-display text-3xl font-semibold text-ink-900">Inbox</h1>
                    <p className="text-ink-500 mt-1 text-sm">{emails.length} emails — agent triaged</p>
                </div>
                <button onClick={load} className="btn-secondary">
                    <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
                    Refresh
                </button>
            </div>

            {/* Filter tabs */}
            <div className="flex items-center gap-2 mb-6">
                {['ALL', 'URGENT', 'WAITING', 'FYI', 'IGNORE'].map(f => (
                    <button
                        key={f}
                        onClick={() => setFilter(f)}
                        className={`px-3 py-1.5 rounded-xl text-xs font-medium transition-all
              ${filter === f
                                ? 'bg-ink-900 text-white'
                                : 'bg-white border border-ink-200 text-ink-500 hover:border-ink-300'}`}
                    >
                        {f} {f !== 'ALL' && urgencyCounts[f] ? `(${urgencyCounts[f]})` : ''}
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
                    {filtered.map((email: any) => (
                        <EmailCard
                            key={email.id}
                            email={email}
                            expanded={expanded === email.id}
                            onToggle={() => setExpanded(expanded === email.id ? null : email.id)}
                            onDraft={(intent: string) => {
                                setDraftIntent(intent)
                                draftReply(email.id)
                            }}
                            drafting={drafting === email.id}
                            draft={draft?.email_id === email.id ? draft : null}
                        />
                    ))}
                    {filtered.length === 0 && (
                        <div className="text-center py-16 text-ink-400">
                            <Mail size={32} className="mx-auto mb-3 opacity-30" />
                            <p>No emails in this category</p>
                        </div>
                    )}
                </div>
            )}
        </div>
    )
}

function EmailCard({ email, expanded, onToggle, onDraft, drafting, draft }: any) {
    const [intent, setIntent] = useState('')
    const urgency = email.triage?.urgency || 'FYI'

    return (
        <div className={`card transition-all duration-200 ${expanded ? 'shadow-sm' : ''}`}>
            <div
                className="flex items-start gap-4 p-5 cursor-pointer"
                onClick={onToggle}
            >
                {/* Avatar */}
                <div className="w-9 h-9 rounded-xl bg-ink-100 flex items-center justify-center text-xs font-semibold text-ink-600 shrink-0">
                    {(email.from || '?').charAt(0).toUpperCase()}
                </div>

                <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                        <span className="text-sm font-medium text-ink-800 truncate">
                            {email.from?.split('@')[0] || 'Unknown'}
                        </span>
                        <span className={URGENCY_LABELS[urgency]}>
                            {urgency}
                        </span>
                        {email.triage?.confidence && (
                            <span className="text-xs text-ink-400 font-mono">
                                {(email.triage.confidence * 100).toFixed(0)}%
                            </span>
                        )}
                    </div>
                    <p className="text-sm text-ink-700 font-medium truncate">{email.subject}</p>
                    <p className="text-xs text-ink-400 mt-0.5 truncate">{email.snippet}</p>
                </div>

                <button className="text-ink-300 hover:text-ink-600 shrink-0 mt-1">
                    {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                </button>
            </div>

            {expanded && (
                <div className="px-5 pb-5 border-t border-ink-100 animate-slide-up">
                    {/* Triage reasoning */}
                    {email.triage?.reasoning && (
                        <div className="mt-4 px-3 py-2.5 bg-ink-50 rounded-xl text-xs text-ink-600 border border-ink-100">
                            <span className="font-medium text-ink-800">Agent reasoning: </span>
                            {email.triage.reasoning}
                        </div>
                    )}

                    {/* Email body */}
                    <div className="mt-4 text-sm text-ink-700 whitespace-pre-wrap leading-relaxed">
                        {email.body || email.snippet}
                    </div>

                    {/* Draft reply section */}
                    {urgency !== 'IGNORE' && !draft && (
                        <div className="mt-5 flex items-center gap-2">
                            <input
                                className="input flex-1 text-sm"
                                placeholder="What should the reply say? (e.g. 'Confirm the meeting and ask for agenda')"
                                value={intent}
                                onChange={e => setIntent(e.target.value)}
                                onKeyDown={e => e.key === 'Enter' && onDraft(intent)}
                            />
                            <button
                                onClick={() => onDraft(intent)}
                                disabled={drafting || !intent.trim()}
                                className="btn-primary whitespace-nowrap"
                            >
                                <Sparkles size={13} className={drafting ? 'animate-spin' : ''} />
                                {drafting ? 'Drafting...' : 'Draft reply'}
                            </button>
                        </div>
                    )}

                    {/* Draft result */}
                    {draft && (
                        <div className="mt-4 animate-slide-up">
                            <div className="flex items-center gap-2 mb-2">
                                <Sparkles size={13} className="text-gold-500" />
                                <span className="text-xs font-medium text-ink-600">
                                    Draft — {(draft.confidence * 100).toFixed(0)}% voice match
                                </span>
                            </div>
                            <textarea
                                className="input w-full h-40 resize-none font-body text-sm"
                                defaultValue={draft.draft}
                            />
                            <div className="flex justify-end gap-2 mt-2">
                                <button className="btn-secondary text-xs">Edit & send</button>
                                <button className="btn-ghost text-xs">Discard</button>
                            </div>
                        </div>
                    )}
                </div>
            )}
        </div>
    )
}

const MOCK_EMAILS = [
    {
        id: 'mock_001', from: 'priya@company.com', subject: 'Re: Q2 roadmap review — agenda attached',
        snippet: "Hey, I've attached the updated roadmap. Can you review before our sync tomorrow?",
        body: "Hey,\n\nI've attached the updated Q2 roadmap with your feedback incorporated. Can you review it before our sync tomorrow at 2pm? Specifically wanted your thoughts on the mobile section.\n\nThanks\nPriya",
        triage: { urgency: 'URGENT', confidence: 0.88, reasoning: 'Contains direct review request with tomorrow deadline. Sender is a known collaborator.' }
    },
    {
        id: 'mock_002', from: 'billing@contractor.io', subject: 'Invoice #4821 — Due April 15',
        snippet: "Your invoice for March services is attached.",
        body: "Please find attached invoice #4821 for March services. Due: April 15.",
        triage: { urgency: 'WAITING', confidence: 0.82, reasoning: 'Financial obligation with due date — needs acknowledgement.' }
    },
    {
        id: 'mock_003', from: 'newsletter@techcrunch.com', subject: 'Top AI stories this week',
        snippet: "This week in AI: OpenAI launches...",
        body: "Top stories in AI this week...",
        triage: { urgency: 'IGNORE', confidence: 0.95, reasoning: 'Newsletter — no action required.' }
    },
    {
        id: 'mock_004', from: 'alex@partner.com', subject: 'Quick question on the API spec',
        snippet: "One clarification on the auth flow...",
        body: "Hi,\n\nOne clarification on the auth flow — should the refresh token be in the initial handshake?\n\nBest, Alex",
        triage: { urgency: 'WAITING', confidence: 0.79, reasoning: 'Technical question awaiting your response before they can proceed.' }
    },
]