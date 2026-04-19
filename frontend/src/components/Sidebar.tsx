// src/components/Sidebar.tsx
import { Page } from '../App'
import {
    LayoutDashboard, Inbox, CalendarDays, CheckSquare,
    Activity, MessageSquare, Settings, Wifi, WifiOff, Zap
} from 'lucide-react'

interface Props {
    currentPage: Page
    onNavigate: (p: Page) => void
    agentOnline: boolean
    wsConnected: boolean
}

const NAV: { id: Page; label: string; icon: React.FC<any> }[] = [
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { id: 'inbox', label: 'Inbox', icon: Inbox },
    { id: 'calendar', label: 'Calendar', icon: CalendarDays },
    { id: 'commitments', label: 'Commitments', icon: CheckSquare },
    { id: 'actions', label: 'Action Log', icon: Activity },
    { id: 'chat', label: 'Chat', icon: MessageSquare },
    { id: 'settings', label: 'Settings', icon: Settings },
]

export default function Sidebar({ currentPage, onNavigate, agentOnline, wsConnected }: Props) {
    return (
        <aside className="w-60 shrink-0 bg-white border-r border-ink-200/60 flex flex-col h-full">
            {/* Logo */}
            <div className="px-5 py-6 border-b border-ink-100">
                <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-xl bg-ink-900 flex items-center justify-center">
                        <Zap size={14} className="text-gold-300" strokeWidth={2.5} />
                    </div>
                    <div>
                        <p className="font-display font-semibold text-ink-900 text-sm leading-tight">Chief of Staff</p>
                        <p className="text-xs text-ink-400 font-body">Your personal AI</p>
                    </div>
                </div>
            </div>

            {/* Nav */}
            <nav className="flex-1 p-3 space-y-0.5">
                {NAV.map(({ id, label, icon: Icon }) => (
                    <button
                        key={id}
                        onClick={() => onNavigate(id)}
                        className={`sidebar-item w-full ${currentPage === id ? 'active' : ''}`}
                    >
                        <Icon size={15} strokeWidth={currentPage === id ? 2.5 : 1.8} />
                        <span>{label}</span>
                    </button>
                ))}
            </nav>

            {/* Status footer */}
            <div className="p-4 border-t border-ink-100 space-y-2">
                <div className="flex items-center justify-between text-xs">
                    <span className="text-ink-400">Agent</span>
                    <span className={`flex items-center gap-1.5 font-medium ${agentOnline ? 'text-sage-600' : 'text-ink-400'}`}>
                        <span className={`w-1.5 h-1.5 rounded-full ${agentOnline ? 'bg-sage-500 animate-pulse-dot' : 'bg-ink-300'}`} />
                        {agentOnline ? 'Online' : 'Offline'}
                    </span>
                </div>
                <div className="flex items-center justify-between text-xs">
                    <span className="text-ink-400">Realtime</span>
                    <span className={`flex items-center gap-1 font-medium ${wsConnected ? 'text-sage-600' : 'text-ink-400'}`}>
                        {wsConnected ? <Wifi size={11} /> : <WifiOff size={11} />}
                        {wsConnected ? 'Connected' : 'Disconnected'}
                    </span>
                </div>
            </div>
        </aside>
    )
}