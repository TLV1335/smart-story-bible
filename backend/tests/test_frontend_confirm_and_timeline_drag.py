"""Regression checks for in-app confirmations and transform-based Timeline dragging."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
FRONTEND_SRC = ROOT / "frontend" / "src"


def _read(relative: str) -> str:
    return (FRONTEND_SRC / relative).read_text(encoding="utf-8")


def test_frontend_never_uses_native_browser_confirm_or_alert() -> None:
    offenders: list[str] = []
    pattern = re.compile(r"\bwindow\.(?:confirm|alert)\s*\(|(?<![\w.])(?:confirm|alert)\s*\(")
    for path in FRONTEND_SRC.rglob("*.tsx"):
        if pattern.search(path.read_text(encoding="utf-8")):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []


def test_fact_import_uses_clear_in_app_confirmation() -> None:
    app = _read("App.tsx")
    dialog = _read("components/AppConfirmDialog.tsx")
    assert "pendingImportConfirm" in app
    assert "Xác nhận nạp dữ kiện" in app
    assert "performFactsImport" in app
    assert "cancelLabel = 'Hủy'" in dialog
    assert "aria-labelledby" in dialog
    assert "showModal()" in dialog


def test_timeline_location_drag_uses_raf_transform_without_react_state_per_move() -> None:
    timeline = _read("components/Timeline2DView.tsx")
    css = _read("App.css")
    assert "draggingLocPos" not in timeline
    assert "setDraggingLocPos" not in timeline
    assert "requestAnimationFrame(() => paintLocationDragFrame())" in timeline
    assert "d.element.style.transform" in timeline
    assert "translate3d(${localDx}px, ${localDy}px, 0)" in timeline
    assert "onPointerCancel={handleLocationPointerCancel}" in timeline
    assert "onPointerCancel={finishStagePointer}" in timeline
    assert ".map-location-zone.dragging-loc" in css
    assert "will-change: transform" in css
