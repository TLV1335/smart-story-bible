import { useEffect, useMemo, useState } from 'react'
import { fetchCharacterNetwork, type CharacterNetworkResponse } from '../api/stories'

interface CharacterNetworkPanelProps {
  storyId: string
  atChapter?: number | null
}

export function CharacterNetworkPanel({ storyId, atChapter }: CharacterNetworkPanelProps) {
  const [network, setNetwork] = useState<CharacterNetworkResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!storyId) return
    setLoading(true)
    setError(null)
    void fetchCharacterNetwork(storyId, atChapter)
      .then((res) => setNetwork(res))
      .catch((e) => setError(e instanceof Error ? e.message : 'Không tải được mạng quan hệ.'))
      .finally(() => setLoading(false))
  }, [storyId, atChapter])

  const nodePositions = useMemo(() => {
    const map = new Map<string, { x: number; y: number }>()
    const nodes = network?.nodes ?? []
    const total = Math.max(1, nodes.length)
    nodes.forEach((n, idx) => {
      const angle = (2 * Math.PI * idx) / total - Math.PI / 2
      const rx = 34
      const ry = 32
      map.set(n.name, {
        x: 50 + rx * Math.cos(angle),
        y: 50 + ry * Math.sin(angle),
      })
    })
    return map
  }, [network])

  return (
    <section className="panel-card">
      <h2>Mạng quan hệ nhân vật</h2>
      <p className="panel-desc">
        Phân tích trực tiếp từ dữ kiện quan hệ đã duyệt của truyện đang chọn (không tự suy ra từ lượt nhắc tên).
      </p>

      {loading && <p>Đang phân tích mạng quan hệ...</p>}
      {error && <div className="error-banner">{error}</div>}

      {network && (
        <>
          <div className="stats-grid" style={{ marginBottom: '0.85rem' }}>
            <article className="stat-card">
              <span className="stat-label">Nhân vật trung tâm</span>
              <strong className="stat-value" style={{ fontSize: '1.1rem' }}>
                {network.central_character ?? 'Chưa có dữ kiện'}
              </strong>
              <span className="stat-hint">{network.centrality_method}</span>
            </article>
            <article className="stat-card">
              <span className="stat-label">Cặp thay đổi nhiều nhất</span>
              <strong className="stat-value" style={{ fontSize: '1.1rem' }}>
                {network.most_changed_pair ?? 'Chưa có thay đổi'}
              </strong>
              <span className="stat-hint">{network.change_method}</span>
            </article>
          </div>

          {network.edges.length === 0 ? (
            <p className="muted-text">Chưa có dữ kiện quan hệ giữa hai nhân vật nào được duyệt trong truyện này.</p>
          ) : (
            <>
              <div style={{ border: '1px solid #cbd5e1', borderRadius: 10, background: '#f8fafc', padding: '0.5rem' }}>
                <svg viewBox="0 0 100 100" style={{ width: '100%', maxHeight: 340 }} aria-label="Biểu đồ mạng quan hệ nhân vật">
                  {network.edges.map((edge, i) => {
                    const p1 = nodePositions.get(edge.source_name)
                    const p2 = nodePositions.get(edge.target_name)
                    if (!p1 || !p2) return null
                    const mx = (p1.x + p2.x) / 2
                    const my = (p1.y + p2.y) / 2
                    return (
                      <g key={`edge-${i}`}>
                        <line
                          x1={p1.x}
                          y1={p1.y}
                          x2={p2.x}
                          y2={p2.y}
                          stroke={edge.is_most_changed ? '#dc2626' : '#64748b'}
                          strokeWidth={edge.is_most_changed ? 1.2 : 0.7}
                        />
                        <text x={mx} y={my - 1} fontSize="2.6" textAnchor="middle" fill="#0f172a">
                          {edge.latest_relation} ({edge.change_count} đổi)
                        </text>
                      </g>
                    )
                  })}
                  {network.nodes.map((node) => {
                    const pos = nodePositions.get(node.name)
                    if (!pos) return null
                    return (
                      <g key={node.character_id}>
                        <circle
                          cx={pos.x}
                          cy={pos.y}
                          r={node.is_central ? 4.8 : 3.6}
                          fill={node.is_central ? '#1d4ed8' : '#0f766e'}
                        />
                        <text x={pos.x} y={pos.y + 7.2} fontSize="3.1" fontWeight="bold" textAnchor="middle" fill="#0f172a">
                          {node.name}
                        </text>
                      </g>
                    )
                  })}
                </svg>
                <p className="muted-text" style={{ fontSize: '0.82rem', margin: '0.35rem 0 0' }}>
                  Chú thích: Chấm xanh dương = nhân vật trung tâm; Chấm xanh ngọc = nhân vật liên quan; Đường đỏ = cặp có quan hệ thay đổi nhiều nhất.
                </p>
              </div>

              <ul style={{ marginTop: '0.75rem' }}>
                {network.edges.map((edge, idx) => (
                  <li key={idx} style={{ marginBottom: '0.4rem' }}>
                    <strong>{edge.source_name} — {edge.target_name}</strong>: hiện tại là <em>{edge.latest_relation}</em>{' '}
                    ({edge.change_count} lần đổi qua {edge.fact_count} mốc).
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
    </section>
  )
}
