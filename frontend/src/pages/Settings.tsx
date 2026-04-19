// src/pages/Settings.tsx
import { useState } from 'react'
import { api } from '../lib/api'
import { Save, Brain, Shield, Mic, Key, RefreshCw, CheckCircle } from 'lucide-react'

export default function Settings({ addNotification }: any) {
    const [threshold, setThreshold] = useState(82)
    const [saving, setSaving] = useState(false)
    const [training, setTraining] = useState(false)
    const [emailCount, setEmailCount] = useState(200)

    const saveThreshold = async () => {
        setSaving(true)
        try {
            await api.updateThreshold(threshold / 100)
            addNotification(`Confidence threshold updated to ${threshold}%`, 'success')
        } catch {
            addNotification('Could not update threshold — backend offline', 'error')
        } finally {
            setSaving(false)
        }
    }

    const trainVoice = async () => {
        setTraining(true)
        try {
            await api.trainVoice(emailCount)
            addNotification(`Voice profile trained on ${emailCount} emails`, 'success')
        } catch {
            addNotification('Voice training failed — ensure Gmail is connected', 'error')
        } finally {
            setTraining(false)
        }
    }

    return (
        <div className="p-8 max-w-3xl mx-auto">
            <div className="mb-8">
                <h1 className="font-display text-3xl font-semibold text-ink-900">Settings</h1>
                <p className="text-ink-500 mt-1 text-sm">Configure your agent's behaviour and connections</p>
            </div>

            <div className="space-y-6">
                {/* Autonomy settings */}
                <SettingsSection icon={<Shield size={16} />} title="Autonomy" subtitle="Control how much the agent acts without asking">
                    <div className="space-y-5">
                        <div>
                            <div className="flex items-center justify-between mb-2">
                                <label className="text-sm font-medium text-ink-700">Confidence threshold</label>
                                <span className="text-sm font-mono text-ink-900 font-semibold">{threshold}%</span>
                            </div>
                            <input
                                type="range" min={50} max={98} value={threshold}
                                onChange={e => setThreshold(Number(e.target.value))}
                                className="w-full accent-ink-900"
                            />
                            <div className="flex justify-between text-xs text-ink-400 mt-1">
                                <span>↑ Asks more often</span>
                                <span>Acts more autonomously ↑</span>
                            </div>
                            <p className="text-xs text-ink-500 mt-3 p-3 bg-ink-50 rounded-xl border border-ink-100">
                                The agent will only act without asking when its confidence exceeds this threshold.
                                Currently: actions with &gt;{threshold}% confidence run automatically.
                                Recommended: 80–90%.
                            </p>
                        </div>

                        <div className="grid grid-cols-2 gap-3">
                            <PermissionRow label="Triage emails" level="Autonomous" />
                            <PermissionRow label="Draft replies" level="Autonomous" />
                            <PermissionRow label="Send emails" level="Requires approval" warn />
                            <PermissionRow label="Book meetings" level="Requires approval" warn />
                            <PermissionRow label="Notifications" level="Autonomous" />
                            <PermissionRow label="Track commitments" level="Autonomous" />
                        </div>

                        <button onClick={saveThreshold} disabled={saving} className="btn-primary">
                            <Save size={13} className={saving ? 'animate-pulse' : ''} />
                            {saving ? 'Saving...' : 'Save threshold'}
                        </button>
                    </div>
                </SettingsSection>

                {/* Voice profile */}
                <SettingsSection icon={<Mic size={16} />} title="Voice Profile" subtitle="Teach the agent to write like you">
                    <div className="space-y-4">
                        <p className="text-sm text-ink-600">
                            The agent reads your sent emails to learn your writing style — vocabulary, sentence length,
                            greeting patterns, how you say yes and no. Drafts will sound like you, not like AI.
                        </p>
                        <div className="flex items-center gap-3">
                            <div className="flex-1">
                                <label className="text-xs text-ink-500 mb-1 block">Number of sent emails to train on</label>
                                <input
                                    type="number" min={10} max={500} value={emailCount}
                                    onChange={e => setEmailCount(Number(e.target.value))}
                                    className="input"
                                />
                            </div>
                        </div>
                        <button onClick={trainVoice} disabled={training} className="btn-primary">
                            <Brain size={13} className={training ? 'animate-spin' : ''} />
                            {training ? 'Training...' : 'Train voice profile'}
                        </button>
                    </div>
                </SettingsSection>

                {/* API Keys / Connections */}
                <SettingsSection icon={<Key size={16} />} title="Connections" subtitle="API keys and OAuth — set in your .env file">
                    <div className="space-y-3">
                        {[
                            { name: 'OpenAI API', key: 'OPENAI_API_KEY', status: 'connected', desc: 'Powers all reasoning (GPT-4o)' },
                            { name: 'Gmail / Google Calendar', key: 'GOOGLE_CLIENT_ID', status: 'not_set', desc: 'Email + calendar access' },
                            { name: 'Telegram Bot', key: 'TELEGRAM_BOT_TOKEN', status: 'not_set', desc: 'Notifications + interaction' },
                            { name: 'Notion', key: 'NOTION_TOKEN', status: 'not_set', desc: 'Notes + docs sync (optional)' },
                            { name: 'Slack', key: 'SLACK_BOT_TOKEN', status: 'not_set', desc: 'Message monitoring (optional)' },
                        ].map(conn => (
                            <div key={conn.key} className="flex items-center gap-4 p-4 rounded-xl border border-ink-100 bg-ink-50/50">
                                <div className="flex-1">
                                    <p className="text-sm font-medium text-ink-800">{conn.name}</p>
                                    <p className="text-xs text-ink-400 mt-0.5">{conn.desc}</p>
                                    <code className="text-xs text-ink-400 font-mono mt-1 block">{conn.key}</code>
                                </div>
                                <span className={`badge ${conn.status === 'connected' ? 'badge-done' : 'badge-fyi'}`}>
                                    {conn.status === 'connected' ? '● Connected' : '○ Set in .env'}
                                </span>
                            </div>
                        ))}
                        <p className="text-xs text-ink-400 p-3 bg-ink-50 rounded-xl border border-ink-100">
                            All keys are stored in your local <code className="font-mono">.env</code> file and never sent anywhere.
                            See <code className="font-mono">.env.example</code> for the full list.
                        </p>
                    </div>
                </SettingsSection>

                {/* Schedule */}
                <SettingsSection icon={<RefreshCw size={16} />} title="Schedule" subtitle="When the agent wakes up automatically">
                    <div className="space-y-3">
                        {[
                            { trigger: 'Morning briefing', schedule: 'Daily at 7:00 AM', status: 'active' },
                            { trigger: 'Email check', schedule: 'Every 30 minutes', status: 'active' },
                            { trigger: 'Commitment watchdog', schedule: 'Every hour', status: 'active' },
                            { trigger: 'Meeting prep', schedule: '30 min before each meeting', status: 'active' },
                        ].map(job => (
                            <div key={job.trigger} className="flex items-center justify-between py-2.5 border-b border-ink-100 last:border-0">
                                <div>
                                    <p className="text-sm font-medium text-ink-700">{job.trigger}</p>
                                    <p className="text-xs text-ink-400">{job.schedule}</p>
                                </div>
                                <span className="flex items-center gap-1.5 text-xs text-sage-600 font-medium">
                                    <span className="w-1.5 h-1.5 bg-sage-500 rounded-full animate-pulse-dot" />
                                    Active
                                </span>
                            </div>
                        ))}
                        <p className="text-xs text-ink-400">
                            Modify wake times in <code className="font-mono">.env</code> via <code className="font-mono">AGENT_WAKE_HOUR</code> and <code className="font-mono">AGENT_TIMEZONE</code>.
                        </p>
                    </div>
                </SettingsSection>
            </div>
        </div>
    )
}

function SettingsSection({ icon, title, subtitle, children }: any) {
    return (
        <div className="card p-6">
            <div className="flex items-center gap-3 mb-5">
                <div className="w-8 h-8 rounded-xl bg-ink-100 flex items-center justify-center text-ink-600">
                    {icon}
                </div>
                <div>
                    <h2 className="text-base font-semibold text-ink-900 font-display">{title}</h2>
                    <p className="text-xs text-ink-400">{subtitle}</p>
                </div>
            </div>
            {children}
        </div>
    )
}

function PermissionRow({ label, level, warn }: any) {
    return (
        <div className={`flex items-center justify-between p-3 rounded-xl border text-xs
      ${warn ? 'bg-gold-50 border-gold-200' : 'bg-ink-50 border-ink-100'}`}>
            <span className="text-ink-700 font-medium">{label}</span>
            <span className={warn ? 'text-gold-700' : 'text-sage-700'}>{level}</span>
        </div>
    )
}