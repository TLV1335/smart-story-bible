import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  disconnectDropbox,
  exchangeDropboxCode,
  fetchDropboxAuthUrl,
  fetchDropboxStatus,
  getApiOrigin,
  listDropboxBackups,
  restoreDropboxTest,
  runDropboxBackup,
  updateDropboxSchedule,
  type DropboxBackupItem,
  type DropboxRestoreTestResponse,
  type DropboxStatusResponse,
} from '../api/stories'

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export function DropboxBackupPanel() {
  const [status, setStatus] = useState<DropboxStatusResponse | null>(null)
  const [backups, setBackups] = useState<DropboxBackupItem[]>([])
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [pendingState, setPendingState] = useState<string | null>(null)
  const [manualCode, setManualCode] = useState('')
  const [restoreResult, setRestoreResult] = useState<DropboxRestoreTestResponse | null>(null)

  const refreshAll = useCallback(async () => {
    try {
      const st = await fetchDropboxStatus()
      setStatus(st)
      if (st.connected) {
        const list = await listDropboxBackups()
        setBackups(list)
      } else {
        setBackups([])
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được trạng thái Dropbox.')
    }
  }, [])

  useEffect(() => {
    void refreshAll()
  }, [refreshAll])

  useEffect(() => {
    const expectedOrigin = getApiOrigin()
    const onMessage = (event: MessageEvent) => {
      if (event.origin !== expectedOrigin) return
      if (event.data && typeof event.data === 'object' && event.data.type === 'ssb-dropbox-connected') {
        setPendingState(null)
        setNotice('Đã kết nối tài khoản Dropbox thành công.')
        void refreshAll()
      }
    }
    window.addEventListener('message', onMessage)
    return () => window.removeEventListener('message', onMessage)
  }, [refreshAll])

  async function handleConnect() {
    setBusy('connect')
    setError(null)
    setNotice(null)
    try {
      const auth = await fetchDropboxAuthUrl()
      setPendingState(auth.state)
      window.open(auth.auth_url, 'ssb-dropbox-oauth', 'width=640,height=720,noopener')
      setNotice('Đã mở trang đăng nhập chính thức của Dropbox. Sau khi cấp quyền, bấm làm mới hoặc dán mã nếu cần.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tạo được liên kết đăng nhập Dropbox.')
    } finally {
      setBusy(null)
    }
  }

  async function handleManualExchange(e: FormEvent) {
    e.preventDefault()
    if (!pendingState || !manualCode.trim()) return
    setBusy('exchange')
    setError(null)
    try {
      const st = await exchangeDropboxCode(manualCode.trim(), pendingState)
      setStatus(st)
      setPendingState(null)
      setManualCode('')
      setNotice('Đã kết nối Dropbox thành công.')
      const list = await listDropboxBackups()
      setBackups(list)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không xác thực được mã Dropbox.')
    } finally {
      setBusy(null)
    }
  }

  async function handleBackupNow() {
    setBusy('backup')
    setError(null)
    setNotice(null)
    try {
      const res = await runDropboxBackup()
      setNotice(`Đã sao lưu thành công lên Dropbox (${res.dropbox_path}, ${formatBytes(res.size_bytes)}).`)
      await refreshAll()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sao lưu lên Dropbox thất bại.')
      await refreshAll()
    } finally {
      setBusy(null)
    }
  }

  async function handleDisconnect() {
    setBusy('disconnect')
    setError(null)
    setNotice(null)
    try {
      const st = await disconnectDropbox()
      setStatus(st)
      setBackups([])
      setRestoreResult(null)
      setNotice('Đã ngắt kết nối Dropbox khỏi máy nhà.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không ngắt kết nối được Dropbox.')
    } finally {
      setBusy(null)
    }
  }

  async function handleScheduleChange(minutes: number) {
    setBusy('schedule')
    setError(null)
    try {
      const st = await updateDropboxSchedule(minutes)
      setStatus(st)
      setNotice(minutes > 0 ? `Đã bật sao lưu tự động mỗi ${minutes} phút.` : 'Đã tắt lịch sao lưu tự động.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không cập nhật được lịch sao lưu.')
    } finally {
      setBusy(null)
    }
  }

  async function handleRestoreTest(dropboxPath: string) {
    setBusy('restore')
    setError(null)
    setNotice(null)
    try {
      const res = await restoreDropboxTest(dropboxPath)
      setRestoreResult(res)
      setNotice('Đã khôi phục bản sao vào thư mục thử nghiệm riêng (kho đang chạy vẫn giữ nguyên).')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Khôi phục thử nghiệm thất bại.')
    } finally {
      setBusy(null)
    }
  }

  return (
    <section className="panel-card" aria-label="Sao lưu Dropbox">
      <div className="section-header" style={{ marginBottom: '0.5rem' }}>
        <div>
          <h2>Sao lưu &amp; Đồng bộ Dropbox</h2>
          <p className="panel-desc" style={{ margin: '0.2rem 0 0' }}>
            Tải bản sao kho truyện và dữ kiện lên thư mục riêng ({status?.app_folder ?? '/SmartStoryBible'}) trên Dropbox của tác giả. Khóa truy cập chỉ lưu trên máy nhà, không đưa lên Git.
          </p>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}
      {notice && <div className="success-banner">{notice}</div>}

      {!status ? (
        <p className="muted-text">Đang kiểm tra kết nối Dropbox...</p>
      ) : !status.configured ? (
        <p className="muted-text">
          Máy nhà chưa điền biến môi trường <code>DROPBOX_APP_KEY</code> trong tệp <code>.env</code> cục bộ nên chưa thể kết nối Dropbox.
        </p>
      ) : !status.connected ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.6rem', alignItems: 'center' }}>
            <button type="button" className="primary-button" onClick={() => void handleConnect()} disabled={busy !== null}>
              {busy === 'connect' ? 'Đang mở Dropbox...' : 'Kết nối tài khoản Dropbox'}
            </button>
            <button type="button" className="secondary-btn" onClick={() => void refreshAll()} disabled={busy !== null}>
              Làm mới trạng thái
            </button>
          </div>
          {pendingState && (
            <form onSubmit={handleManualExchange} style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center' }}>
              <input
                type="text"
                className="network-search-input"
                placeholder="Dán mã xác nhận Dropbox nếu cửa sổ tự động chưa đóng..."
                value={manualCode}
                onChange={(e) => setManualCode(e.target.value)}
              />
              <button type="submit" className="secondary-btn" disabled={busy !== null || !manualCode.trim()}>
                Xác nhận mã
              </button>
            </form>
          )}
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: '0.75rem', alignItems: 'center' }}>
            <div>
              <strong>Đã kết nối:</strong> {status.account_name || 'Tài khoản Dropbox'}{' '}
              {status.account_email && <span className="muted-text">({status.account_email})</span>}
              <div className="muted-text" style={{ fontSize: '0.88rem', marginTop: '0.2rem' }}>
                Lần sao lưu gần nhất:{' '}
                {status.last_backup_at
                  ? `${new Date(status.last_backup_at).toLocaleString('vi-VN')} — ${status.last_backup_status === 'success' ? 'Thành công' : 'Có lỗi'}`
                  : 'Chưa có bản sao nào'}
                {status.last_backup_file ? ` (${status.last_backup_file})` : ''}
              </div>
              {status.last_error && (
                <div className="muted-text" style={{ color: '#dc2626', fontSize: '0.85rem' }}>
                  Lỗi gần nhất: {status.last_error}
                </div>
              )}
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center' }}>
              <button type="button" className="primary-button" onClick={() => void handleBackupNow()} disabled={busy !== null}>
                {busy === 'backup' ? 'Đang sao lưu...' : 'Sao lưu lên Dropbox ngay'}
              </button>
              <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.9rem' }}>
                <span>Tự động:</span>
                <select
                  aria-label="Lịch sao lưu Dropbox tự động"
                  value={status.auto_interval_minutes}
                  onChange={(e) => void handleScheduleChange(Number(e.target.value))}
                  disabled={busy !== null}
                >
                  <option value={0}>Tắt</option>
                  <option value={60}>Mỗi 1 giờ</option>
                  <option value={360}>Mỗi 6 giờ</option>
                  <option value={1440}>Mỗi ngày</option>
                </select>
              </label>
              <button type="button" className="secondary-btn" onClick={() => void handleDisconnect()} disabled={busy !== null}>
                Ngắt kết nối
              </button>
            </div>
          </div>

          {backups.length > 0 && (
            <div>
              <h3 style={{ margin: '0 0 0.45rem', fontSize: '0.98rem' }}>
                Bản sao trên Dropbox ({backups.length})
              </h3>
              <ul className="network-edge-quicklist" style={{ marginTop: 0 }}>
                {backups.slice(0, 8).map((item) => (
                  <li key={item.path} className="network-step-item" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                    <div>
                      <strong>{item.name}</strong>{' '}
                      <span className="muted-text">({formatBytes(item.size_bytes)})</span>
                    </div>
                    <button
                      type="button"
                      className="secondary-btn"
                      onClick={() => void handleRestoreTest(item.path)}
                      disabled={busy !== null}
                    >
                      {busy === 'restore' ? 'Đang khôi phục...' : 'Khôi phục thử'}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {restoreResult && (
            <div className="unknown-zone">
              <strong>Thư mục khôi phục thử nghiệm:</strong> <code>{restoreResult.restored_dir}</code>
              {restoreResult.facts_files.length > 0 && (
                <div className="muted-text" style={{ marginTop: '0.25rem' }}>
                  Tệp dữ kiện đã giải nén: {restoreResult.facts_files.join(', ')}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
