// src/pages/Chat.tsx
import { useState, useRef, useEffect } from 'react'
import { api } from '../lib/api'
import { Send, Zap, User, Loader } from 'lucide-react'

interface Message {
    id: string
    role: 'user' | 'assistant'
    content: string
    timestamp: string
}

const SUGGESTIONS = [
    "What needs my attention right now?",
    "What commitments are overdue?",
    "Prepare me for my next meeting",
    "Draft a reply to Priya's email",
    "What patterns have you noticed this week?",
    "What did I promise to send by end of week?",
]

export default function Chat({ addNotification }: any) {
    const [messages, setMessages] = useState<Message[]>([
        {
            id: 'welcome',
            role: 'assistant',
            content: "Good to see you. I've been monitoring your inbox, calendar, and commitments.\n\nAsk me anything — or I can give you a full status update right now.",
            timestamp: new Date().toISOString()
        }
    ])
    const [input, setInput] = useState('')
    const [loading, setLoading] = useState(false)
    const bottomRef = useRef<HTMLDivElement>(null)
    const inputRef = useRef<HTMLInputElement>(null)

    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
    }, [messages])

    const send = async (text?: string) => {
        const msg = (text || input).trim()
        if (!msg || loading) return

        const userMsg: Message = {
            id: Math.random().toString(36).slice(2),
            role: 'user',
            content: msg,
            timestamp: new Date().toISOString()
        }

        setMessages(prev => [...prev, userMsg])
        setInput('')
        setLoading(true)

        try {
            const data = await api.chat(msg)
            const assistantMsg: Message = {
                id: Math.random().toString(36).slice(2),
                role: 'assistant',
                content: data.response,
                timestamp: data.timestamp
            }
            setMessages(prev => [...prev, assistantMsg])
        } catch {
            // Show a graceful offline response
            setMessages(prev => [...prev, {
                id: Math.random().toString(36).slice(2),
                role: 'assistant',
                content: getMockResponse(msg),
                timestamp: new Date().toISOString()
            }])
        } finally {
            setLoading(false)
            inputRef.current?.focus()
        }
    }

    return (
        <div className="flex flex-col h-screen">
            {/* Header */}
            <div className="px-8 py-6 border-b border-ink-100 bg-white shrink-0">
                <h1 className="font-display text-2xl font-semibold text-ink-900">Chat</h1>
                <p className="text-ink-500 text-sm mt-0.5">Direct line to your Chief of Staff</p>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto px-8 py-6 space-y-6">
                {messages.map(msg => (
                    <MessageBubble key={msg.id} message={msg} />
                ))}

                {loading && (
                    <div className="flex items-start gap-3 animate-slide-up">
                        <div className="w-8 h-8 rounded-xl bg-ink-900 flex items-center justify-center shrink-0">
                            <Zap size={13} className="text-gold-300" />
                        </div>
                        <div className="bg-white border border-ink-200 rounded-2xl rounded-tl-sm px-4 py-3">
                            <div className="flex items-center gap-1.5">
                                <span className="w-1.5 h-1.5 bg-ink-400 rounded-full animate-bounce [animation-delay:0ms]" />
                                <span className="w-1.5 h-1.5 bg-ink-400 rounded-full animate-bounce [animation-delay:150ms]" />
                                <span className="w-1.5 h-1.5 bg-ink-400 rounded-full animate-bounce [animation-delay:300ms]" />
                            </div>
                        </div>
                    </div>
                )}

                {/* Suggestions — only show when just welcome message */}
                {messages.length === 1 && (
                    <div className="animate-slide-up">
                        <p className="text-xs text-ink-400 mb-3 uppercase tracking-wider font-medium">Suggested</p>
                        <div className="flex flex-wrap gap-2">
                            {SUGGESTIONS.map(s => (
                                <button
                                    key={s}
                                    onClick={() => send(s)}
                                    className="text-xs px-3 py-2 rounded-xl bg-white border border-ink-200 text-ink-600
                             hover:border-ink-400 hover:text-ink-800 transition-all"
                                >
                                    {s}
                                </button>
                            ))}
                        </div>
                    </div>
                )}

                <div ref={bottomRef} />
            </div>

            {/* Input */}
            <div className="px-8 py-5 border-t border-ink-100 bg-white shrink-0">
                <div className="flex items-center gap-3">
                    <input
                        ref={inputRef}
                        className="input flex-1"
                        placeholder="Ask your Chief of Staff anything..."
                        value={input}
                        onChange={e => setInput(e.target.value)}
                        onKeyDown={e => e.key === 'Enter' && !e.shiftKey && send()}
                        disabled={loading}
                    />
                    <button
                        onClick={() => send()}
                        disabled={loading || !input.trim()}
                        className="btn-primary w-10 h-10 !px-0 !py-0 justify-center"
                    >
                        {loading ? <Loader size={14} className="animate-spin" /> : <Send size={14} />}
                    </button>
                </div>
            </div>
        </div>
    )
}

