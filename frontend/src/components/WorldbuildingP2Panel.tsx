import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  applyGenreTemplate,
  attachBookToSeries,
  createCalendarEvent,
  createCustomField,
  createRelationshipEdge,
  createSeries,
  createSeriesEntity,
  deleteCalendarEvent,
  deleteCustomField,
  fetchCustomFields,
  fetchFamilyFactionGraph,
  fetchGenreTemplates,
  fetchSeriesHandbook,
  fetchSeriesList,
  fetchWorldCalendar,
  setCustomFieldValue,
  updateWorldCalendar,
  upsertSeriesEntityState,
  type CharacterSummary,
  type CustomFieldDefinition,
  type CustomFieldValue,
  type FamilyFactionGraphResponse,
  type GenreTemplateItem,
  type SeriesHandbookResponse,
  type SeriesItem,
  type WorldCalendarResponse,
} from '../api/stories'

type SubTab = 'series' | 'custom-fields' | 'family-faction' | 'calendar'

interface WorldbuildingP2PanelProps {
  storyId: string
  storyTitle: string
  characters: CharacterSummary[]
}

const RELATION_CATEGORY_LABELS: Record<string, string> = {
  bloodline: 'Huyết thống',
  mentorship: 'Sư đồ',
  alliance: 'Liên minh',
  rivalry: 'Thù địch',
}

const RELATION_CATEGORY_COLORS: Record<string, string> = {
  bloodline: '#f59e0b',
  mentorship: '#38bdf8',
  alliance: '#22c55e',
  rivalry: '#ef4444',
}

