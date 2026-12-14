import { useEffect, useState, type FormEvent } from 'react'
import {
  fetchSystemSettings,
  moveStoragePath,
  saveSystemSettings,
  type SystemSettingsResponse,
} from '../api/stories'

interface SystemSettingsPageProps {
  onStorageMoved?: () => void
}

function readStoredNumber(key: string, fallback: number, min: number, max: number): number {
  try {
    const raw = localStorage.getItem(key)
    const parsed = raw ? Number(raw) : Number.NaN
    if (Number.isFinite(parsed)) {
      return Math.max(min, Math.min(max, Math.round(parsed)))
    }
    return fallback
  } catch {
    return fallback
  }
}

export function SystemSettingsPage({ onStorageMoved }: SystemSettingsPageProps) {
  const [settings, setSettings] = useState<SystemSettingsResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  // Nhóm Kho truyện
  const [newStorageDir, setNewStorageDir] = useState('')
  const [confirmMovePending, setConfirmMovePending] = useState(false)
  const [clueThreshold, setClueThreshold] = useState(10)

  // Nhóm Máy chủ & Đường hầm
  const [serverPort, setServerPort] = useState(8000)
  const [tunnelUrl, setTunnelUrl] = useState('')
  const [autostartEnabled, setAutostartEnabled] = useState(false)

  // Nhóm Sao lưu
  const [localBackupMinutes, setLocalBackupMinutes] = useState(0)

  // Nhóm Giao diện & Dòng thời gian (lưu cục bộ trình duyệt)
  const [uiTheme, setUiTheme] = useState<'light' | 'dark'>(() => {
    try {
      return localStorage.getItem('ssb:theme') === 'dark' ? 'dark' : 'light'
    } catch {
      return 'light'
    }
  })
  const [readerFontPx, setReaderFontPx] = useState<number>(() =>
    readStoredNumber('ssb:readerFontPx', 20, 16, 28),
  )
  const [timelineSpeedMs, setTimelineSpeedMs] = useState<string>(() => {
    try {
      const v = localStorage.getItem('ssb:timelinePlaySpeed')
      return v === '900' || v === '1400' || v === '2200' ? v : '1400'
    } catch {
      return '1400'
    }
  })

  useEffect(() => {
    setLoading(true)
    void fetchSystemSettings()
      .then((res) => {
        setSettings(res)
        setNewStorageDir(res.storage_dir)
        setClueThreshold(res.default_clue_threshold)
        setServerPort(res.server_port)
        setTunnelUrl(res.tunnel_url)
        setAutostartEnabled(res.autostart_enabled)
        setLocalBackupMinutes(res.local_backup_interval_minutes)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Không tải được cài đặt hệ thống.'))
      .finally(() => setLoading(false))
  }, [])

  async function handleSaveBackendSettings(e: FormEvent) {
    e.preventDefault()
    if (
      settings &&
      serverPort !== settings.server_port &&
      !window.confirm(`Đổi cổng máy chủ sang ${serverPort} cần khởi động lại máy chủ để có hiệu lực. Xác nhận lưu?`)
    ) {
      return
    }
    setBusy('save')
    setError(null)
    setNotice(null)
    try {
      const updated = await saveSystemSettings({
        server_port: serverPort,
        tunnel_url: tunnelUrl,
        local_backup_interval_minutes: localBackupMinutes,
        default_clue_threshold: clueThreshold,
        autostart_enabled: autostartEnabled,
      })
      setSettings(updated)
      setNotice('Đã lưu cài đặt hệ thống.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không lưu được cài đặt hệ thống.')
    } finally {
      setBusy(null)
    }
  }

  async function handleToggleAutostart() {
    const next = !autostartEnabled
    if (!window.confirm(next ? 'Bật tự khởi động máy chủ & đường hầm cùng máy?' : 'Tắt tự khởi động cùng máy?')) {
      return
    }
    setBusy('autostart')
    setError(null)
    setNotice(null)
    try {
      const updated = await saveSystemSettings({ autostart_enabled: next })
      setSettings(updated)
      setAutostartEnabled(updated.autostart_enabled)
      setNotice(next ? 'Đã bật cấu hình tự khởi động cùng máy.' : 'Đã tắt tự khởi động cùng máy.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không cập nhật được tự khởi động.')
    } finally {
      setBusy(null)
    }
  }

  async function handleConfirmMoveStorage() {
    setBusy('move')
    setError(null)
    setNotice(null)
    try {
      const res = await moveStoragePath(newStorageDir, true)
      setConfirmMovePending(false)
      setNotice(
        `Đã sao lưu an toàn vào ${res.backup_dir} và chuyển kho truyện sang ${res.new_db_path}.`,
      )
      const fresh = await fetchSystemSettings()
      setSettings(fresh)
      onStorageMoved?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không chuyển được thư mục kho truyện.')
    } finally {
      setBusy(null)
    }
  }

  function applyThemeSetting(nextTheme: 'light' | 'dark') {
    const safeTheme = nextTheme === 'dark' ? 'dark' : 'light'
    setUiTheme(safeTheme)
    document.documentElement.dataset.theme = safeTheme
    try {
      localStorage.setItem('ssb:theme', safeTheme)
    } catch {
      // Bỏ qua nếu trình duyệt chặn lưu trữ
    }
    setNotice(`Đã chuyển giao diện sang chế độ ${safeTheme === 'dark' ? 'tối' : 'sáng'}.`)
  }

  function applyFontSetting(px: number) {
    const safePx = Math.max(16, Math.min(28, Math.round(px)))
    setReaderFontPx(safePx)
    try {
      localStorage.setItem('ssb:readerFontPx', String(safePx))
    } catch {
      // Bỏ qua
    }
    setNotice(`Đã đặt cỡ chữ đọc mặc định là ${safePx}px.`)
  }

  function applyTimelineSpeed(speed: string) {
    const safeSpeed = speed === '900' || speed === '1400' || speed === '2200' ? speed : '1400'
    setTimelineSpeedMs(safeSpeed)
    try {
      localStorage.setItem('ssb:timelinePlaySpeed', safeSpeed)
    } catch {
      // Bỏ qua
    }
    setNotice('Đã cập nhật tốc độ phát dòng thời gian.')
  }

  const autostartLabel =
    settings?.autostart_status === 'enabled'
      ? 'Đang bật (systemd)'
      : settings?.autostart_status === 'disabled'
        ? 'Đang tắt'
        : 'Chưa gắn dịch vụ nền trên hệ điều hành này'

  return (
    <div className="settings-page-grid">
      <section className="panel-card">
        <h2>Cài đặt hệ thống</h2>
        <p className="panel-desc">
          Tùy chỉnh thư mục kho truyện, máy chủ tại nhà, bảo mật, sao lưu và giao diện đọc. Các khóa bí mật không bao giờ hiển thị lại ở đây.
        </p>

        {loading && <p>Đang tải cài đặt...</p>}
        {error && <div className="error-banner">{error}</div>}
        {notice && <div className="success-banner">{notice}</div>}
      </section>

      {/* 1. Kho truyện */}
      <section className="panel-card">
        <h3>1. Kho truyện</h3>
        <p className="muted-text" style={{ marginTop: 0 }}>
          Đường dẫn tệp kho hiện tại: <code>{settings?.db_path ?? '—'}</code>
        </p>
        <div className="settings-field-row">
          <label className="settings-label" htmlFor="storage-dir-input">
            Thư mục lưu kho trên máy nhà
          </label>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
            <input
              id="storage-dir-input"
              type="text"
              className="network-search-input"
              value={newStorageDir}
              onChange={(e) => {
                setNewStorageDir(e.target.value)
                setConfirmMovePending(false)
              }}
              placeholder="/duong/dan/thu-muc-kho"
            />
            {!confirmMovePending ? (
              <button
                type="button"
                className="secondary-btn"
                disabled={busy !== null || !settings || newStorageDir.trim() === settings.storage_dir}
                onClick={() => setConfirmMovePending(true)}
              >
                Chuyển kho sang thư mục này
              </button>
            ) : (
              <div className="settings-confirm-box">
                <span>
                  Hệ thống sẽ tự động sao lưu kho cũ trước khi sao chép sang thư mục mới. Xác nhận chuyển?
                </span>
                <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.45rem' }}>
                  <button
                    type="button"
                    className="primary-button"
                    disabled={busy !== null}
                    onClick={() => void handleConfirmMoveStorage()}
                  >
                    {busy === 'move' ? 'Đang sao lưu & chuyển...' : 'Xác nhận chuyển kho'}
                  </button>
                  <button
                    type="button"
                    className="secondary-btn"
                    disabled={busy !== null}
                    onClick={() => setConfirmMovePending(false)}
                  >
                    Hủy
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </section>

      <form onSubmit={handleSaveBackendSettings} className="settings-form-stack">
        {/* 2. Máy chủ và đường hầm */}
        <section className="panel-card">
          <h3>2. Máy chủ và đường hầm</h3>
          <div className="settings-two-col">
            <label className="settings-field">
              <span>Cổng máy chủ (1024–65535)</span>
              <input
                type="number"
                min={1024}
                max={65535}
                value={serverPort}
                onChange={(e) => setServerPort(Number(e.target.value))}
              />
            </label>
            <label className="settings-field">
              <span>Địa chỉ đường hầm cố định (HTTPS)</span>
              <input
                type="url"
                placeholder="https://ten-may.tailecc64a.ts.net"
                value={tunnelUrl}
                onChange={(e) => setTunnelUrl(e.target.value)}
              />
            </label>
          </div>
          <div className="settings-autostart-row">
            <div>
              <strong>Tự khởi động cùng máy</strong>
              <div className="muted-text" style={{ fontSize: '0.88rem' }}>
                Trạng thái: {autostartLabel}
              </div>
            </div>
            <button
              type="button"
              className={autostartEnabled ? 'primary-button' : 'secondary-btn'}
              disabled={busy !== null}
              onClick={() => void handleToggleAutostart()}
            >
              {autostartEnabled ? 'Đang bật — Bấm để tắt' : 'Đang tắt — Bấm để bật'}
            </button>
          </div>
        </section>

        {/* 3. Đăng nhập & 4. Sao lưu */}
        <section className="panel-card">
          <h3>3. Đăng nhập (chỉ xem trạng thái)</h3>
          <div className="settings-status-pills">
            <span className="badge-tag">
              Tài khoản: {settings?.auth_username ?? 'tacgia'} ({settings?.auth_enabled ? 'Đang bật khóa' : 'Đang tắt khóa'})
            </span>
            <span className="badge-tag">
              Mật khẩu: {settings?.password_configured ? 'Đã đặt' : 'Chưa đặt'}
            </span>
            <span className="badge-tag">
              Khóa ký phiên: {settings?.auth_secret_configured ? 'Đã đặt' : 'Chưa đặt'}
            </span>
            <span className="badge-tag">
              Thời hạn phiên: {settings?.session_ttl_hours ?? 24} giờ
            </span>
          </div>
        </section>

        <section className="panel-card">
          <h3>4. Sao lưu &amp; Nhắc manh mối</h3>
          <div className="settings-two-col">
            <label className="settings-field">
              <span>Lịch sao lưu cục bộ tự động (phút, 0 = tắt)</span>
              <input
                type="number"
                min={0}
                max={10080}
                value={localBackupMinutes}
                onChange={(e) => setLocalBackupMinutes(Number(e.target.value))}
              />
            </label>
            <label className="settings-field">
              <span>Ngưỡng nhắc manh mối bị quên mặc định (số chương)</span>
              <input
                type="number"
                min={1}
                max={100}
                value={clueThreshold}
                onChange={(e) => setClueThreshold(Number(e.target.value))}
              />
            </label>
          </div>
          <p className="muted-text" style={{ marginBottom: 0 }}>
            Dropbox: {settings?.dropbox_configured ? 'Đã đặt khóa ứng dụng' : 'Chưa đặt khóa ứng dụng'} ·{' '}
            {settings?.dropbox_connected ? 'Đã kết nối tài khoản' : 'Chưa kết nối tài khoản'}
          </p>
        </section>

        <div>
          <button type="submit" className="primary-button" disabled={busy !== null}>
            {busy === 'save' ? 'Đang lưu cài đặt...' : 'Lưu cài đặt máy nhà'}
          </button>
        </div>
      </form>

      {/* 5. Giao diện & 6. Dòng thời gian */}
      <section className="panel-card">
        <h3>5. Giao diện &amp; 6. Dòng thời gian</h3>
        <div className="settings-two-col">
          <div className="settings-field">
            <span>Chế độ màu giao diện</span>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <button
                type="button"
                className={uiTheme === 'light' ? 'primary-button' : 'secondary-btn'}
                onClick={() => applyThemeSetting('light')}
              >
                Sáng
              </button>
              <button
                type="button"
                className={uiTheme === 'dark' ? 'primary-button' : 'secondary-btn'}
                onClick={() => applyThemeSetting('dark')}
              >
                Tối
              </button>
            </div>
          </div>
          <label className="settings-field">
            <span>Cỡ chữ đọc toàn văn mặc định ({readerFontPx}px)</span>
            <input
              type="range"
              min={16}
              max={28}
              step={2}
              value={readerFontPx}
              onChange={(e) => applyFontSetting(Number(e.target.value))}
            />
          </label>
          <label className="settings-field">
            <span>Tốc độ phát dòng thời gian</span>
            <select value={timelineSpeedMs} onChange={(e) => applyTimelineSpeed(e.target.value)}>
              <option value="900">Nhanh (0.9 giây/mốc)</option>
              <option value="1400">Vừa (1.4 giây/mốc)</option>
              <option value="2200">Chậm (2.2 giây/mốc)</option>
            </select>
          </label>
        </div>
      </section>
    </div>
  )
}