function MessageBubble({ message }: { message: Message }) {
    const isUser = message.role === 'user'

    return (
        <div className={`flex items-start gap-3 animate-slide-up ${isUser ? 'flex-row-reverse' : ''}`}>
            {/* Avatar */}
            <div className={`w-8 h-8 rounded-xl flex items-center justify-center shrink-0
  ${isUser ? 'bg-night-200' : 'bg-night-700'}`}>
                {isUser
                    ? <User size={13} className="text-night-600" />
                    : <Zap size={13} className="text-gold-400" />
                }
            </div>

            {/* Bubble */}
            <div className={`max-w-lg px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap
  ${isUser
                    ? 'bg-night-700 text-white rounded-2xl rounded-tr-sm'
                    : 'bg-white border border-night-100 text-night-800 rounded-2xl rounded-tl-sm'
                }`}>
                {message.content}
            </div>
        </div>
    )
}

function getMockResponse(msg: string): string {
    const m = msg.toLowerCase()
    if (m.includes('attention') || m.includes('right now')) {
        return "Here's what needs your attention right now:\n\n1. 🔴 **Overdue:** Send roadmap review to Priya — she's waiting before tomorrow's sync\n2. 🟡 **Today:** Clarify auth flow for Alex (he's blocked on the spec)\n3. 📅 **In 90 min:** Q2 Roadmap Review — I've prepared a brief, want me to surface it?\n\nEverything else can wait."
    }
    if (m.includes('commit') || m.includes('overdue') || m.includes('promise')) {
        return "You have 2 overdue commitments:\n\n• Send roadmap review to Priya (overdue by ~2h)\n• Follow up with design team about onboarding flow (overdue since yesterday)\n\nAnd 3 due today:\n• Clarify API auth flow for Alex\n• Review invoice #4821\n• Prep agenda for 1:1 with manager\n\nWant me to draft a quick update to Priya acknowledging the delay?"
    }
    if (m.includes('meeting') || m.includes('brief')) {
        return "Your next meeting is Q2 Roadmap Review in ~90 minutes with Priya and your manager.\n\n**Key context I've surfaced:**\n• Priya sent the updated doc yesterday — you haven't confirmed receipt\n• There's an open thread about mobile section priorities\n• Budget constraints were mentioned in last week's all-hands — expect pushback on mobile scope\n\n**Suggested talking points:**\n1. Confirm mobile priorities given budget constraints\n2. Address the onboarding flow dependency\n3. Agree on sign-off process for the final doc\n\nShould I set a 5-min reminder before it starts?"
    }
    if (m.includes('draft') || m.includes('reply') || m.includes('email')) {
        return "I'll draft that now. Based on your voice profile (semi-formal, concise, typically 3-5 sentences):\n\n---\nHey Priya,\n\nThanks for sending the updated doc — just had a chance to look through it. Overall looks solid. I have a few thoughts on the mobile section I'd like to discuss tomorrow. See you at 2.\n\n---\n\nVoice match: 87%. Want me to adjust the tone or add anything specific?"
    }
    return "I'm currently running in offline mode (backend not connected), but I'm tracking your world and will be fully operational once connected to the API.\n\nTo start the backend: `uvicorn main:app --reload` from the project root."
}