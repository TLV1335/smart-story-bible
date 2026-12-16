import type { ReactNode } from 'react'

export type WorkspaceTab =
  | 'overview'
  | 'characters'
  | 'clues'
  | 'search'
  | 'timeline'
  | 'worldbuilding'
  | 'settings'

interface RailItem {
  id: WorkspaceTab
  shortLabel: string
  fullLabel: string
  icon: ReactNode
}

interface WorkspaceRailProps {
  activeTab: WorkspaceTab
  onSelectTab: (tab: WorkspaceTab) => void
  pendingReviewCount?: number
}

const MAIN_RAIL_ITEMS: RailItem[] = [
  {
    id: 'overview',
    shortLabel: 'Tổng quan',
    fullLabel: 'Tổng quan & Quản lý',
    icon: (
      <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <rect x="3" y="3" width="7" height="8" rx="2" />
        <rect x="14" y="3" width="7" height="5" rx="2" />
        <rect x="14" y="12" width="7" height="9" rx="2" />
        <rect x="3" y="15" width="7" height="6" rx="2" />
      </svg>
    ),
  },
  {
    id: 'characters',
    shortLabel: 'Nhân vật',
    fullLabel: 'Nhân vật & Quan hệ',
    icon: (
      <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <circle cx="9" cy="8" r="3.5" />
        <path d="M3 19c0-3 2.7-5 6-5s6 2 6 5" />
        <circle cx="17" cy="9" r="2.5" />
        <path d="M16.5 14.5c2.4.4 4.5 2 4.5 4.5" />
      </svg>
    ),
  },
  {
    id: 'clues',
    shortLabel: 'Manh mối',
    fullLabel: 'Manh mối & Dữ kiện',
    icon: (
      <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M12 3l1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9L12 3z" />
        <path d="M5 19h14" />
      </svg>
    ),
  },
  {
    id: 'search',
    shortLabel: 'Tìm kiếm',
    fullLabel: 'Tìm kiếm & Hỏi đáp',
    icon: (
      <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <circle cx="11" cy="11" r="6.5" />
        <path d="M16 16l4.5 4.5" />
      </svg>
    ),
  },
  {
    id: 'timeline',
    shortLabel: 'Thời gian',
    fullLabel: 'Dòng thời gian',
    icon: (
      <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <circle cx="12" cy="12" r="8.5" />
        <path d="M12 7.5V12l3 2" />
      </svg>
    ),
  },
  {
    id: 'worldbuilding',
    shortLabel: 'Sổ tay',
    fullLabel: 'Sổ tay mở rộng',
    icon: (
      <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M5 4.5A2.5 2.5 0 0 1 7.5 2H19v19H7.5A2.5 2.5 0 0 1 5 18.5v-14z" />
        <path d="M5 18.5A2.5 2.5 0 0 1 7.5 16H19" />
      </svg>
    ),
  },
]

const SETTINGS_ITEM: RailItem = {
  id: 'settings',
  shortLabel: 'Cài đặt',
  fullLabel: 'Cài đặt hệ thống',
  icon: (
    <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.08a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.08a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
    </svg>
  ),
}

export function WorkspaceRail({
  activeTab,
  onSelectTab,
  pendingReviewCount = 0,
}: Readonly<WorkspaceRailProps>) {
  return (
    <nav className="workspace-rail" aria-label="Thanh chức năng chính">
      <div className="workspace-rail-group" role="tablist" aria-label="Chuyển trang chức năng">
        {MAIN_RAIL_ITEMS.map((item) => {
          const isActive = activeTab === item.id
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              aria-label={item.fullLabel}
              title={item.fullLabel}
              className={isActive ? 'rail-item-btn active' : 'rail-item-btn'}
              onClick={() => onSelectTab(item.id)}
            >
              <span className="rail-item-icon">
                {item.icon}
                {item.id === 'clues' && pendingReviewCount > 0 && (
                  <span className="rail-dot" aria-hidden="true" />
                )}
              </span>
              <span className="rail-item-label">{item.shortLabel}</span>
            </button>
          )
        })}
      </div>

      <div className="workspace-rail-footer">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === SETTINGS_ITEM.id}
          aria-label={SETTINGS_ITEM.fullLabel}
          title={SETTINGS_ITEM.fullLabel}
          className={activeTab === SETTINGS_ITEM.id ? 'rail-item-btn active' : 'rail-item-btn'}
          onClick={() => onSelectTab(SETTINGS_ITEM.id)}
        >
          <span className="rail-item-icon">{SETTINGS_ITEM.icon}</span>
          <span className="rail-item-label">{SETTINGS_ITEM.shortLabel}</span>
        </button>
      </div>
    </nav>
  )
}
