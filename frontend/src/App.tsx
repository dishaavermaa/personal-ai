// src/App.tsx
import { useState, useEffect, useCallback } from 'react'
import { createWebSocket } from './lib/api'
import Sidebar from './components/Sidebar'
import Dashboard from './pages/Dashboard'
import Inbox from './pages/Inbox'
import Calendar from './pages/Calendar'
import Commitments from './pages/Commitments'
import ActionLog from './pages/ActionLog'
import Chat from './pages/Chat'
import Settings from './pages/Settings'

export type Page = 'dashboard' | 'inbox' | 'calendar' | 'commitments' | 'actions' | 'chat' | 'settings'

export interface Notification {
    id: string
    message: string
    type: 'info' | 'success' | 'warning' | 'error'
    timestamp: string
}

export default function App() {
    const [page, setPage] = useState<Page>('dashboard')
    const [notifications, setNotifications] = useState<Notification[]>([])
    const [agentOnline, setAgentOnline] = useState(false)
    const [wsConnected, setWsConnected] = useState(false)

    const addNotification = useCallback((msg: string, type: Notification['type'] = 'info') => {
        const notif: Notification = {
            id: Math.random().toString(36).slice(2),
            message: msg,
            type,
            timestamp: new Date().toISOString()
        }
        setNotifications(prev => [notif, ...prev.slice(0, 19)])
        setTimeout(() => {
            setNotifications(prev => prev.filter(n => n.id !== notif.id))
        }, 5000)
    }, [])

    useEffect(() => {
        // Check agent status
        fetch('/api/status')
            .then(r => r.json())
            .then(data => setAgentOnline(data.status === 'online'))
            .catch(() => setAgentOnline(false))

        // WebSocket for real-time updates
        const ws = createWebSocket((data) => {
            if (data.type === 'cycle_complete') {
                addNotification(`Agent cycle complete — ${data.results?.notifications_sent || 0} notifications`, 'success')
            } else if (data.type === 'cycle_error') {
                addNotification('Agent cycle encountered an error', 'error')
            }
        })

        ws.onopen = () => setWsConnected(true)
        ws.onclose = () => setWsConnected(false)

        return () => ws.close()
    }, [addNotification])

    const pages: Record<Page, JSX.Element> = {
        dashboard: <Dashboard onNavigate={setPage} addNotification={addNotification} />,
        inbox: <Inbox addNotification={addNotification} />,
        calendar: <Calendar addNotification={addNotification} />,
        commitments: <Commitments addNotification={addNotification} />,
        actions: <ActionLog addNotification={addNotification} />,
        chat: <Chat addNotification={addNotification} />,
        settings: <Settings addNotification={addNotification} />,
    }

    return (
        <div className="flex h-screen bg-ink-50 overflow-hidden">
            <Sidebar
                currentPage={page}
                onNavigate={setPage}
                agentOnline={agentOnline}
                wsConnected={wsConnected}
            />

            <main className="flex-1 overflow-y-auto">
                <div className="animate-fade-in">
                    {pages[page]}
                </div>
            </main>

            {/* Toast notifications */}
            <div className="fixed bottom-6 right-6 flex flex-col gap-2 z-50 pointer-events-none">
                {notifications.map(n => (
                    <div
                        key={n.id}
                        className={`animate-slide-up pointer-events-auto px-4 py-3 rounded-xl shadow-lg text-sm font-medium max-w-xs
              ${n.type === 'success' ? 'bg-sage-800 text-white' :
                                n.type === 'error' ? 'bg-red-700 text-white' :
                                    n.type === 'warning' ? 'bg-gold-600 text-white' :
                                        'bg-ink-900 text-white'}`}
                    >
                        {n.message}
                    </div>
                ))}
            </div>
        </div>
    )
}