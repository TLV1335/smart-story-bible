import { useEffect, useMemo, useRef, useState, type MouseEvent } from 'react'
import {
  chapterSubtitle,
  fetchChapterTree,
  type ChapterTreeGroup,
  type ChapterTreeResponse,
} from '../api/stories'

interface ChapterTreeSidebarProps {
  storyId: string
  storyTitle: string
  activeChapterId: string | null
  onSelectChapter: (chapterId: string) => void
  onReadChapter?: (chapterId: string) => void
  onOpenChapterLinks?: (chapterId: string) => void
  onCollapsedChange?: (collapsed: boolean) => void
}

interface ChapterContextMenuState {
  chapterId: string
  chapterNumber: number
  title: string
  x: number
  y: number
}

const PAGE_STEP = 50

export function ChapterTreeSidebar({
  storyId,
  storyTitle,
  activeChapterId,
  onSelectChapter,
  onReadChapter,
  onOpenChapterLinks,
  onCollapsedChange,
}: Readonly<ChapterTreeSidebarProps>) {
  const [tree, setTree] = useState<ChapterTreeResponse | null>(null)
  const [search, setSearch] = useState('')
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [expandedArcs, setExpandedArcs] = useState<Record<string, boolean>>({})
  const [limits, setLimits] = useState<Record<string, number>>({})
  const [contextMenu, setContextMenu] = useState<ChapterContextMenuState | null>(null)
  const activeItemRef = useRef<HTMLButtonElement | null>(null)
  const contextMenuRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (!storyId) return
    let alive = true
    void fetchChapterTree(storyId)
      .then((res) => {
        if (!alive) return
        setTree(res)
      })
      .catch(() => {
        if (alive) setTree(null)
      })
    return () => {
      alive = false
    }
  }, [storyId])

  useEffect(() => {
    if (!contextMenu) return
    const handleOutside = (ev: globalThis.MouseEvent) => {
      if (contextMenuRef.current && !contextMenuRef.current.contains(ev.target as Node)) {
        setContextMenu(null)
      }
    }
    const handleEscape = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') {
        setContextMenu(null)
      }
    }
    const closeMenu = () => setContextMenu(null)
    window.addEventListener('mousedown', handleOutside)
    window.addEventListener('keydown', handleEscape)
    window.addEventListener('resize', closeMenu)
    window.addEventListener('scroll', closeMenu, true)
    return () => {
      window.removeEventListener('mousedown', handleOutside)
      window.removeEventListener('keydown', handleEscape)
      window.removeEventListener('resize', closeMenu)
      window.removeEventListener('scroll', closeMenu, true)
    }
  }, [contextMenu])

  const filteredGroups = useMemo(() => {
    if (!tree) return []
    const needle = search.trim().toLowerCase()
    if (!needle) return tree.groups
    return tree.groups
      .map((g) => ({
        ...g,
        chapters: g.chapters.filter(
          (ch) => ch.title.toLowerCase().includes(needle) || String(ch.number).includes(needle),
        ),
      }))
      .filter((g) => g.chapters.length > 0)
  }, [tree, search])

  // Tự mở hồi chứa chương đang xem hoặc hồi hiện tại
  useEffect(() => {
    if (!tree) return
    setExpandedArcs((prev) => {
      const next = { ...prev }
      for (const g of tree.groups) {
        const key = g.arc_id ?? '__unassigned__'
        const hasActive = Boolean(activeChapterId && g.chapters.some((c) => c.id === activeChapterId))
        if (hasActive || g.is_current || search.trim().length > 0) {
          next[key] = true
        } else if (next[key] === undefined) {
          next[key] = tree.groups.length <= 2
        }
      }
      return next
    })
  }, [tree, activeChapterId, search])

  // Cuộn tới chương đang xem trong cây
  useEffect(() => {
    if (activeItemRef.current && typeof activeItemRef.current.scrollIntoView === 'function') {
      activeItemRef.current.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
    }
  }, [activeChapterId, tree])

  const totalCount = useMemo(() => tree?.total_chapters ?? 0, [tree])

  function toggleGroup(group: ChapterTreeGroup) {
    const key = group.arc_id ?? '__unassigned__'
    setExpandedArcs((prev) => ({ ...prev, [key]: !prev[key] }))
  }

  function openChapterContextMenu(
    e: MouseEvent<HTMLButtonElement>,
    ch: { id: string; number: number; title: string },
  ) {
    e.preventDefault()
    e.stopPropagation()
    const menuWidth = 230
    const menuHeight = 160
    const maxX = Math.max(8, window.innerWidth - menuWidth - 8)
    const maxY = Math.max(8, window.innerHeight - menuHeight - 8)
    setContextMenu({
      chapterId: ch.id,
      chapterNumber: ch.number,
      title: chapterSubtitle(ch.number, ch.title),
      x: Math.min(Math.max(8, e.clientX), maxX),
      y: Math.min(Math.max(8, e.clientY), maxY),
    })
  }

  return (
    <>
      <button
        type="button"
        className="mobile-tree-toggle secondary-button"
        onClick={() => setMobileOpen((v) => !v)}
      >
        {mobileOpen ? 'Đóng mục lục' : `Mục lục chương (${totalCount})`}
      </button>

      <aside
        className={`chapter-tree-sidebar${collapsed ? ' collapsed' : ''}${mobileOpen ? ' mobile-open' : ''}`}
        aria-label="Cây chương theo hồi"
      >
        <div className="tree-header">
          {!collapsed && (
            <div className="tree-title-wrap">
              <strong className="tree-story-title">{storyTitle || 'Truyện đang chọn'}</strong>
              <span className="tree-count-sub">{totalCount} chương</span>
            </div>
          )}
          <button
            type="button"
            className="secondary-button"
            onClick={() => {
              setCollapsed((prev) => {
                const next = !prev
                onCollapsedChange?.(next)
                return next
              })
            }}
            title={collapsed ? 'Mở cây chương' : 'Thu gọn cây chương'}
            aria-label={collapsed ? 'Mở cây chương' : 'Thu gọn cây chương'}
          >
            {collapsed ? '»' : 'Thu gọn'}
          </button>
        </div>

        {!collapsed && (
          <>
            <input
              type="search"
              className="tree-search"
              placeholder="Tìm số hoặc tên chương..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />

            <div className="tree-groups">
              {filteredGroups.length === 0 ? (
                <p className="muted-text">Chưa có chương phù hợp.</p>
              ) : (
                filteredGroups.map((group) => {
                  const key = group.arc_id ?? '__unassigned__'
                  const isOpen = Boolean(expandedArcs[key])
                  const limit = limits[key] ?? PAGE_STEP
                  const visible = group.chapters.slice(0, limit)
                  const rangeLabel =
                    group.start_chapter !== null && group.end_chapter !== null
                      ? `Ch.${group.start_chapter}–${group.end_chapter}`
                      : ''
                  return (
                    <div key={key} className="tree-group">
                      <button
                        type="button"
                        className="tree-group-btn"
                        onClick={() => toggleGroup(group)}
                        aria-expanded={isOpen}
                      >
                        <span>
                          {isOpen ? '▾' : '▸'} {group.name}
                        </span>
                        <span className="tree-group-meta">
                          {rangeLabel ? `${rangeLabel} · ` : ''}
                          {group.chapters.length}
                        </span>
                      </button>

                      {isOpen && (
                        <div className="tree-chapter-list">
                          {visible.map((ch) => {
                            const isActive = ch.id === activeChapterId
                            return (
                              <button
                                key={ch.id}
                                ref={isActive ? activeItemRef : undefined}
                                type="button"
                                className={isActive ? 'tree-chapter-btn active' : 'tree-chapter-btn'}
                                title="Bấm để xem dữ kiện chương · Chuột phải để đọc toàn văn"
                                onClick={() => {
                                  setContextMenu(null)
                                  onSelectChapter(ch.id)
                                  setMobileOpen(false)
                                }}
                                onContextMenu={(e) => openChapterContextMenu(e, ch)}
                              >
                                <span className="tree-chapter-title">
                                  Ch.{ch.number}: {chapterSubtitle(ch.number, ch.title)}
                                </span>
                                <span className="tree-chapter-badges">
                                  {ch.status === 'done' && <span className="tree-badge ok">Đã xử lý</span>}
                                  {ch.pending_clue_count > 0 && (
                                    <span className="tree-badge clue">{ch.pending_clue_count} manh mối</span>
                                  )}
                                  {ch.alert_count > 0 && (
                                    <span className="tree-badge alert">{ch.alert_count} cảnh báo</span>
                                  )}
                                </span>
                              </button>
                            )
                          })}
                          {group.chapters.length > visible.length && (
                            <button
                              type="button"
                              className="secondary-button tree-load-more"
                              onClick={() =>
                                setLimits((prev) => ({ ...prev, [key]: limit + PAGE_STEP }))
                              }
                            >
                              Xem thêm ({group.chapters.length - visible.length} chương)
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  )
                })
              )}
            </div>
          </>
        )}
      </aside>

      {contextMenu && (
        <div
          ref={contextMenuRef}
          role="menu"
          aria-label={`Tùy chọn Chương ${contextMenu.chapterNumber}`}
          className="chapter-context-menu"
          style={{ left: `${contextMenu.x}px`, top: `${contextMenu.y}px` }}
        >
          <div className="chapter-context-head">
            Ch.{contextMenu.chapterNumber}: {contextMenu.title}
          </div>
          <button
            type="button"
            role="menuitem"
            className="chapter-context-item"
            onClick={() => {
              const cid = contextMenu.chapterId
              setContextMenu(null)
              setMobileOpen(false)
              if (onReadChapter) {
                onReadChapter(cid)
              } else {
                onSelectChapter(cid)
              }
            }}
          >
            Đọc toàn văn chương
          </button>
          <button
            type="button"
            role="menuitem"
            className="chapter-context-item"
            onClick={() => {
              const cid = contextMenu.chapterId
              setContextMenu(null)
              setMobileOpen(false)
              onSelectChapter(cid)
            }}
          >
            Xem dữ kiện chương
          </button>
          <button
            type="button"
            role="menuitem"
            className="chapter-context-item"
            onClick={() => {
              const cid = contextMenu.chapterId
              setContextMenu(null)
              setMobileOpen(false)
              if (onOpenChapterLinks) {
                onOpenChapterLinks(cid)
              } else {
                onSelectChapter(cid)
              }
            }}
          >
            Xem liên kết nhiều chương
          </button>
        </div>
      )}
    </>
  )
}
