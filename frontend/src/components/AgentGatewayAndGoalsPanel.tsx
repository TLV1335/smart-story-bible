import { useCallback, useEffect, useState } from 'react'
import {
  createAgentToken,
  fetchAgentLogs,
  fetchAgentTokens,
  fetchWritingGoals,
  logWritingSession,
  revokeAgentToken,
  updateWritingGoals,
  type AgentAuditLogItem,
  type AgentTokenItem,
  type WritingGoalsResponse,
} from '../api/stories'

interface AgentGatewayAndGoalsPanelProps {
  storyId: string
}

export function AgentGatewayAndGoalsPanel({ storyId }: Readonly<AgentGatewayAndGoalsPanelProps>) {
  // #89 Agent Gateway state
  const [tokens, setTokens] = useState<AgentTokenItem[]>([])
  const [logs, setLogs] = useState<AgentAuditLogItem[]>([])
  const [agentName, setAgentName] = useState('')
  const [canRead, setCanRead] = useState(true)
  const [canWrite, setCanWrite] = useState(false)
  const [allowedOps, setAllowedOps] = useState<string[]>(['read_chapters', 'write_facts', 'write_clues', 'write_profiles'])
  const [newlyIssuedToken, setNewlyIssuedToken] = useState('')

  // #90 Writing Goals state
  const [goals, setGoals] = useState<WritingGoalsResponse | null>(null)
  const [dailyTargetInput, setDailyTargetInput] = useState(1000)
  const [arcTargetInput, setArcTargetInput] = useState(30000)
  const [wordsWrittenInput, setWordsWrittenInput] = useState(300)
  const [logNoteInput, setLogNoteInput] = useState('')
  const [statusMessage, setStatusMessage] = useState('')

  const loadAll = useCallback(async () => {
    const [tokRes, logRes, goalRes] = await Promise.all([
      fetchAgentTokens(storyId),
      fetchAgentLogs(storyId),
      fetchWritingGoals(storyId),
    ])
    setTokens(tokRes.items)
    setLogs(logRes.items)
    setGoals(goalRes)
    setDailyTargetInput(goalRes.daily_word_target)
    setArcTargetInput(goalRes.arc_word_target)
  }, [storyId])

  useEffect(() => {
    void loadAll()
  }, [loadAll])

  return (
    <section className="panel" style={{ display: 'grid', gap: '16px' }}>
      <div className="panel-header">
        <div>
          <h2>Mục tiêu viết &amp; Cổng Agent</h2>
          <p className="muted-text">
            Theo dõi tiến độ viết tối giản mỗi ngày và cấp quyền đọc/ghi theo phạm vi truyện kèm nhật ký thay đổi.
          </p>
        </div>
      </div>

      {statusMessage && <div className="status-banner">{statusMessage}</div>}

      {goals && (
        <div className="card" style={{ display: 'grid', gap: '12px' }}>
          <h3>Mục tiêu viết &amp; thống kê nhẹ</h3>
          <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
            <span className="pill">
              Hôm nay: {goals.today_words} / {goals.daily_word_target} chữ ({goals.daily_progress_pct}%)
            </span>
            <span className="pill">Chuỗi ngày viết: {goals.current_streak} ngày</span>
            <span className="pill">
              Tiến độ phần truyện: {goals.total_story_words} / {goals.arc_word_target} chữ ({goals.arc_progress_pct}%)
            </span>
          </div>

          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
            <label>
              Mục tiêu ngày:
              <input
                type="number"
                min={100}
                className="field-input"
                style={{ width: '100px', marginLeft: '6px' }}
                value={dailyTargetInput}
                onChange={(e) => setDailyTargetInput(Number(e.target.value) || 100)}
              />
            </label>
            <label>
              Mục tiêu phần truyện:
              <input
                type="number"
                min={500}
                className="field-input"
                style={{ width: '110px', marginLeft: '6px' }}
                value={arcTargetInput}
                onChange={(e) => setArcTargetInput(Number(e.target.value) || 500)}
              />
            </label>
            <button
              type="button"
              className="secondary-btn"
              onClick={async () => {
                const updated = await updateWritingGoals(storyId, dailyTargetInput, arcTargetInput)
                setGoals(updated)
                setStatusMessage('Đã lưu mục tiêu viết.')
              }}
            >
              Lưu mục tiêu
            </button>
          </div>

          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
            <input
              type="number"
              min={0}
              className="field-input"
              style={{ width: '110px' }}
              value={wordsWrittenInput}
              onChange={(e) => setWordsWrittenInput(Number(e.target.value) || 0)}
            />
            <input
              className="field-input"
              placeholder="Ghi chú buổi viết (tùy chọn)"
              value={logNoteInput}
              onChange={(e) => setLogNoteInput(e.target.value)}
            />
            <button
              type="button"
              className="primary-btn"
              onClick={async () => {
                const updated = await logWritingSession(storyId, wordsWrittenInput, logNoteInput.trim())
                setGoals(updated)
                setLogNoteInput('')
                setStatusMessage(`Đã ghi thêm ${wordsWrittenInput} chữ vào nhật ký hôm nay.`)
              }}
            >
              Ghi số chữ hôm nay
            </button>
          </div>
        </div>
      )}

      <div className="card" style={{ display: 'grid', gap: '12px' }}>
        <h3>Cổng đọc/ghi cho Agent theo phạm vi truyện</h3>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
          <input
            className="field-input"
            placeholder="Tên agent (vd: Trợ lý đọc chương)"
            value={agentName}
            onChange={(e) => setAgentName(e.target.value)}
          />
          <label style={{ display: 'flex', gap: '4px', alignItems: 'center' }}>
            <input type="checkbox" checked={canRead} onChange={(e) => setCanRead(e.target.checked)} />
            Quyền đọc
          </label>
          <label style={{ display: 'flex', gap: '4px', alignItems: 'center' }}>
            <input type="checkbox" checked={canWrite} onChange={(e) => setCanWrite(e.target.checked)} />
            Quyền ghi ghi chú
          </label>
          <button
            type="button"
            className="primary-btn"
            onClick={async () => {
              if (!agentName.trim()) return
              const created = await createAgentToken(
                storyId,
                agentName.trim(),
                canRead,
                canWrite,
                allowedOps,
              )
              setNewlyIssuedToken(created.raw_token ?? '')
              setAgentName('')
              setStatusMessage(`Đã cấp mã truy cập riêng cho "${created.agent_name}".`)
              await loadAll()
            }}
          >
            Cấp mã Agent
          </button>
        </div>

        <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', fontSize: '0.9rem' }}>
          {[
            { id: 'read_chapters', label: 'Đọc chương/đoạn' },
            { id: 'write_facts', label: 'Ghi dữ kiện' },
            { id: 'write_clues', label: 'Ghi manh mối' },
            { id: 'write_profiles', label: 'Ghi hồ sơ & tri thức' },
          ].map((op) => (
            <label key={op.id} style={{ display: 'inline-flex', gap: '4px', alignItems: 'center' }}>
              <input
                type="checkbox"
                checked={allowedOps.includes(op.id)}
                onChange={(e) =>
                  setAllowedOps((prev) =>
                    e.target.checked ? [...prev, op.id] : prev.filter((item) => item !== op.id),
                  )
                }
              />
              {op.label}
            </label>
          ))}
        </div>

        {newlyIssuedToken && (
          <div className="status-banner">
            <strong>Mã dùng một lần (chỉ hiển thị lúc tạo):</strong> <code>{newlyIssuedToken}</code>
          </div>
        )}

        {tokens.length > 0 && (
          <ul style={{ margin: 0, paddingLeft: '18px' }}>
            {tokens.map((tok) => (
              <li key={tok.id} style={{ display: 'flex', gap: '8px', alignItems: 'center', marginBottom: '6px' }}>
                <strong>{tok.agent_name}</strong>
                <code>{tok.token_prefix}...</code>
                <span className="pill">{tok.can_read ? 'Đọc' : 'Không đọc'}</span>
                <span className="pill">{tok.can_write ? 'Ghi' : 'Không ghi'}</span>
                <span className="pill">{tok.revoked ? 'Đã thu hồi' : 'Đang hoạt động'}</span>
                {!tok.revoked && (
                  <button
                    type="button"
                    className="secondary-btn"
                    onClick={async () => {
                      await revokeAgentToken(storyId, tok.id)
                      await loadAll()
                    }}
                  >
                    Thu hồi
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}

        {logs.length > 0 && (
          <div style={{ display: 'grid', gap: '6px' }}>
            <strong>Nhật ký truy cập gần đây</strong>
            <ul style={{ margin: 0, paddingLeft: '18px' }}>
              {logs.slice(0, 10).map((log) => (
                <li key={log.id}>
                  <span className="pill">{log.status}</span> <strong>{log.agent_name}</strong> ({log.action}) —{' '}
                  {log.summary}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </section>
  )
}
