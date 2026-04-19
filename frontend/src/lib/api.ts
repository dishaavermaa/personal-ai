// src/lib/api.ts
// Typed API client for the Chief of Staff backend

const BASE = '/api'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
    const res = await fetch(`${BASE}${path}`, {
        headers: { 'Content-Type': 'application/json', ...options?.headers },
        ...options,
    })
    if (!res.ok) {
        const err = await res.text()
        throw new Error(err || `HTTP ${res.status}`)
    }
    return res.json()
}

export const api = {
    // Status
    status: () => request<any>('/status'),
    health: () => fetch('/health').then(r => r.json()),
    // Chat
    chat: (message: string) =>
        request<{ response: string; timestamp: string }>('/chat', {
            method: 'POST',
            body: JSON.stringify({ message }),
        }),

    // Trigger cycle
    triggerCycle: (reason = 'manual') =>
        request<any>('/cycle/trigger', {
            method: 'POST',
            body: JSON.stringify({ reason }),
        }),

    // Emails
    emails: (params?: { max_results?: number; since_hours?: number }) => {
        const qs = new URLSearchParams(params as any).toString()
        return request<{ emails: any[]; count: number }>(`/emails${qs ? '?' + qs : ''}`)
    },
    draftReply: (emailId: string, intent: string, tone = 'casual') =>
        request<any>(`/emails/${emailId}/draft`, {
            method: 'POST',
            body: JSON.stringify({ intent, tone }),
        }),

    // Calendar
    calendar: (daysAhead = 7) =>
        request<{ events: any[]; count: number }>(`/calendar?days_ahead=${daysAhead}`),
    meetingBrief: (eventId: string) =>
        request<any>(`/calendar/${eventId}/brief`),

    // Commitments
    commitments: (params?: { overdue_only?: boolean; due_within_hours?: number }) => {
        const qs = new URLSearchParams(params as any).toString()
        return request<{ commitments: any[]; stats: any }>(`/commitments${qs ? '?' + qs : ''}`)
    },
    completeCommitment: (id: string) =>
        request<any>(`/commitments/${id}/complete`, { method: 'POST' }),

    // Actions
    actions: (limit = 50) => request<{ actions: any[] }>(`/actions?limit=${limit}`),
    approveAction: (actionId: string, approved: boolean) =>
        request<any>('/actions/approve', {
            method: 'POST',
            body: JSON.stringify({ action_id: actionId, approved }),
        }),

    // Settings
    updateThreshold: (threshold: number) =>
        request<any>('/settings/threshold', {
            method: 'POST',
            body: JSON.stringify({ threshold }),
        }),
    trainVoice: (emailCount = 100) =>
        request<any>('/voice/train', {
            method: 'POST',
            body: JSON.stringify({ email_count: emailCount }),
        }),

    // Memory
    searchMemory: (q: string, n = 5) =>
        request<{ results: any[]; query: string }>(`/memory/search?q=${encodeURIComponent(q)}&n=${n}`),
}

// WebSocket helper
export function createWebSocket(onMessage: (data: any) => void): WebSocket {
    const protocol = window.location.protocol.startsWith('https') ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${protocol}//${window.location.host}/ws`)

    ws.onmessage = (e) => {
        try { onMessage(JSON.parse(e.data)) } catch { }
    }

    // Heartbeat
    const ping = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) ws.send('ping')
    }, 30000)

    ws.onclose = () => clearInterval(ping)
    return ws
}