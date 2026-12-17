import { useEffect, useState, type FormEvent } from 'react'
import {
  changePassword,
  fetchSystemSettings,
  moveStoragePath,
  restoreBackupFile,
  saveSystemSettings,
  type BackupRestoreFileResponse,
  type StorySummary,
  type SystemSettingsResponse,
} from '../api/stories'
import { AppConfirmDialog } from './AppConfirmDialog'
import { FileDropzone, inspectBackupFile, type DropzoneFileEntry } from './FileDropzone'

interface SystemSettingsPageProps {
  stories?: StorySummary[]
  selectedStoryId?: string
  onRequestDeleteStory?: (story: StorySummary) => void
  onStorageMoved?: () => void
  onPasswordChanged?: (loggedOut: boolean) => void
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

export function SystemSettingsPage({
  stories = [],
  selectedStoryId = '',
  onRequestDeleteStory,
  onStorageMoved,
  onPasswordChanged,
}: SystemSettingsPageProps) {
  const [settings, setSettings] = useState<SystemSettingsResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  // Đổi mật khẩu
  const [pwModalOpen, setPwModalOpen] = useState(false)
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showCurrentPw, setShowCurrentPw] = useState(false)
  const [showNewPw, setShowNewPw] = useState(false)
  const [showConfirmPw, setShowConfirmPw] = useState(false)
  const [pwError, setPwError] = useState<string | null>(null)
  const [pwSaving, setPwSaving] = useState(false)

  // Nhóm Kho truyện
  const [newStorageDir, setNewStorageDir] = useState('')
  const [confirmMovePending, setConfirmMovePending] = useState(false)
  const [clueThreshold, setClueThreshold] = useState(10)

  // Nhóm Máy chủ & Đường hầm
  const [serverPort, setServerPort] = useState(8000)
  const [tunnelUrl, setTunnelUrl] = useState('')
  const [autostartEnabled, setAutostartEnabled] = useState(false)
  const [pendingSettingsConfirm, setPendingSettingsConfirm] = useState<'save-port' | 'autostart' | null>(null)

  // Khôi phục thử từ tệp sao lưu cục bộ
  const [backupEntries, setBackupEntries] = useState<DropzoneFileEntry[]>([])
  const [backupRestoreResult, setBackupRestoreResult] = useState<BackupRestoreFileResponse | null>(null)

