"""공통 위젯: 문항 화면, 스타일."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy,
                               QVBoxLayout, QWidget)

from ..pages import ZOOM

CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩"
UI_FONTS = ["Malgun Gothic", "Apple SD Gothic Neo", "AppleGothic"]  # Windows / 맥 한글 글꼴
BASE_SCALE = 1.9  # 문항 이미지 기본 크기: PDF 원래 크기의 약 1.4배 (화면 너비가 허락하는 한)

ACCENT = "#2f6fed"
OK = "#1e9e5a"
BAD = "#d64545"

STYLE = f"""
* {{ font-family: "Malgun Gothic", "맑은 고딕", "Apple SD Gothic Neo", "AppleGothic", sans-serif; }}
QWidget {{ background: #ffffff; color: #1d1d1f; font-size: 14px; }}
QPushButton {{ background: #ffffff; border: 1px solid #d9dce2; border-radius: 8px; padding: 7px 14px; }}
QPushButton:hover {{ background: #f3f5f8; border-color: #c4c8d0; }}
QPushButton:pressed {{ background: #e9ecf1; }}
QPushButton:disabled {{ color: #a8acb3; background: #fafafb; border-color: #e6e8ec; }}
QPushButton#primary {{ background: {ACCENT}; color: white; border: none; font-weight: bold; }}
QPushButton#primary:hover {{ background: #2560d6; }}
QPushButton#primary:disabled {{ background: #a9c1f5; }}
QPushButton#danger {{ color: {BAD}; }}
QPushButton#danger:hover {{ background: #fdf0f0; border-color: #f0c4c4; }}
QLineEdit, QPlainTextEdit, QSpinBox, QComboBox {{ border: 1px solid #cfd2d8; border-radius: 6px; padding: 4px 6px; }}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QListWidget, QTableWidget {{ border: 1px solid #e4e6eb; border-radius: 10px; outline: 0; }}
QListWidget::item {{ padding: 6px; }}
QListWidget::item:selected, QTableWidget::item:selected {{ background: #e8effd; color: #1d1d1f; }}
QTableWidget {{ gridline-color: #f0f1f4; alternate-background-color: #fafbfc; }}
QHeaderView::section {{ background: #f6f7f9; color: #555a62; border: none; border-bottom: 1px solid #e4e6eb;
                        padding: 7px; font-weight: bold; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #d3d6dc; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #b9bdc5; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #d3d6dc; border-radius: 3px; min-width: 30px; }}
QLabel#section {{ color: #8a8f98; font-size: 12px; font-weight: bold; }}
QTabBar::tab {{ padding: 8px 16px; }}
QTabBar::tab:selected {{ color: {ACCENT}; font-weight: bold; }}
QScrollArea {{ border: none; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 2px solid #9aa0a6; border-radius: 4px; background: white; }}
QCheckBox::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: none; }}
QRadioButton {{ spacing: 8px; }}
QRadioButton::indicator {{ width: 16px; height: 16px; border: 2px solid #9aa0a6; border-radius: 10px; background: white; }}
QRadioButton::indicator:hover {{ border-color: {ACCENT}; }}
QRadioButton::indicator:checked {{ border-color: {ACCENT};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
                                stop:0 {ACCENT}, stop:0.55 {ACCENT}, stop:0.65 white, stop:1 white); }}
QLabel#muted {{ color: #6b6f76; }}
QLabel#title {{ font-size: 24px; font-weight: 800; }}
QFrame#card {{ background: #ffffff; border: 1px solid #e4e6eb; border-radius: 12px; }}
QFrame#card QLabel {{ background: transparent; }}
"""


def circled(n: int) -> str:
    return CIRCLED[n - 1] if 1 <= n <= len(CIRCLED) else str(n)


class SectionBar(QWidget):
    """영역(수리/추리/지각) 선택 버튼 줄. 화면 너비를 꽉 채우고 영역마다 진행 상황을 보여준다."""
    changed = Signal(int)

    def __init__(self, names: list[str]):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.buttons: list[QPushButton] = []
        self.names = list(names)
        self._status = [""] * len(names)
        self._done = [False] * len(names)
        for i, name in enumerate(names):
            b = QPushButton()
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(54)
            b.setMinimumWidth(90)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.clicked.connect(lambda _=False, i=i: self.set_current(i, emit=True))
            lay.addWidget(b)
            self.buttons.append(b)
        self.current = 0
        self.set_current(0)

    def set_current(self, i: int, emit: bool = False):
        if not 0 <= i < len(self.buttons):
            return
        changed = i != self.current
        self.current = i
        self._paint()
        if emit and changed:
            self.changed.emit(i)

    def set_status(self, i: int, text: str, done: bool = False):
        self._status[i], self._done[i] = text, done
        self._paint()

    def _paint(self):
        for i, b in enumerate(self.buttons):
            cur = i == self.current
            mark = " ✓" if self._done[i] else ""
            b.setText(f"{self.names[i]}{mark}\n{self._status[i]}" if self._status[i] else f"{self.names[i]}{mark}")
            b.setChecked(cur)
            if cur:
                style = f"background:{ACCENT}; color:white; border:2px solid {ACCENT};"
            elif self._done[i]:
                style = f"background:#eef8f2; color:{OK}; border:2px solid #bfe3cd;"
            else:
                style = "background:white; color:#1d1d1f; border:2px solid #d9dbe0;"
            b.setStyleSheet(f"QPushButton {{ {style} border-radius:10px; font-size:15px; font-weight:bold;"
                            f" padding:4px 8px; }} QPushButton:hover {{ border-color:{ACCENT}; }}")


class ClickableFrame(QFrame):
    clicked = Signal()

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class ChoiceRow(ClickableFrame):
    """'① 선지 내용' 한 줄."""

    def __init__(self, number: int, text: str, font_px: int = 15):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 9, 10, 9)
        lay.setSpacing(14)
        self.badge = QLabel(str(number))
        self.badge.setFixedSize(26, 26)
        self.badge.setAlignment(Qt.AlignCenter)
        self.label = QLabel(text)
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.NoTextInteraction)
        self.label.setStyleSheet(f"font-size: {font_px}px; background: transparent;")
        lay.addWidget(self.badge, 0, Qt.AlignTop)
        lay.addWidget(self.label, 1)
        self.set_state("normal")

    def set_state(self, state: str) -> None:
        color = {"normal": "#1d1d1f", "selected": ACCENT, "correct": OK, "wrong": BAD}[state]
        filled = state != "normal"
        self.badge.setStyleSheet(
            f"border: 1.5px solid {color}; border-radius: 13px; font-weight: bold;"
            f"color: {'white' if filled else color}; background: {color if filled else 'transparent'};")
        bg = {"normal": "transparent", "selected": "#eef3fe", "correct": "#e9f7ef", "wrong": "#fdeeee"}[state]
        self.setStyleSheet(f"ChoiceRow {{ background: {bg}; border-radius: 8px; }}")


PANE_STYLE = ("QFrame#paneCard { background:white; border:1px solid #cfd4dc; border-radius:10px; }"
              " QFrame#paneCard QLabel { background: transparent; }")
SINGLE_SCALE = BASE_SCALE * 1.15  # 보기 없는 문항은 화면을 혼자 쓰니 조금 더 크게


def _scale_into(pixmap: QPixmap, label: QLabel, avail: int, scale: float, zoom: float, dpr: float) -> int:
    # 100%일 때는 창 너비에 맞춰 크게 보여주되(반응형), 작은 문항이 지나치게 커지지 않도록 원본의 scale 배까지만.
    # 확대하면 그 크기에서 다시 zoom 배 -> 창보다 넓어지면 가로 스크롤로 본다.
    natural = int(pixmap.width() / ZOOM * scale)
    width = max(50, int(min(avail, natural) * zoom))
    scaled = pixmap.scaledToWidth(int(width * dpr), Qt.SmoothTransformation)
    scaled.setDevicePixelRatio(dpr)
    label.setPixmap(scaled)
    label.setFixedSize(int(scaled.width() / dpr), int(scaled.height() / dpr))
    return int(scaled.width() / dpr)


ZOOM_MIN, ZOOM_MAX = 0.6, 2.5


class _Pane(QScrollArea):
    """보기/문제 창 하나. 창마다 확대 배율이 따로 있고, 확대해서 창보다 넓어지면 가로 스크롤이 생긴다."""
    zoom_changed = Signal(float)

    def __init__(self):
        super().__init__()
        self.zoom = 1.0
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.body = QWidget()
        self.lay = QVBoxLayout(self.body)
        self.lay.setContentsMargins(24, 18, 24, 24)
        self.lay.setSpacing(14)
        self.setWidget(self.body)
        self.images: list[tuple[QPixmap, QLabel, float]] = []

    def clear(self) -> None:
        while self.lay.count():
            w = self.lay.takeAt(0).widget()
            if w:
                # 즉시 숨기고 삭제는 이벤트가 끝난 뒤에 (클릭 처리 중인 위젯을 바로 지우면 프로그램이 죽는다)
                w.hide()
                w.deleteLater()
        self.images = []

    def add_image(self, pix: QPixmap, scale: float) -> None:
        label = QLabel()
        label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.lay.addWidget(label, 0, Qt.AlignLeft)
        self.images.append((pix, label, scale))

    def add(self, w: QWidget) -> None:
        """글자 위젯: 가로 스크롤이 생겨도 글은 보이는 창 너비 안에서 줄바꿈한다."""
        self.lay.addWidget(w, 0, Qt.AlignLeft)

    def set_zoom(self, z: float) -> None:
        z = round(max(ZOOM_MIN, min(ZOOM_MAX, z)), 2)
        if z != self.zoom:
            self.zoom = z
            self.zoom_changed.emit(z)

    def fit(self) -> None:
        vw = self.viewport().width()
        avail = max(150, vw - 50)
        image_labels = set()
        widest = 0
        for pix, label, scale in self.images:
            widest = max(widest, _scale_into(pix, label, avail, scale, self.zoom, self.devicePixelRatioF()))
            image_labels.add(label)
        text_w = max(150, vw - 48)
        for i in range(self.lay.count()):
            w = self.lay.itemAt(i).widget()
            if w is None:
                continue
            if w not in image_labels:
                w.setFixedWidth(text_w)
            # 새로 넣은 위젯은 Qt 가 다음 이벤트 때 표시해서, 그 전에는 높이가 0으로 계산돼 겹쳐 그려진다 -> 바로 표시하고 맞춘다
            if not w.isVisible():
                w.show()
        self.lay.activate()
        bw = max(vw, widest + 48)
        self.body.setMinimumWidth(bw if bw > vw else 0)
        h = max(self.viewport().height(), self.body.minimumSizeHint().height())
        self.body.resize(bw, h)

    def wheelEvent(self, event):  # noqa: N802
        if event.modifiers() & Qt.ControlModifier:  # Ctrl+휠: 이 창만 확대/축소
            self.set_zoom(self.zoom + (0.1 if event.angleDelta().y() > 0 else -0.1))
            return
        if event.modifiers() & Qt.ShiftModifier:  # Shift+휠: 가로 스크롤
            bar = self.horizontalScrollBar()
            bar.setValue(bar.value() - event.angleDelta().y())
            return
        super().wheelEvent(event)

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self.fit()


def _zoom_box(pane: _Pane) -> QWidget:
    """창 머리줄 오른쪽의 [− 100% +] 확대 조절 (그 창에만 적용)."""
    box = QWidget()
    bl = QHBoxLayout(box)
    bl.setContentsMargins(0, 0, 0, 0)
    bl.setSpacing(4)
    label = QLabel()
    label.setFixedWidth(42)
    label.setAlignment(Qt.AlignCenter)
    label.setStyleSheet("color:#555; font-size:13px;")
    for text, d in (("−", -0.1), ("+", 0.1)):
        b = QPushButton(text)
        b.setFixedSize(26, 24)
        b.setStyleSheet("padding:0; font-size:15px; border-radius:6px;")
        b.setToolTip("이 창 확대/축소 (창 위에서 Ctrl+휠, 가로 이동은 Shift+휠)")
        b.setFocusPolicy(Qt.NoFocus)
        b.clicked.connect(lambda _=False, d=d: pane.set_zoom(pane.zoom + d))
        bl.addWidget(b)
        if d < 0:
            bl.addWidget(label)
    sync = lambda z: label.setText(f"{round(z * 100)}%")  # noqa: E731
    pane.zoom_changed.connect(sync)
    sync(pane.zoom)
    box.sync = sync
    return box


class QuestionView(QWidget):
    """문항 화면. 보기(공통 자료)가 있으면 [보기 | 문제] 두 창, 없으면 문제 한 창.
    보기 창과 문제 창은 확대 배율이 따로다. 선지는 보여주기만 하고, 답 고르기는 오른쪽 답안지에서만 한다."""
    zoom_changed = Signal(str, float)  # ("passage" | "main", 배율)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._passage_key = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 4)
        lay.setSpacing(14)
        self.passage_card, self.passage, self.passage_cap, self._passage_zoom = self._card()
        self.main_card, self.main, main_cap, self._main_zoom = self._card()
        main_cap.setText("<span style='font-weight:bold'>문제</span>")
        lay.addWidget(self.passage_card, 1)
        lay.addWidget(self.main_card, 1)
        self.passage_card.hide()
        self.passage.zoom_changed.connect(self._passage_zoomed)
        self.main.zoom_changed.connect(self._main_zoomed)

    def _card(self):
        card = QFrame()
        card.setObjectName("paneCard")
        card.setStyleSheet(PANE_STYLE)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(3, 3, 3, 3)
        cl.setSpacing(0)
        pane = _Pane()
        head = QFrame()
        head.setObjectName("paneHead")
        head.setStyleSheet("QFrame#paneHead { border: none; border-bottom: 1px solid #e3e6eb; }")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(18, 5, 10, 5)
        cap = QLabel()
        cap.setStyleSheet("font-size: 15px;")
        hl.addWidget(cap, 1)
        zoom = _zoom_box(pane)
        hl.addWidget(zoom)
        cl.addWidget(head)
        cl.addWidget(pane, 1)
        return card, pane, cap, zoom

    def set_zooms(self, passage: float, main: float) -> None:
        """저장해 둔 창별 배율로 시작 (신호 없이)."""
        for pane, box, z in ((self.passage, self._passage_zoom, passage), (self.main, self._main_zoom, main)):
            pane.zoom = round(max(ZOOM_MIN, min(ZOOM_MAX, z)), 2)
            box.sync(pane.zoom)

    def _passage_zoomed(self, z: float) -> None:
        self.passage.fit()
        self.zoom_changed.emit("passage", z)

    def _main_zoomed(self, z: float) -> None:
        if getattr(self, "_last", None):
            v, h = self.main.verticalScrollBar().value(), self.main.horizontalScrollBar().value()
            self.show_question(*self._last)  # 글자 크기까지 다시 맞춘다
            self.main.verticalScrollBar().setValue(v)
            self.main.horizontalScrollBar().setValue(h)
        self.zoom_changed.emit("main", z)

    def _set_passage(self, exam_path: Path, section: dict, q: dict) -> None:
        """이 문항이 쓰는 보기를 왼쪽 창에 띄운다. 같은 보기를 이어서 보면 스크롤 위치를 그대로 둔다."""
        pid = q.get("passage")
        psg = next((p for p in section.get("passages", []) if p.get("id") == pid), None) if pid else None
        key = (str(exam_path), section["key"], pid) if psg else None
        if key == self._passage_key:
            return
        self._passage_key = None
        self.passage.clear()
        pix = QPixmap(str(exam_path / (section.get("dir") or section["key"]) / psg["image"])) if psg else None
        if pix is None or pix.isNull():
            self.passage_card.hide()
            return
        nums = sorted(x["number"] for x in section["questions"] if x.get("passage") == pid)
        if len(nums) > 1 and nums == list(range(nums[0], nums[-1] + 1)):
            scope = f"{nums[0]}~{nums[-1]}번 공통"
        else:
            scope = ", ".join(map(str, nums)) + "번 공통"
        self.passage_cap.setText(f"<span style='font-weight:bold; color:#1b6e2f'>보기</span>"
                                 f"<span style='color:#6b6f76'>&nbsp;&nbsp;{scope}</span>")
        self.passage.add_image(pix, BASE_SCALE)
        self.passage.lay.addStretch()
        self.passage_card.show()
        self.passage.fit()
        self.passage.verticalScrollBar().setValue(0)
        self.passage.horizontalScrollBar().setValue(0)
        self._passage_key = key

    def show_question(self, exam_path: Path, section: dict, q: dict, index: int, total: int,
                      selected: int | None = None, show_answer: bool = False, note: str = "") -> None:
        self._last = (exam_path, section, q, index, total, selected, show_answer, note)
        self._set_passage(exam_path, section, q)
        two = self._passage_key is not None
        m = self.main
        m.clear()
        z = self.main.zoom
        head = QLabel(f"<span style='font-size:28px; font-weight:800'>{q['number']}번</span>"
                      f"<span style='font-size:16px; color:#555'>&nbsp;/ {total}</span>"
                      f"<span style='font-size:13px; color:#999'>&nbsp;&nbsp;{section['name']} · {index + 1}번째</span>"
                      + (f"&nbsp;&nbsp;<span style='font-size:13px; color:#a15c00; background:#fdf1e0'>"
                         f"&nbsp;{note}&nbsp;</span>" if note else ""))
        m.add(head)

        if q.get("stem"):
            stem = QLabel(q["stem"])
            stem.setWordWrap(True)
            stem.setStyleSheet(f"font-size: {round(18 * z)}px; font-weight: bold;")
            stem.setTextInteractionFlags(Qt.TextSelectableByMouse)
            m.add(stem)

        text_mode = q.get("choice_mode") == "text" and q.get("choices")
        img_name = q.get("image") if text_mode else (q.get("image_full") or q.get("image"))
        if img_name:
            pix = QPixmap(str(exam_path / (section.get("dir") or section["key"]) / img_name))
            if not pix.isNull():
                m.add_image(pix, BASE_SCALE if two else SINGLE_SCALE)

        answer = q.get("answer")
        if text_mode:  # 글로 입력한 선지는 보여주기만 (고르기는 오른쪽 답안지에서)
            box = QVBoxLayout()
            box.setSpacing(4)
            for i, text in enumerate(q["choices"], start=1):
                row = ChoiceRow(i, text, round(16 * z))
                row.setCursor(Qt.ArrowCursor)
                if show_answer and answer is not None:
                    row.set_state("correct" if i == answer else "wrong" if i == selected else "normal")
                else:
                    row.set_state("selected" if i == selected else "normal")
                box.addWidget(row)
            wrap = QWidget()
            wrap.setLayout(box)
            m.add(wrap)

        if show_answer:
            mine = circled(selected) if selected else "미응답"
            key = circled(answer) if answer else "정답 없음"
            ok = selected is not None and selected == answer
            info = QLabel(f"내 답: <b>{mine}</b> &nbsp;&nbsp; 정답: <b style='color:{OK}'>{key}</b>"
                          + ("" if answer is None else f" &nbsp;&nbsp; <b style='color:{OK if ok else BAD}'>{'정답' if ok else '오답'}</b>"))
            info.setStyleSheet("font-size: 16px; padding-top: 6px;")
            m.add(info)
        m.lay.addStretch()
        m.fit()
        m.verticalScrollBar().setValue(0)
        m.horizontalScrollBar().setValue(0)