export function WorldbuildingP2Panel({
  storyId,
  storyTitle,
  characters,
}: Readonly<WorldbuildingP2PanelProps>) {
  const [subTab, setSubTab] = useState<SubTab>('series')
  const [statusMessage, setStatusMessage] = useState('')

  // #85 Series Handbook state
  const [seriesList, setSeriesList] = useState<SeriesItem[]>([])
  const [selectedSeriesId, setSelectedSeriesId] = useState('')
  const [handbook, setHandbook] = useState<SeriesHandbookResponse | null>(null)
  const [newSeriesTitle, setNewSeriesTitle] = useState('')
  const [newSeriesDesc, setNewSeriesDesc] = useState('')
  const [bookOrder, setBookOrder] = useState(1)
  const [newSeriesEntityName, setNewSeriesEntityName] = useState('')
  const [newSeriesEntityType, setNewSeriesEntityType] = useState('character')
  const [newSeriesEntitySummary, setNewSeriesEntitySummary] = useState('')
  const [stateDrafts, setStateDrafts] = useState<Record<string, { status: string; notes: string }>>({})

  // #86 Custom Fields state
  const [templates, setTemplates] = useState<GenreTemplateItem[]>([])
  const [definitions, setDefinitions] = useState<CustomFieldDefinition[]>([])
  const [fieldValues, setFieldValues] = useState<CustomFieldValue[]>([])
  const [newFieldTarget, setNewFieldTarget] = useState('character')
  const [newFieldLabel, setNewFieldLabel] = useState('')
  const [selectedCharId, setSelectedCharId] = useState('')
  const [valueDrafts, setValueDrafts] = useState<Record<string, string>>({})

  // #87 Family & Faction Graph state
  const [graphCategory, setGraphCategory] = useState('')
  const [graphData, setGraphData] = useState<FamilyFactionGraphResponse | null>(null)
  const [relSourceId, setRelSourceId] = useState('')
  const [relTargetId, setRelTargetId] = useState('')
  const [relCategory, setRelCategory] = useState('bloodline')
  const [relLabel, setRelLabel] = useState('')
  const [relQuote, setRelQuote] = useState('')

  // #88 World Calendar state
  const [calendar, setCalendar] = useState<WorldCalendarResponse | null>(null)
  const [selYear, setSelYear] = useState(1)
  const [selMonth, setSelMonth] = useState(1)
  const [selDay, setSelDay] = useState(1)
  const [eraInput, setEraInput] = useState('')
  const [monthsInput, setMonthsInput] = useState('')
  const [daysPerMonthInput, setDaysPerMonthInput] = useState(30)
  const [moonCycleInput, setMoonCycleInput] = useState(28)
  const [eventTitle, setEventTitle] = useState('')
  const [eventType, setEventType] = useState('festival')
  const [eventNotes, setEventNotes] = useState('')

  const loadSeries = useCallback(async () => {
    const res = await fetchSeriesList()
    setSeriesList(res.items)
    const targetId = selectedSeriesId || res.items[0]?.id || ''
    if (targetId) {
      setSelectedSeriesId(targetId)
      const hb = await fetchSeriesHandbook(targetId, storyId)
      setHandbook(hb)
    }
  }, [selectedSeriesId, storyId])

  const loadCustomFields = useCallback(async () => {
    const [tplRes, cfRes] = await Promise.all([
      fetchGenreTemplates(storyId),
      fetchCustomFields(storyId),
    ])
    setTemplates(tplRes.items)
    setDefinitions(cfRes.definitions)
    setFieldValues(cfRes.values)
  }, [storyId])

  const loadGraph = useCallback(async () => {
    const res = await fetchFamilyFactionGraph(storyId, graphCategory || undefined)
    setGraphData(res)
  }, [storyId, graphCategory])

  const loadCalendar = useCallback(async () => {
    const res = await fetchWorldCalendar(storyId, selYear, selMonth, selDay)
    setCalendar(res)
    setEraInput(res.era_name)
    setMonthsInput(res.months.join(', '))
    setDaysPerMonthInput(res.days_per_month)
    setMoonCycleInput(res.moon_cycle_days)
  }, [storyId, selYear, selMonth, selDay])

  useEffect(() => {
    if (!selectedCharId && characters.length > 0) {
      setSelectedCharId(characters[0].id)
    }
    if (!relSourceId && characters.length > 0) {
      setRelSourceId(characters[0].id)
    }
    if (!relTargetId && characters.length > 1) {
      setRelTargetId(characters[1].id)
    }
  }, [characters, selectedCharId, relSourceId, relTargetId])

  useEffect(() => {
    if (subTab === 'series') void loadSeries()
    if (subTab === 'custom-fields') void loadCustomFields()
    if (subTab === 'family-faction') void loadGraph()
    if (subTab === 'calendar') void loadCalendar()
  }, [subTab, loadSeries, loadCustomFields, loadGraph, loadCalendar])

  const valueByDef = useMemo(() => {
    const map: Record<string, string> = {}
    for (const v of fieldValues) {
      if (v.target_id === selectedCharId) {
        map[v.definition_id] = v.value_text
      }
    }
    return map
  }, [fieldValues, selectedCharId])

  const graphPositions = useMemo(() => {
    const nodes = graphData?.nodes ?? []
    const positions: Record<string, { x: number; y: number }> = {}
    const count = Math.max(1, nodes.length)
    nodes.forEach((n, idx) => {
      const angle = (2 * Math.PI * idx) / count - Math.PI / 2
      const rx = 210
      const ry = 135
      positions[n.id] = {
        x: 280 + rx * Math.cos(angle),
        y: 175 + ry * Math.sin(angle),
      }
    })
    return positions
  }, [graphData])

  return (
    <section className="panel" style={{ display: 'grid', gap: '16px' }}>
      <div className="panel-header">
        <div>
          <h2>Sổ tay mở rộng</h2>
          <p className="muted-text">
            Quản lý bộ nhiều tập, trường tự định nghĩa, gia phả/phe phái và lịch riêng cho {storyTitle}.
          </p>
        </div>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          <button
            type="button"
            className={subTab === 'series' ? 'primary-btn' : 'secondary-btn'}
            onClick={() => setSubTab('series')}
          >
            Bộ nhiều tập
          </button>
          <button
            type="button"
            className={subTab === 'custom-fields' ? 'primary-btn' : 'secondary-btn'}
            onClick={() => setSubTab('custom-fields')}
          >
            Trường tự định nghĩa
          </button>
          <button
            type="button"
            className={subTab === 'family-faction' ? 'primary-btn' : 'secondary-btn'}
            onClick={() => setSubTab('family-faction')}
          >
            Gia phả & Phe phái
          </button>
          <button
            type="button"
            className={subTab === 'calendar' ? 'primary-btn' : 'secondary-btn'}
            onClick={() => setSubTab('calendar')}
          >
            Lịch thế giới
          </button>
        </div>
      </div>

      {statusMessage && <div className="status-banner">{statusMessage}</div>}

      {subTab === 'series' && (
        <div style={{ display: 'grid', gap: '14px' }}>
          <div className="card" style={{ display: 'grid', gap: '10px' }}>
            <h3>Tạo bộ truyện mới & gắn tập hiện tại</h3>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <input
                className="field-input"
                placeholder="Tên bộ truyện (vd: Giang Hồ Ký)"
                value={newSeriesTitle}
                onChange={(e) => setNewSeriesTitle(e.target.value)}
              />
              <input
                className="field-input"
                placeholder="Mô tả ngắn"
                value={newSeriesDesc}
                onChange={(e) => setNewSeriesDesc(e.target.value)}
              />
              <button
                type="button"
                className="primary-btn"
                onClick={async () => {
                  if (!newSeriesTitle.trim()) return
                  const created = await createSeries(newSeriesTitle.trim(), newSeriesDesc.trim())
                  setSelectedSeriesId(created.id)
                  setNewSeriesTitle('')
                  setNewSeriesDesc('')
                  setStatusMessage(`Đã tạo bộ "${created.title}".`)
                  await loadSeries()
                }}
              >
                Tạo bộ
              </button>
            </div>

            {seriesList.length > 0 && (
              <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
                <select
                  className="field-input"
                  value={selectedSeriesId}
                  onChange={async (e) => {
                    const id = e.target.value
                    setSelectedSeriesId(id)
                    if (id) setHandbook(await fetchSeriesHandbook(id, storyId))
                  }}
                >
                  {seriesList.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.title} ({s.books.length} tập)
                    </option>
                  ))}
                </select>
                <input
                  type="number"
                  min={1}
                  className="field-input"
                  style={{ width: '90px' }}
                  value={bookOrder}
                  onChange={(e) => setBookOrder(Number(e.target.value) || 1)}
                />
                <button
                  type="button"
                  className="secondary-btn"
                  onClick={async () => {
                    if (!selectedSeriesId) return
                    await attachBookToSeries(selectedSeriesId, storyId, bookOrder)
                    setStatusMessage(`Đã gắn "${storyTitle}" vào vị trí Tập ${bookOrder}.`)
                    await loadSeries()
                  }}
                >
                  Gắn truyện này vào tập
                </button>
              </div>
            )}
          </div>

          {handbook && (
            <div className="card" style={{ display: 'grid', gap: '12px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
                <div>
                  <h3>Sổ tay dùng chung: {handbook.series.title}</h3>
                  <p className="muted-text">
                    Đang xem theo phạm vi tập hiện tại — trạng thái của các tập sau được ẩn để tránh lộ cốt truyện.
                  </p>
                </div>
              </div>

              <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                <input
                  className="field-input"
                  placeholder="Tên nhân vật / khái niệm dùng chung"
                  value={newSeriesEntityName}
                  onChange={(e) => setNewSeriesEntityName(e.target.value)}
                />
                <select
                  className="field-input"
                  value={newSeriesEntityType}
                  onChange={(e) => setNewSeriesEntityType(e.target.value)}
                >
                  <option value="character">Nhân vật</option>
                  <option value="location">Địa điểm</option>
                  <option value="world">Thế lực / Luật thế giới</option>
                </select>
                <input
                  className="field-input"
                  placeholder="Tóm tắt dùng chung"
                  value={newSeriesEntitySummary}
                  onChange={(e) => setNewSeriesEntitySummary(e.target.value)}
                />
                <button
                  type="button"
                  className="primary-btn"
                  onClick={async () => {
                    if (!newSeriesEntityName.trim()) return
                    await createSeriesEntity(
                      handbook.series.id,
                      newSeriesEntityName.trim(),
                      newSeriesEntityType,
                      newSeriesEntitySummary.trim(),
                    )
                    setNewSeriesEntityName('')
                    setNewSeriesEntitySummary('')
                    setHandbook(await fetchSeriesHandbook(handbook.series.id, storyId))
                  }}
                >
                  Thêm mục dùng chung
                </button>
              </div>

              {handbook.entities.map((ent) => {
                const draft = stateDrafts[ent.id] ?? { status: '', notes: '' }
                return (
                  <div key={ent.id} className="card" style={{ padding: '12px', display: 'grid', gap: '8px' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px' }}>
                      <strong>{ent.canonical_name}</strong>
                      <span className="pill">{ent.entity_type}</span>
                    </div>
                    {ent.shared_summary && <p className="muted-text">{ent.shared_summary}</p>}
                    {ent.states.length > 0 && (
                      <ul style={{ margin: 0, paddingLeft: '18px' }}>
                        {ent.states.map((st) => (
                          <li key={st.id}>
                            <strong>Tập {st.book_order} ({st.story_title}):</strong> {st.status_label}
                            {st.notes ? ` — ${st.notes}` : ''}
                          </li>
                        ))}
                      </ul>
                    )}
                    <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                      <input
                        className="field-input"
                        placeholder="Trạng thái ở tập hiện tại"
                        value={draft.status}
                        onChange={(e) =>
                          setStateDrafts((prev) => ({ ...prev, [ent.id]: { ...draft, status: e.target.value } }))
                        }
                      />
                      <input
                        className="field-input"
                        placeholder="Ghi chú riêng cho tập này"
                        value={draft.notes}
                        onChange={(e) =>
                          setStateDrafts((prev) => ({ ...prev, [ent.id]: { ...draft, notes: e.target.value } }))
                        }
                      />
                      <button
                        type="button"
                        className="secondary-btn"
                        onClick={async () => {
                          if (!draft.status.trim()) return
                          await upsertSeriesEntityState(
                            handbook.series.id,
                            ent.id,
                            storyId,
                            draft.status.trim(),
                            draft.notes.trim(),
                          )
                          setStatusMessage(`Đã lưu trạng thái của ${ent.canonical_name} cho tập hiện tại.`)
                          setHandbook(await fetchSeriesHandbook(handbook.series.id, storyId))
                        }}
                      >
                        Lưu trạng thái tập này
                      </button>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}

      {subTab === 'custom-fields' && (
        <div style={{ display: 'grid', gap: '14px' }}>
          <div className="card" style={{ display: 'grid', gap: '10px' }}>
            <h3>Mẫu trường theo thể loại</h3>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              {templates.map((tpl) => (
                <button
                  key={tpl.key}
                  type="button"
                  className="secondary-btn"
                  onClick={async () => {
                    const res = await applyGenreTemplate(storyId, tpl.key)
                    setStatusMessage(`Đã áp dụng mẫu "${tpl.label}" (+${res.count} trường mới).`)
                    await loadCustomFields()
                  }}
                >
                  + {tpl.label} ({tpl.field_count} trường)
                </button>
              ))}
            </div>
          </div>

          <div className="card" style={{ display: 'grid', gap: '10px' }}>
            <h3>Tạo trường tự định nghĩa</h3>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <select
                className="field-input"
                value={newFieldTarget}
                onChange={(e) => setNewFieldTarget(e.target.value)}
              >
                <option value="character">Nhân vật</option>
                <option value="location">Địa điểm</option>
                <option value="item">Vật phẩm</option>
                <option value="faction">Thế lực</option>
              </select>
              <input
                className="field-input"
                placeholder="Tên trường (vd: Cảnh giới, Môn phái)"
                value={newFieldLabel}
                onChange={(e) => setNewFieldLabel(e.target.value)}
              />
              <button
                type="button"
                className="primary-btn"
                onClick={async () => {
                  if (!newFieldLabel.trim()) return
                  await createCustomField(storyId, newFieldTarget, newFieldLabel.trim(), 'text')
                  setNewFieldLabel('')
                  await loadCustomFields()
                }}
              >
                Thêm trường
              </button>
            </div>

            {characters.length > 0 && (
              <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
                <span className="muted-text">Gán giá trị cho nhân vật:</span>
                <select
                  className="field-input"
                  value={selectedCharId}
                  onChange={(e) => setSelectedCharId(e.target.value)}
                >
                  {characters.map((ch) => (
                    <option key={ch.id} value={ch.id}>
                      {ch.primary_name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div style={{ display: 'grid', gap: '8px' }}>
              {definitions.map((def) => {
                const draftVal = valueDrafts[def.id] ?? valueByDef[def.id] ?? ''
                return (
                  <div
                    key={def.id}
                    style={{
                      display: 'flex',
                      gap: '8px',
                      alignItems: 'center',
                      flexWrap: 'wrap',
                      justifyContent: 'space-between',
                      padding: '8px 0',
                      borderBottom: '1px solid var(--border-subtle)',
                    }}
                  >
                    <div>
                      <strong>{def.field_label}</strong>{' '}
                      <span className="pill">{def.target_type}</span>
                    </div>
                    <div style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
                      {def.target_type === 'character' && selectedCharId && (
                        <>
                          <input
                            className="field-input"
                            placeholder="Nhập giá trị..."
                            value={draftVal}
                            onChange={(e) =>
                              setValueDrafts((prev) => ({ ...prev, [def.id]: e.target.value }))
                            }
                          />
                          <button
                            type="button"
                            className="secondary-btn"
                            onClick={async () => {
                              await setCustomFieldValue(storyId, def.id, 'character', selectedCharId, draftVal)
                              setStatusMessage(`Đã lưu "${def.field_label}".`)
                              await loadCustomFields()
                            }}
                          >
                            Lưu
                          </button>
                        </>
                      )}
                      <button
                        type="button"
                        className="secondary-btn"
                        onClick={async () => {
                          await deleteCustomField(storyId, def.id)
                          await loadCustomFields()
                        }}
                      >
                        Xóa
                      </button>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        </div>
      )}

      {subTab === 'family-faction' && (
        <div style={{ display: 'grid', gap: '14px' }}>
          <div className="card" style={{ display: 'grid', gap: '10px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
              <h3>Cây gia phả và mạng phe phái</h3>
              <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                {[
                  { key: '', label: 'Tất cả' },
                  { key: 'bloodline', label: 'Huyết thống' },
                  { key: 'mentorship', label: 'Sư đồ' },
                  { key: 'alliance', label: 'Liên minh' },
                  { key: 'rivalry', label: 'Thù địch' },
                ].map((opt) => (
                  <button
                    key={opt.key || 'all'}
                    type="button"
                    className={graphCategory === opt.key ? 'primary-btn' : 'secondary-btn'}
                    onClick={() => setGraphCategory(opt.key)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {graphData && (
              <>
                <svg
                  viewBox="0 0 560 350"
                  style={{
                    width: '100%',
                    maxHeight: '360px',
                    background: 'var(--bg-elevated, #0f172a)',
                    borderRadius: '10px',
                    border: '1px solid var(--border-subtle)',
                  }}
                >
                  {graphData.edges.map((edge) => {
                    const src = graphPositions[edge.source_id]
                    const tgt = graphPositions[edge.target_id]
                    if (!src || !tgt) return null
                    const color = RELATION_CATEGORY_COLORS[edge.category] ?? '#94a3b8'
                    const mx = (src.x + tgt.x) / 2
                    const my = (src.y + tgt.y) / 2
                    return (
                      <g key={edge.id}>
                        <line x1={src.x} y1={src.y} x2={tgt.x} y2={tgt.y} stroke={color} strokeWidth={2} />
                        <text x={mx} y={my - 4} fill={color} fontSize="11" textAnchor="middle">
                          {edge.label}
                        </text>
                      </g>
                    )
                  })}
                  {graphData.nodes.map((node) => {
                    const pos = graphPositions[node.id]
                    if (!pos) return null
                    return (
                      <g key={node.id}>
                        <circle cx={pos.x} cy={pos.y} r={18} fill="#1e293b" stroke="#60a5fa" strokeWidth={2} />
                        <text x={pos.x} y={pos.y + 32} fill="#e2e8f0" fontSize="12" textAnchor="middle">
                          {node.name}
                        </text>
                      </g>
                    )
                  })}
                </svg>

                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                  {graphData.factions.map((fac) => (
                    <span key={fac.name} className="pill">
                      {fac.name}: {fac.member_ids.length} người
                    </span>
                  ))}
                </div>

                {graphData.edges.length > 0 && (
                  <ul style={{ margin: 0, paddingLeft: '18px' }}>
                    {graphData.edges.map((edge) => (
                      <li key={edge.id}>
                        <span className="pill">{RELATION_CATEGORY_LABELS[edge.category] ?? edge.category}</span>{' '}
                        <strong>{edge.label}</strong>
                        {edge.evidence_quote ? ` — "${edge.evidence_quote}"` : ''}
                      </li>
                    ))}
                  </ul>
                )}
              </>
            )}

            {characters.length >= 2 && (
              <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', paddingTop: '8px' }}>
                <select className="field-input" value={relSourceId} onChange={(e) => setRelSourceId(e.target.value)}>
                  {characters.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.primary_name}
                    </option>
                  ))}
                </select>
                <select className="field-input" value={relCategory} onChange={(e) => setRelCategory(e.target.value)}>
                  <option value="bloodline">Huyết thống</option>
                  <option value="mentorship">Sư đồ</option>
                  <option value="alliance">Liên minh</option>
                  <option value="rivalry">Thù địch</option>
                </select>
                <input
                  className="field-input"
                  placeholder="Nhãn quan hệ (vd: Sư phụ, Huynh đệ)"
                  value={relLabel}
                  onChange={(e) => setRelLabel(e.target.value)}
                />
                <select className="field-input" value={relTargetId} onChange={(e) => setRelTargetId(e.target.value)}>
                  {characters.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.primary_name}
                    </option>
                  ))}
                </select>
                <input
                  className="field-input"
                  placeholder="Câu gốc làm bằng chứng"
                  value={relQuote}
                  onChange={(e) => setRelQuote(e.target.value)}
                />
                <button
                  type="button"
                  className="primary-btn"
                  onClick={async () => {
                    if (!relLabel.trim() || !relSourceId || !relTargetId) return
                    await createRelationshipEdge(
                      storyId,
                      relSourceId,
                      relTargetId,
                      relCategory,
                      relLabel.trim(),
                      relQuote.trim(),
                    )
                    setRelLabel('')
                    setRelQuote('')
                    await loadGraph()
                  }}
                >
                  Thêm quan hệ
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {subTab === 'calendar' && calendar && (
        <div style={{ display: 'grid', gap: '14px' }}>
          <div className="card" style={{ display: 'grid', gap: '10px' }}>
            <h3>Lịch thế giới: {calendar.era_name}</h3>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
              <label>
                Năm:
                <input
                  type="number"
                  min={1}
                  className="field-input"
                  style={{ width: '80px', marginLeft: '6px' }}
                  value={selYear}
                  onChange={(e) => setSelYear(Math.max(1, Number(e.target.value) || 1))}
                />
              </label>
              <label>
                Tháng:
                <select
                  className="field-input"
                  style={{ marginLeft: '6px' }}
                  value={selMonth}
                  onChange={(e) => setSelMonth(Number(e.target.value) || 1)}
                >
                  {calendar.months.map((m, idx) => (
                    <option key={m} value={idx + 1}>
                      {idx + 1}. {m}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Ngày:
                <input
                  type="number"
                  min={1}
                  max={calendar.days_per_month}
                  className="field-input"
                  style={{ width: '80px', marginLeft: '6px' }}
                  value={selDay}
                  onChange={(e) => setSelDay(Math.max(1, Number(e.target.value) || 1))}
                />
              </label>
              <span className="pill">Mùa: {calendar.selected_date.season}</span>
              <span className="pill">
                Trăng: {calendar.selected_date.moon.phase_name} (ngày {calendar.selected_date.moon.day_in_cycle}/
                {calendar.selected_date.moon.cycle_days})
              </span>
            </div>

            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <input
                className="field-input"
                placeholder="Tên kỷ nguyên"
                value={eraInput}
                onChange={(e) => setEraInput(e.target.value)}
              />
              <input
                className="field-input"
                style={{ minWidth: '260px' }}
                placeholder="Tên các tháng (phân cách bằng dấu phẩy)"
                value={monthsInput}
                onChange={(e) => setMonthsInput(e.target.value)}
              />
              <input
                type="number"
                min={1}
                className="field-input"
                style={{ width: '90px' }}
                value={daysPerMonthInput}
                onChange={(e) => setDaysPerMonthInput(Number(e.target.value) || 30)}
              />
              <input
                type="number"
                min={1}
                className="field-input"
                style={{ width: '90px' }}
                value={moonCycleInput}
                onChange={(e) => setMoonCycleInput(Number(e.target.value) || 28)}
              />
              <button
                type="button"
                className="secondary-btn"
                onClick={async () => {
                  const months = monthsInput
                    .split(',')
                    .map((s) => s.trim())
                    .filter(Boolean)
                  await updateWorldCalendar(storyId, {
                    era_name: eraInput.trim() || 'Kỷ Nguyên Mới',
                    months,
                    days_per_month: daysPerMonthInput,
                    seasons: calendar.seasons,
                    moon_cycle_days: moonCycleInput,
                    moon_phase_names: calendar.moon_phase_names,
                  })
                  setStatusMessage('Đã cập nhật cấu hình lịch thế giới.')
                  await loadCalendar()
                }}
              >
                Lưu cấu hình lịch
              </button>
            </div>
          </div>

          <div className="card" style={{ display: 'grid', gap: '10px' }}>
            <h3>Sinh nhật, lễ hội và mốc sự kiện</h3>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <input
                className="field-input"
                placeholder="Tên sự kiện (vd: Lễ Hội Hoa Đăng)"
                value={eventTitle}
                onChange={(e) => setEventTitle(e.target.value)}
              />
              <select className="field-input" value={eventType} onChange={(e) => setEventType(e.target.value)}>
                <option value="festival">Lễ hội</option>
                <option value="birthday">Sinh nhật</option>
                <option value="milestone">Mốc sự kiện</option>
                <option value="moon">Chu kỳ trăng</option>
              </select>
              <input
                className="field-input"
                placeholder="Ghi chú"
                value={eventNotes}
                onChange={(e) => setEventNotes(e.target.value)}
              />
              <button
                type="button"
                className="primary-btn"
                onClick={async () => {
                  if (!eventTitle.trim()) return
                  await createCalendarEvent(storyId, {
                    title: eventTitle.trim(),
                    event_type: eventType,
                    month_index: selMonth,
                    day_of_month: selDay,
                    year_number: selYear,
                    notes: eventNotes.trim(),
                    recurring: true,
                  })
                  setEventTitle('')
                  setEventNotes('')
                  await loadCalendar()
                }}
              >
                Thêm vào ngày {selDay}/{selMonth}
              </button>
            </div>

            {calendar.events.length === 0 ? (
              <p className="muted-text">Chưa có sự kiện nào trên lịch thế giới.</p>
            ) : (
              <ul style={{ margin: 0, paddingLeft: '18px' }}>
                {calendar.events.map((ev) => (
                  <li key={ev.id} style={{ display: 'flex', gap: '8px', alignItems: 'center', marginBottom: '6px' }}>
                    <span className="pill">{ev.event_type}</span>
                    <strong>
                      Ngày {ev.day_of_month}/{ev.month_index} — {ev.title}
                    </strong>
                    {ev.notes && <span className="muted-text">({ev.notes})</span>}
                    <button
                      type="button"
                      className="secondary-btn"
                      onClick={async () => {
                        await deleteCalendarEvent(storyId, ev.id)
                        await loadCalendar()
                      }}
                    >
                      Xóa
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </section>
  )
}
