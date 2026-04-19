// src/pages/Calendar.tsx
import { useState, useEffect } from 'react'
import { api } from '../lib/api'
import { RefreshCw, Clock, Users, Video, FileText, ChevronRight, MapPin } from 'lucide-react'
import { formatDistanceToNow, format, isToday, isTomorrow } from 'date-fns'

export default function Calendar({ addNotification }: any) {
    const [events, setEvents] = useState<any[]>([])
    const [loading, setLoading] = useState(true)
    const [briefs, setBriefs] = useState<Record<string, any>>({})
    const [loadingBrief, setLoadingBrief] = useState<string | null>(null)

    const load = async () => {
        setLoading(true)
        try {
            const data = await api.calendar(7)
            setEvents(data.events)
        } catch {
            setEvents(MOCK_EVENTS)
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => { load() }, [])

    const getBrief = async (eventId: string) => {
        if (briefs[eventId]) return
        setLoadingBrief(eventId)
        try {
            const brief = await api.meetingBrief(eventId)
            setBriefs(prev => ({ ...prev, [eventId]: brief }))
            addNotification('Meeting brief ready', 'success')
        } catch {
            addNotification('Brief generation failed', 'error')
        } finally {
            setLoadingBrief(null)
        }
    }

    // Group events by day
    const grouped = events.reduce((acc: Record<string, any[]>, evt: any) => {
        const date = evt.start?.split('T')[0] || 'unknown'
        if (!acc[date]) acc[date] = []
        acc[date].push(evt)
        return acc
    }, {})

    const dayLabel = (dateStr: string) => {
        try {
            const d = new Date(dateStr + 'T00:00:00')
            if (isToday(d)) return 'Today'
            if (isTomorrow(d)) return 'Tomorrow'
            return format(d, 'EEEE, MMMM d')
        } catch { return dateStr }
    }

    return (
        <div className="p-8 max-w-4xl mx-auto">
            <div className="flex items-center justify-between mb-8">
                <div>
                    <h1 className="font-display text-3xl font-semibold text-ink-900">Calendar</h1>
                    <p className="text-ink-500 mt-1 text-sm">{events.length} events in the next 7 days</p>
                </div>
                <button onClick={load} className="btn-secondary">
                    <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
                    Refresh
                </button>
            </div>

            {loading ? (
                <div className="space-y-6">
                    {[...Array(3)].map((_, i) => (
                        <div key={i} className="space-y-3">
                            <div className="h-5 w-24 bg-ink-100 rounded-lg animate-pulse" />
                            <div className="h-28 bg-ink-100 rounded-2xl animate-pulse" />
                        </div>
                    ))}
                </div>
            ) : (
                <div className="space-y-8">
                    {Object.entries(grouped).sort().map(([date, dayEvents]) => (
                        <div key={date}>
                            <div className="flex items-center gap-3 mb-3">
                                <h2 className={`text-sm font-semibold ${date === new Date().toISOString().split('T')[0]
                                        ? 'text-ink-900' : 'text-ink-500'
                                    }`}>
                                    {dayLabel(date)}
                                </h2>
                                <div className="flex-1 h-px bg-ink-100" />
                            </div>
                            <div className="space-y-3">
                                {(dayEvents as any[]).map((evt: any) => (
                                    <EventCard
                                        key={evt.id}
                                        event={evt}
                                        brief={briefs[evt.id]}
                                        loadingBrief={loadingBrief === evt.id}
                                        onGetBrief={() => getBrief(evt.id)}
                                    />
                                ))}
                            </div>
                        </div>
                    ))}
                    {events.length === 0 && (
                        <div className="text-center py-20 text-ink-400">
                            <Clock size={32} className="mx-auto mb-3 opacity-30" />
                            <p>No upcoming events</p>
                        </div>
                    )}
                </div>
            )}
        </div>
    )
}

function EventCard({ event, brief, loadingBrief, onGetBrief }: any) {
    const [expanded, setExpanded] = useState(false)
    const startTime = event.start?.includes('T')
        ? format(new Date(event.start), 'h:mm a')
        : 'All day'
    const endTime = event.end?.includes('T')
        ? format(new Date(event.end), 'h:mm a')
        : ''

    const isNow = () => {
        if (!event.start || !event.end) return false
        const now = new Date()
        return new Date(event.start) <= now && now <= new Date(event.end)
    }

    const isSoon = () => {
        if (!event.start) return false
        const diff = (new Date(event.start).getTime() - Date.now()) / 60000
        return diff > 0 && diff <= 45
    }

    return (
        <div className={`card transition-all duration-200 ${isNow() ? 'border-sage-300 bg-sage-50/30' : ''}`}>
            <div className="p-5">
                <div className="flex items-start gap-4">
                    {/* Time column */}
                    <div className="shrink-0 text-right w-16">
                        <p className="text-sm font-medium text-ink-800">{startTime}</p>
                        {endTime && <p className="text-xs text-ink-400">{endTime}</p>}
                    </div>

                    {/* Color bar */}
                    <div className={`w-0.5 self-stretch rounded-full shrink-0
            ${isNow() ? 'bg-sage-400' : isSoon() ? 'bg-gold-400' : 'bg-ink-200'}`} />

                    {/* Content */}
                    <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                            <h3 className="text-sm font-semibold text-ink-900">{event.title}</h3>
                            {isNow() && <span className="badge bg-sage-100 text-sage-700 border-sage-200">In progress</span>}
                            {isSoon() && !isNow() && <span className="badge bg-gold-50 text-gold-700 border-gold-200">Soon</span>}
                        </div>

                        <div className="flex items-center gap-4 mt-1.5 flex-wrap">
                            {event.attendees?.length > 0 && (
                                <span className="flex items-center gap-1 text-xs text-ink-400">
                                    <Users size={11} />
                                    {event.attendees.slice(0, 3).join(', ')}
                                    {event.attendees.length > 3 && ` +${event.attendees.length - 3}`}
                                </span>
                            )}
                            {event.location && (
                                <span className="flex items-center gap-1 text-xs text-ink-400">
                                    <MapPin size={11} />
                                    {event.location}
                                </span>
                            )}
                            {event.video_link && (
                                <a href={event.video_link} target="_blank" rel="noreferrer"
                                    className="flex items-center gap-1 text-xs text-sage-600 hover:text-sage-800 font-medium">
                                    <Video size={11} />
                                    Join
                                </a>
                            )}
                        </div>
                    </div>

                    {/* Brief button */}
                    <button
                        onClick={() => { onGetBrief(); setExpanded(true) }}
                        disabled={loadingBrief}
                        className="btn-ghost text-xs shrink-0"
                    >
                        <FileText size={12} className={loadingBrief ? 'animate-pulse' : ''} />
                        {loadingBrief ? 'Preparing...' : brief ? 'View brief' : 'Get brief'}
                    </button>
                </div>

                {/* Brief content */}
                {brief && expanded && (
                    <div className="mt-4 pt-4 border-t border-ink-100 animate-slide-up">
                        <div className="flex items-center gap-2 mb-3">
                            <FileText size={12} className="text-gold-500" />
                            <span className="text-xs font-semibold text-ink-600 uppercase tracking-wider">Meeting Brief</span>
                        </div>
                        <div className="text-sm text-ink-700 whitespace-pre-wrap leading-relaxed bg-ink-50 rounded-xl p-4 font-body">
                            {brief.brief}
                        </div>
                        <button
                            onClick={() => setExpanded(false)}
                            className="mt-3 text-xs text-ink-400 hover:text-ink-600"
                        >
                            Collapse
                        </button>
                    </div>
                )}
            </div>
        </div>
    )
}

const MOCK_EVENTS = [
    {
        id: 'evt_001',
        title: 'Q2 Roadmap Review',
        start: new Date(Date.now() + 1.5 * 3600000).toISOString(),
        end: new Date(Date.now() + 2.5 * 3600000).toISOString(),
        attendees: ['priya@company.com', 'you@company.com', 'boss@company.com'],
        description: 'Review Q2 roadmap and priorities',
        location: '',
        video_link: 'https://meet.google.com/abc-defg-hij',
        organizer: 'priya@company.com',
    },
    {
        id: 'evt_002',
        title: '1:1 with Manager',
        start: new Date(Date.now() + 26 * 3600000).toISOString(),
        end: new Date(Date.now() + 26.5 * 3600000).toISOString(),
        attendees: ['manager@company.com', 'you@company.com'],
        description: 'Weekly check-in',
        location: 'Room 3B',
        video_link: null,
        organizer: 'manager@company.com',
    },
    {
        id: 'evt_003',
        title: 'Design System Sync',
        start: new Date(Date.now() + 50 * 3600000).toISOString(),
        end: new Date(Date.now() + 51 * 3600000).toISOString(),
        attendees: ['design@company.com', 'you@company.com'],
        description: 'Review new component library',
        location: '',
        video_link: 'https://meet.google.com/xyz-abcd-efg',
        organizer: 'design@company.com',
    },
]