import { useState, type FormEvent } from 'react'
import type { LocationItem } from '../api/stories'

interface TimelineLocationEditorProps {
  location: LocationItem
  allLocations: LocationItem[]
  busy: boolean
  onSave: (
    locationId: string,
    payload: {
      name: string
      level: string
      parent_id: string | null
      map_x: number
      map_y: number
      color: string
    },
  ) => Promise<void>
  onDelete: (locationId: string) => Promise<void>
  onClose: () => void
}

const COLOR_PRESETS = ['#38bdf8', '#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#a855f7']

export function TimelineLocationEditor({
  location,
  allLocations,
  busy,
  onSave,
  onDelete,
  onClose,
}: Readonly<TimelineLocationEditorProps>) {
  const [name, setName] = useState(location.name)
  const [level, setLevel] = useState(location.level)
  const [parentId, setParentId] = useState(location.parent_id ?? '')
  const [mapX, setMapX] = useState(String(location.map_x))
  const [mapY, setMapY] = useState(String(location.map_y))
  const [color, setColor] = useState(location.color || '#38bdf8')
  const [confirmDelete, setConfirmDelete] = useState(false)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    if (!name.trim()) return
    await onSave(location.id, {
      name: name.trim(),
      level,
      parent_id: parentId || null,
      map_x: Number(mapX) || 50,
      map_y: Number(mapY) || 50,
      color,
    })
  }

  return (
    <form className="inline-form-card timeline-loc-editor" onSubmit={(e) => void handleSubmit(e)}>
      <div className="timeline-editor-head">
        <h3>Chỉnh sửa địa điểm: {location.name}</h3>
        <button type="button" className="secondary-btn" onClick={onClose} disabled={busy}>
          Đóng
        </button>
      </div>
      <div className="form-grid">
        <label className="timeline-field-label">
          <span>Tên địa điểm</span>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
        </label>
        <label className="timeline-field-label">
          <span>Cấp bậc</span>
          <select value={level} onChange={(e) => setLevel(e.target.value)}>
            <option value="realm">Vùng đất</option>
            <option value="country">Quốc gia</option>
            <option value="region">Khu vực</option>
            <option value="place">Nơi chốn</option>
          </select>
        </label>
        <label className="timeline-field-label">
          <span>Thuộc địa điểm cha</span>
          <select value={parentId} onChange={(e) => setParentId(e.target.value)}>
            <option value="">Không có cấp cha</option>
            {allLocations
              .filter((loc) => loc.id !== location.id)
              .map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.name}
                </option>
              ))}
          </select>
        </label>
        <label className="timeline-field-label">
          <span>Tọa độ ngang (2–98)</span>
          <input
            type="number"
            min={2}
            max={98}
            step="any"
            value={mapX}
            onChange={(e) => setMapX(e.target.value)}
          />
        </label>
        <label className="timeline-field-label">
          <span>Tọa độ dọc (2–98)</span>
          <input
            type="number"
            min={2}
            max={98}
            step="any"
            value={mapY}
            onChange={(e) => setMapY(e.target.value)}
          />
        </label>
        <div className="timeline-field-label">
          <span>Màu thẻ</span>
          <div className="timeline-color-row">
            {COLOR_PRESETS.map((preset) => (
              <button
                key={preset}
                type="button"
                className={color.toLowerCase() === preset ? 'color-swatch active' : 'color-swatch'}
                style={{ backgroundColor: preset }}
                aria-label={`Chọn màu ${preset}`}
                onClick={() => setColor(preset)}
              />
            ))}
            <input
              type="color"
              aria-label="Màu tùy chọn"
              value={color}
              onChange={(e) => setColor(e.target.value)}
            />
          </div>
        </div>
      </div>

      <div className="timeline-editor-actions">
        <button type="submit" className="primary-button compact-button" disabled={busy}>
          Lưu địa điểm
        </button>

        {!confirmDelete ? (
          <button
            type="button"
            className="danger-button compact-button"
            disabled={busy}
            onClick={() => setConfirmDelete(true)}
          >
            Xóa địa điểm
          </button>
        ) : (
          <div className="timeline-confirm-delete">
            <span>Xác nhận xóa "{location.name}"?</span>
            <button
              type="button"
              className="danger-button compact-button"
              disabled={busy}
              onClick={() => void onDelete(location.id)}
            >
              Xác nhận xóa
            </button>
            <button
              type="button"
              className="secondary-btn"
              disabled={busy}
              onClick={() => setConfirmDelete(false)}
            >
              Giữ lại
            </button>
          </div>
        )}
      </div>
    </form>
  )
}