  async function handleRestoreBackupFile() {
    const file = backupEntries[0]?.file
    if (!file) return
    setBusy('restore-file')
    setError(null)
    setNotice(null)
    try {
      const res = await restoreBackupFile(file)
      setBackupRestoreResult(res)
      setNotice(
        `Đã kiểm tra & giải nén "${res.filename}" vào thư mục riêng (${res.story_count} truyện, ${res.chapter_count} chương). Kho đang chạy vẫn giữ nguyên.`,
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không khôi phục được tệp sao lưu.')
    } finally {
      setBusy(null)
    }
  }

  // Nhóm Sao lưu
  const [localBackupMinutes, setLocalBackupMinutes] = useState(0)
  const [omnirouteEnabled, setOmnirouteEnabled] = useState(false)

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
        setOmnirouteEnabled(Boolean(res.omniroute_enabled))
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Không tải được cài đặt hệ thống.'))
      .finally(() => setLoading(false))
  }, [])

  function handleSaveBackendSettings(e: FormEvent) {
    e.preventDefault()
    if (settings && serverPort !== settings.server_port) {
      setPendingSettingsConfirm('save-port')
      return
    }
    void performSaveBackendSettings()
  }

  async function performSaveBackendSettings() {
    setPendingSettingsConfirm(null)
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
        omniroute_enabled: omnirouteEnabled,
      })
      setSettings(updated)
      setNotice('Đã lưu cài đặt hệ thống.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không lưu được cài đặt hệ thống.')
    } finally {
      setBusy(null)
    }
  }

  function handleToggleAutostart() {
    setPendingSettingsConfirm('autostart')
  }

  async function performToggleAutostart() {
    const next = !autostartEnabled
    setPendingSettingsConfirm(null)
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

  function openPasswordModal() {
    setCurrentPassword('')
    setNewPassword('')
    setConfirmPassword('')
    setShowCurrentPw(false)
    setShowNewPw(false)
    setShowConfirmPw(false)
    setPwError(null)
    setPwModalOpen(true)
  }

  async function handleChangePassword(e: FormEvent) {
    e.preventDefault()
    setPwError(null)
    if (settings?.password_configured && !currentPassword) {
      setPwError('Vui lòng nhập mật khẩu hiện tại.')
      return
    }
    if (newPassword.length < 8) {
      setPwError('Mật khẩu mới phải có ít nhất 8 ký tự.')
      return
    }
    if (newPassword !== confirmPassword) {
      setPwError('Mật khẩu mới và phần nhập lại không khớp.')
      return
    }
    setPwSaving(true)
    try {
      const res = await changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      })
      setPwModalOpen(false)
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
      setNotice(res.message)
      const fresh = await fetchSystemSettings().catch(() => null)
      if (fresh) setSettings(fresh)
      onPasswordChanged?.(res.logged_out)
    } catch (err) {
      setPwError(err instanceof Error ? err.message : 'Không đổi được mật khẩu.')
    } finally {
      setPwSaving(false)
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
        {onRequestDeleteStory && (
          <div className="settings-story-list-box">
            <div className="settings-label" style={{ marginBottom: '0.45rem' }}>
              Danh sách truyện trong kho ({stories.length})
            </div>
            {stories.length === 0 ? (
              <p className="muted-text" style={{ margin: 0 }}>Chưa có truyện nào trong kho.</p>
            ) : (
              <ul className="settings-story-list">
                {stories.map((story) => (
                  <li key={story.id} className="settings-story-item">
                    <div className="settings-story-meta">
                      <strong>{story.title}</strong>
                      <span className="muted-text">
                        {story.chapter_count ?? 0} chương
                        {story.author ? ` · Tác giả: ${story.author}` : ''}
                        {story.id === selectedStoryId ? ' · Đang xem' : ''}
                      </span>
                    </div>
                    <button
                      type="button"
                      className="danger-button compact-button"
                      disabled={busy !== null}
                      onClick={() => onRequestDeleteStory(story)}
                    >
                      Xóa truyện
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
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
              onClick={handleToggleAutostart}
            >
              {autostartEnabled ? 'Đang bật — Bấm để tắt' : 'Đang tắt — Bấm để bật'}
            </button>
          </div>
        </section>

        {/* 3. Đăng nhập & 4. Sao lưu */}
        <section className="panel-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <h3 style={{ margin: 0 }}>3. Đăng nhập &amp; Bảo mật</h3>
            <button type="button" className="secondary-btn" onClick={openPasswordModal}>
              Đổi mật khẩu
            </button>
          </div>
          <div className="settings-status-pills" style={{ marginTop: '0.6rem' }}>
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
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.5rem', marginTop: '0.75rem', fontSize: '0.92rem' }}>
            <input
              type="checkbox"
              checked={omnirouteEnabled}
              onChange={(e) => setOmnirouteEnabled(e.target.checked)}
            />
            Bật diễn giải nâng cao qua OmniRoute (tùy chọn P2, tắt mặc định ·{' '}
            {settings?.omniroute_configured ? 'Đã đặt khóa trên máy nhà' : 'Chưa đặt khóa trên máy nhà'})
          </label>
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

      {/* Khôi phục thử từ tệp sao lưu */}
      <section className="panel-card">
        <h3>Khôi phục thử từ tệp sao lưu</h3>
        <p className="panel-desc" style={{ marginTop: 0 }}>
          Kéo thả tệp <code>.zip</code>, <code>.sqlite3</code> hoặc <code>.db</code> vào đây để kiểm tra và giải nén vào thư mục thử nghiệm riêng. Kho đang chạy tuyệt đối không bị ghi đè.
        </p>
        <div className="upload-controls">
          <FileDropzone
            ariaLabel="Chọn tệp sao lưu để khôi phục thử"
            accept=".zip,.sqlite3,.db"
            allowedExtensions={['.zip', '.sqlite3', '.db']}
            maxBytes={100 * 1024 * 1024}
            multiple={false}
            helperText="Chỉ nhận 1 tệp sao lưu (.zip, .sqlite3, .db) · tối đa 100 MB"
            items={backupEntries}
            onItemsChange={(next) => {
              setBackupEntries(next)
              setBackupRestoreResult(null)
            }}
            inspectFile={inspectBackupFile}
            disabled={busy !== null}
          />
          <div>
            <button
              type="button"
              className="primary-button"
              disabled={backupEntries.length === 0 || busy !== null}
              onClick={() => void handleRestoreBackupFile()}
            >
              {busy === 'restore-file' ? 'Đang kiểm tra & giải nén...' : 'Khôi phục thử từ tệp sao lưu'}
            </button>
          </div>
        </div>
        {backupRestoreResult && (
          <div className="report-box" style={{ marginTop: '0.75rem' }}>
            <p style={{ margin: '0 0 0.3rem' }}>
              <strong>Kết quả kiểm tra bản sao lưu:</strong> {backupRestoreResult.story_count} truyện ·{' '}
              {backupRestoreResult.chapter_count} chương
              {backupRestoreResult.facts_files.length > 0 &&
                ` · ${backupRestoreResult.facts_files.length} tệp dữ kiện`}
            </p>
            <p className="muted-text" style={{ margin: 0, wordBreak: 'break-all' }}>
              Thư mục thử nghiệm: <code>{backupRestoreResult.restored_dir}</code>
            </p>
          </div>
        )}
      </section>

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

      {pwModalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="change-password-title"
          onClick={() => setPwModalOpen(false)}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(15, 23, 42, 0.58)',
            zIndex: 140,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '16px',
          }}
        >
          <div
            className="panel-card"
            onClick={(e) => e.stopPropagation()}
            style={{
              width: '100%',
              maxWidth: '460px',
              margin: 0,
              boxShadow: '0 20px 50px rgba(15, 23, 42, 0.35)',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.6rem' }}>
              <h3 id="change-password-title" style={{ margin: 0 }}>
                Đổi mật khẩu đăng nhập
              </h3>
              <button type="button" className="secondary-btn" onClick={() => setPwModalOpen(false)}>
                Đóng
              </button>
            </div>
            <p className="muted-text" style={{ marginTop: 0 }}>
              Mật khẩu mới tối thiểu 8 ký tự. Sau khi đổi, các phiên đăng nhập cũ sẽ tự động đăng xuất.
            </p>
            {pwError && <div className="error-banner" style={{ marginBottom: '0.65rem' }}>{pwError}</div>}
            <form onSubmit={(e) => void handleChangePassword(e)} style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
              {settings?.password_configured && (
                <label className="settings-field">
                  <span>Mật khẩu hiện tại</span>
                  <div style={{ display: 'flex', gap: '0.4rem' }}>
                    <input
                      type={showCurrentPw ? 'text' : 'password'}
                      autoComplete="current-password"
                      value={currentPassword}
                      onChange={(e) => setCurrentPassword(e.target.value)}
                      style={{ flex: 1 }}
                    />
                    <button
                      type="button"
                      className="secondary-btn"
                      onClick={() => setShowCurrentPw((v) => !v)}
                    >
                      {showCurrentPw ? 'Ẩn' : 'Hiện'}
                    </button>
                  </div>
                </label>
              )}
              <label className="settings-field">
                <span>Mật khẩu mới (ít nhất 8 ký tự)</span>
                <div style={{ display: 'flex', gap: '0.4rem' }}>
                  <input
                    type={showNewPw ? 'text' : 'password'}
                    autoComplete="new-password"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    style={{ flex: 1 }}
                  />
                  <button
                    type="button"
                    className="secondary-btn"
                    onClick={() => setShowNewPw((v) => !v)}
                  >
                    {showNewPw ? 'Ẩn' : 'Hiện'}
                  </button>
                </div>
              </label>
              <label className="settings-field">
                <span>Nhập lại mật khẩu mới</span>
                <div style={{ display: 'flex', gap: '0.4rem' }}>
                  <input
                    type={showConfirmPw ? 'text' : 'password'}
                    autoComplete="new-password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    style={{ flex: 1 }}
                  />
                  <button
                    type="button"
                    className="secondary-btn"
                    onClick={() => setShowConfirmPw((v) => !v)}
                  >
                    {showConfirmPw ? 'Ẩn' : 'Hiện'}
                  </button>
                </div>
              </label>
              <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.25rem' }}>
                <button type="submit" className="primary-button" disabled={pwSaving}>
                  {pwSaving ? 'Đang cập nhật...' : 'Xác nhận đổi mật khẩu'}
                </button>
                <button type="button" className="secondary-btn" onClick={() => setPwModalOpen(false)}>
                  Hủy
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
      <AppConfirmDialog
        open={pendingSettingsConfirm !== null}
        title={pendingSettingsConfirm === 'autostart' ? 'Xác nhận tự khởi động' : 'Xác nhận đổi cổng máy chủ'}
        message={
          pendingSettingsConfirm === 'autostart'
            ? autostartEnabled
              ? 'Tắt tự khởi động máy chủ và đường hầm cùng máy?'
              : 'Bật tự khởi động máy chủ và đường hầm cùng máy?'
            : `Đổi cổng máy chủ sang ${serverPort}? Cần khởi động lại máy chủ để thay đổi có hiệu lực.`
        }
        confirmLabel="Xác nhận"
        busy={busy !== null}
        busyLabel="Đang lưu..."
        onCancel={() => setPendingSettingsConfirm(null)}
        onConfirm={() => {
          if (pendingSettingsConfirm === 'autostart') {
            void performToggleAutostart()
          } else {
            void performSaveBackendSettings()
          }
        }}
      />
    </div>
  )
}
