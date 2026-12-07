"""응시 화면 (타이머, OMR 답안지) 과 해설(다시 보기) 화면."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QElapsedTimer, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton, QScrollArea,
                               QStackedWidget, QVBoxLayout, QWidget)

from .. import storage
from .common import ACCENT, BAD, OK, QuestionView, circled


def fmt_time(sec: float) -> str:
    sec = max(0, int(sec))
    return f"{sec // 60:02d}:{sec % 60:02d}"


class OmrPanel(QScrollArea):
    """오른쪽 OMR 답안지. 번호를 누르면 이동, 동그라미를 누르면 마킹."""
    jump = Signal(int)
    mark = Signal(int, int)  # (문항 index, 선택)

    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setObjectName("omr")
        self.setStyleSheet("QScrollArea#omr { border: none; background: #fafbfc; }"
                           " QScrollArea#omr > QWidget > QWidget { background: #fafbfc; }")
        self.inner = QWidget()
        self.grid = QGridLayout(self.inner)
        self.grid.setContentsMargins(14, 12, 14, 12)
        self.grid.setHorizontalSpacing(5)
        self.grid.setVerticalSpacing(7)
        self.setWidget(self.inner)
        self.num_buttons: list[QPushButton] = []
        self.bubbles: list[list[QPushButton]] = []

    def build(self, questions: list[dict]):
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.hide()  # 바로 지우지 않고 숨김 -> 아래 deleteLater 로 안전하게 삭제
                w.deleteLater()
        self.num_buttons, self.bubbles = [], []
        for r, q in enumerate(questions):
            nb = QPushButton(str(q["number"]))
            nb.setFixedSize(46, 32)
            nb.clicked.connect(lambda _=False, r=r: self.jump.emit(r))
            self.grid.addWidget(nb, r, 0)
            self.num_buttons.append(nb)
            row = []
            for i in range(1, (q.get("num_choices") or 5) + 1):
                b = QPushButton(str(i))
                b.setFixedSize(34, 32)
                b.clicked.connect(lambda _=False, r=r, i=i: self.mark.emit(r, i))
                self.grid.addWidget(b, r, i)
                row.append(b)
            self.bubbles.append(row)
        self.grid.setRowStretch(len(questions), 1)

    def update_marks(self, questions, answers: dict, current: int, show_answer: bool = False,
                     enabled: set[int] | None = None):
        """enabled: 누를 수 있는 행 (오답만 다시 보기에서 목록에 없는 문항은 비활성). None 이면 전부."""
        for r, q in enumerate(questions):
            on = enabled is None or r in enabled
            self.num_buttons[r].setEnabled(on)
            for b in self.bubbles[r]:
                b.setEnabled(on)
            mine = answers.get(str(q["number"]))
            key = q.get("answer")
            cur = r == current
            blank = show_answer and key is not None and mine is None  # 해설: 미응답도 오답처럼 빨갛게
            if cur:
                nb = f"background:{ACCENT}; color:white; border:none; font-weight:bold;"
            elif blank:
                nb = f"background:{BAD}; color:white; border:none; font-weight:bold;"
            elif not on:
                nb = "background:transparent; color:#c3c6cc; border:1px solid #eceef1;"
            elif mine is not None and not show_answer:
                nb = "background:#e8effd; color:#2456c4; border:1px solid #c9d8f8; font-weight:bold;"
            else:
                nb = "background:white;"
            self.num_buttons[r].setStyleSheet("padding:0; font-size:14px; border-radius:7px;" + nb)
            for i, b in enumerate(self.bubbles[r], start=1):
                color = None
                if show_answer and key is not None:
                    if i == key:
                        color = OK
                    elif i == mine:
                        color = BAD
                elif i == mine:
                    color = "#222"
                if color and not on:
                    look = f"background:{color}; color:white; border:none;"
                elif color:
                    look = f"background:{color}; color:white; border:none; font-weight:bold;"
                else:
                    look = "background:white; color:#7a7f87;" if on else "background:white; color:#d0d3d8;"
                b.setStyleSheet("padding:0; border-radius:16px; font-size:13px;" + look)
        if 0 <= current < len(self.num_buttons):
            self.ensureWidgetVisible(self.num_buttons[current], 0, 60)


class ExamPage(QWidget):
    finished = Signal(dict)  # 응시 완료 -> 결과
    closed = Signal()        # 중단/해설 닫기

    def __init__(self):
        super().__init__()
        self.exam: dict = {}
        self.review = False
        self._q_i = self.r_i = 0

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        left_col = QWidget()
        col = QVBoxLayout(left_col)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        root.addWidget(left_col, 1)

        bar = QFrame()
        bar.setObjectName("topbar")
        # QLabel 도 QFrame 이라 '#topbar' 로 한정하지 않으면 모든 글자에 밑줄이 생긴다
        bar.setStyleSheet("QFrame#topbar { background: #f7f8fa; border: none; border-bottom: 1px solid #d5d9e0; }"
                          " QFrame#topbar QLabel { background: transparent; }")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(18, 10, 18, 10)
        self.section_label = QLabel()
        self.section_label.setStyleSheet("font-size: 16px; font-weight: bold; background: transparent;")
        self.count_label = QLabel()
        self.count_label.setStyleSheet("color:#6b6f76; background:#eceef2; border-radius:10px; padding:2px 10px;")
        self.timer_label = QLabel()
        self.timer_label.setStyleSheet("font-size: 22px; font-weight: bold; background: transparent;")
        self.quit_btn = QPushButton("그만두기")
        self.quit_btn.clicked.connect(self._quit)
        self.submit_btn = QPushButton("영역 제출")
        self.submit_btn.setObjectName("primary")
        self.submit_btn.clicked.connect(self._submit_clicked)
        # 헤더는 왼쪽(문제) 영역에만: 남은 시간 · 영역 이름 · 진행
        bl.addWidget(self.timer_label)
        bl.addSpacing(20)
        bl.addWidget(self.section_label)
        bl.addSpacing(12)
        bl.addWidget(self.count_label)
        bl.addSpacing(12)
        self.notice_label = QLabel()
        self.notice_label.setStyleSheet(f"color:white; background:{BAD}; border-radius:10px; padding:3px 12px;"
                                        " font-weight:bold;")
        self.notice_label.hide()
        bl.addWidget(self.notice_label)
        bl.addStretch()
        # 문제 크기 조절 (Ctrl+휠로도 가능, 다음 실행에도 유지)
        self.zoom_label = QLabel()
        self.zoom_label.setStyleSheet("background: transparent; color:#555;")
        self.zoom_label.setFixedWidth(46)
        self.zoom_label.setAlignment(Qt.AlignCenter)
        for text, d in (("−", -0.1), ("+", 0.1)):
            b = QPushButton(text)
            b.setFixedSize(32, 30)
            b.setStyleSheet("padding:0; font-size:16px;")
            b.setToolTip("문제 크기 (Ctrl+휠)")
            b.clicked.connect(lambda _=False, d=d: self.view.set_zoom(self.view.zoom + d))
            if d < 0:
                zl = QLabel("문제 크기")
                zl.setStyleSheet("color:#6b6f76;")
                bl.addWidget(zl)
                bl.addWidget(b)
                bl.addWidget(self.zoom_label)
            else:
                bl.addWidget(b)
        bl.addSpacing(16)
        bl.addWidget(self.quit_btn)
        bl.addWidget(self.submit_btn)
        col.addWidget(bar)

        self.stack = QStackedWidget()
        col.addWidget(self.stack, 1)

        # 영역 시작 안내
        self.intro = QWidget()
        il = QVBoxLayout(self.intro)
        il.addStretch()
        self.intro_title = QLabel()
        self.intro_title.setAlignment(Qt.AlignCenter)
        self.intro_title.setStyleSheet("font-size: 30px; font-weight: 800;")
        self.intro_info = QLabel()
        self.intro_info.setAlignment(Qt.AlignCenter)
        self.intro_info.setStyleSheet("font-size: 16px; color: #555;")
        tip = self.intro_tip = QLabel()
        tip.setAlignment(Qt.AlignCenter)
        tip.setObjectName("muted")
        start = QPushButton("시작하기")
        start.setObjectName("primary")
        start.setFixedSize(200, 48)
        start.clicked.connect(self._begin_section)
        il.addWidget(self.intro_title)
        il.addWidget(self.intro_info)
        il.addSpacing(10)
        il.addWidget(tip)
        il.addSpacing(24)
        il.addWidget(start, 0, Qt.AlignCenter)
        il.addStretch()
        self.stack.addWidget(self.intro)

        # 문제 풀이
        work = QWidget()
        work.setObjectName("work")
        work.setAttribute(Qt.WA_StyledBackground, True)
        work.setStyleSheet("QWidget#work { background: #eef0f4; }")
        left = QVBoxLayout(work)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(0)
        self.view = QuestionView()
        self.settings = QSettings("GSATPractice", "GSATPractice")
        self.view.zoom = float(self.settings.value("zoom", 1.0))
        self.view.zoom_changed.connect(self._zoom_changed)
        left.addWidget(self.view, 1)
        nav = QHBoxLayout()
        nav.setContentsMargins(18, 8, 18, 12)
        nav.setSpacing(8)
        self.first_btn = QPushButton("◀◀ 맨 처음")
        self.first_btn.clicked.connect(lambda: self._go(0))
        self.prev_btn = QPushButton("◀ 이전")
        self.prev_btn.clicked.connect(lambda: self._go(self.q_i - 1))
        self.next_btn = QPushButton("다음 ▶")
        self.next_btn.clicked.connect(lambda: self._go(self.q_i + 1))
        self.last_btn = QPushButton("맨 끝 ▶▶")
        self.last_btn.clicked.connect(lambda: self._go(self._count() - 1))
        nav.addStretch()
        for b in (self.first_btn, self.prev_btn, self.next_btn, self.last_btn):
            b.setMinimumWidth(96)
            nav.addWidget(b)
        nav.addStretch()
        left.addLayout(nav)
        self.stack.addWidget(work)

        # 오른쪽 답안지: 위에서 아래까지 곧은 경계선으로 문제 영역과 나눈다. 답은 여기서만 고른다.
        side = self.omr_side = QFrame()
        side.setObjectName("omrSide")
        side.setFixedWidth(290)
        side.setStyleSheet("QFrame#omrSide { background: #fafbfc; border: none; border-left: 2px solid #9aa1ab; }"
                           " QFrame#omrSide QLabel { background: transparent; }")
        sl = QVBoxLayout(side)
        sl.setContentsMargins(2, 0, 0, 0)
        sl.setSpacing(0)
        title = QLabel("답안지")
        title.setStyleSheet("font-size: 16px; font-weight: bold; padding: 13px 16px 11px 16px;"
                            " border-bottom: 1px solid #e3e6eb;")
        sl.addWidget(title)
        self.omr = OmrPanel()
        self.omr.jump.connect(self._omr_jump)
        self.omr.mark.connect(self._omr_mark)
        sl.addWidget(self.omr, 1)
        root.addWidget(side)
        side.hide()

        self.tick = QTimer(self)
        self.tick.timeout.connect(self._on_tick)
        self.section_clock = QElapsedTimer()
        self.question_clock = QElapsedTimer()

        self.zoom_label.setText(f"{round(self.view.zoom * 100)}%")
        for key, fn in [(Qt.Key_Right, lambda: self._go(self.q_i + 1)), (Qt.Key_Left, lambda: self._go(self.q_i - 1)),
                        (Qt.Key_Home, lambda: self._go(0)), (Qt.Key_End, lambda: self._go(self._count() - 1))]:
            QShortcut(QKeySequence(key), self, fn, context=Qt.WidgetWithChildrenShortcut)
        for n in range(1, 10):
            QShortcut(QKeySequence(str(n)), self, lambda n=n: self._answer(n), context=Qt.WidgetWithChildrenShortcut)

    def _zoom_changed(self, z: float):
        self.zoom_label.setText(f"{round(z * 100)}%")
        self.settings.setValue("zoom", z)

    # ------------------------------------------------------------ 응시
    def start_exam(self, exam: dict, section_keys: list[str], only: dict[str, list[int]] | None = None,
                   base: str | None = None, timing: str = "strict"):
        """only: {영역키: [문항 번호]} 를 주면 그 문항만 시간 제한 없이 푼다 (틀린 문제 다시 풀기).
        timing: strict(시간 끝나면 자동 제출) / overtime(시간이 지나도 계속) / none(제한 없음, 시간만 잼)"""
        self.exam = exam
        self.review = False
        self.timing = "none" if only is not None else timing
        self.base = base  # 오답 다시 풀기: 기준이 된 원래 응시 기록 파일
        self.stats = storage.retry_stats(exam["id"], exam) if only is not None else {}
        self.exam_path = storage.exam_dir(exam["id"])
        sections = [s for s in exam["sections"] if s["key"] in section_keys and s["questions"]]
        if only is not None:
            picked = []
            for s in sections:
                keep = set(only.get(s["key"], []))
                qs = [q for q in s["questions"] if q["number"] in keep]
                if qs:
                    picked.append({**s, "questions": qs, "minutes": 0})  # 0 = 시간 제한 없음
            sections = picked
        elif self.timing == "none":
            sections = [{**s, "minutes": 0} for s in sections]
        self.sections = sections
        self.answers = {s["key"]: {} for s in self.sections}
        self.times = {s["key"]: {} for s in self.sections}
        self.elapsed: dict[str, float] = {}
        self.in_time: dict[str, dict] = {}  # 시간 초과 허용: 시간이 끝난 순간의 답안 (영역키 -> 답)
        if only is not None:
            self.mode = "retry"
        else:
            self.mode = "full" if len(self.sections) == len(exam["sections"]) else "section"
        self.sec_i = 0
        self.quit_btn.setText("그만두기")
        self.quit_btn.show()
        self.submit_btn.show()
        self._show_intro()

    def _show_intro(self):
        s = self.sections[self.sec_i]
        self.section_label.setText(f"{self.exam['name']}")
        self.count_label.setText(f"영역 {self.sec_i + 1} / {len(self.sections)}")
        self.timer_label.setText(f"⏱ {fmt_time(s['minutes'] * 60)}" if s["minutes"] else "⏱ 제한 없음")
        self.timer_label.setStyleSheet("font-size: 22px; font-weight: bold; background: transparent; color:#1d1d1f;")
        self.intro_title.setText(s["name"] + ("  ·  오답 다시 풀기" if self.mode == "retry" else ""))
        if not s["minutes"]:
            t = "시간 제한 없음 (걸린 시간만 측정)"
        elif self.timing == "overtime":
            t = f"{s['minutes']}분  (시간이 지나도 계속 풀 수 있음)"
        else:
            t = f"{s['minutes']}분"
        self.intro_info.setText(f"{len(s['questions'])}문항  ·  {t}")
        self.intro_tip.setText("숫자키 1~5: 답 선택   ·   ← / → : 이전 / 다음 문항\n" + (
            "시간이 끝나면 자동 제출되고 바로 다음 영역이 시작됩니다. 이전 영역으로는 돌아갈 수 없습니다." if self.timing == "strict" and s["minutes"]
            else "영역을 제출하면 이전 영역으로 돌아갈 수 없습니다."))
        self.submit_btn.setEnabled(False)
        self.omr_side.hide()
        self.stack.setCurrentIndex(0)

    def _begin_section(self):
        s = self.sections[self.sec_i]
        self.questions = s["questions"]
        self.limit = s["minutes"] * 60 or None  # None: 시간 제한 없음 (걸린 시간만 표시)
        self.omr.build(self.questions)
        self.q_i = 0
        self.section_clock.start()
        self.tick.start(500)
        self.submit_btn.setEnabled(True)
        self.submit_btn.setText("영역 제출" if self.sec_i + 1 < len(self.sections) else "최종 제출")
        self.stack.setCurrentIndex(1)
        self.omr_side.show()
        self._render()
        self._on_tick()

    def _notice(self, text: str, ms: int = 5000):
        """헤더에 잠깐 띄우는 안내 (응시를 막지 않음)"""
        self.notice_label.setText(text)
        self.notice_label.show()
        QTimer.singleShot(ms, self.notice_label.hide)

    def _section(self) -> dict:
        return self.sections[self.sec_i]

    def _on_tick(self):
        if self.review:
            return
        if self.limit is None:
            self.timer_label.setText(f"⏱ {fmt_time(self.section_clock.elapsed() / 1000)}  (제한 없음)")
            self.timer_label.setStyleSheet("font-size: 22px; font-weight: bold; background: transparent; color:#1d1d1f;")
            return
        remain = self.limit - self.section_clock.elapsed() / 1000
        key = self._section()["key"]
        if remain <= 0 and self.timing == "overtime":
            self.timer_label.setText(f"⏱ 시간 종료  +{fmt_time(-remain)} 초과")
            self.timer_label.setStyleSheet(f"font-size: 22px; font-weight: bold; background: transparent; color: {BAD};")
            if key not in self.in_time:
                self.in_time[key] = dict(self.answers[key])  # 시간 안에 고른 답 (먼저 기록해서 중복 안내 방지)
                QMessageBox.information(
                    self, "시간 종료", f"{self._section()['name']} 제한 시간이 끝났습니다.\n"
                    "계속 풀 수 있습니다. 결과에는 초과 시간과 '시간 안에 맞힌 수'가 따로 표시됩니다.")
            return
        self.timer_label.setText(f"⏱ {fmt_time(remain)}")
        self.timer_label.setStyleSheet(
            f"font-size: 22px; font-weight: bold; background: transparent; color: {BAD if remain <= 60 else '#1d1d1f'};")
        if remain <= 0:
            self._end_section(timeout=True)

    def _record_time(self):
        if self.review or not self.question_clock.isValid():
            return
        key = str(self.questions[self.q_i]["number"])
        t = self.times[self._section()["key"]]
        t[key] = t.get(key, 0) + self.question_clock.elapsed() / 1000
        self.question_clock.invalidate()

    def _render(self):
        if self.review:
            self._render_review()
            return
        s = self._section()
        q = self.questions[self.q_i]
        ans = self.answers[s["key"]]
        self.section_label.setText(s["name"])
        self.count_label.setText(f"응답 {len(ans)} / {len(self.questions)}")
        note = storage.fmt_retry(self.stats.get((s["key"], q["number"]))) if self.mode == "retry" else ""
        if self.mode == "retry" and not note:
            note = "처음 다시 푸는 문제"
        self.view.show_question(self.exam_path, s, q, self.q_i, len(self.questions), ans.get(str(q["number"])),
                                note=note)
        self.omr.update_marks(self.questions, ans, self.q_i)
        self._update_nav()
        self.question_clock.start()

    def _count(self) -> int:
        return len(self.review_items) if self.review else len(self.questions)

    def _update_nav(self):
        at_start, at_end = self.q_i <= 0, self.q_i >= self._count() - 1
        self.first_btn.setEnabled(not at_start)
        self.prev_btn.setEnabled(not at_start)
        self.next_btn.setEnabled(not at_end)
        self.last_btn.setEnabled(not at_end)

    def _go(self, idx: int):
        if self.stack.currentIndex() != 1:
            return
        if self.review:
            if 0 <= idx < len(self.review_items):
                self.r_i = idx
                self._render_review()
            return
        if 0 <= idx < len(self.questions) and idx != self.q_i:
            self._record_time()
            self.q_i = idx
            self._render()

    def _answer(self, choice: int):
        if self.review or self.stack.currentIndex() != 1:
            return
        q = self.questions[self.q_i]
        if choice > (q.get("num_choices") or 5):
            return
        ans = self.answers[self._section()["key"]]
        key = str(q["number"])
        if ans.get(key) == choice:
            del ans[key]  # 같은 번호 다시 누르면 취소
        else:
            ans[key] = choice
        self._record_time()
        self._render()

    def _omr_jump(self, row: int):
        """OMR 번호 클릭. row 는 '현재 영역 안에서의 순서'라서 해설 모드에서는 해설 목록 순서로 바꿔야 한다."""
        if self.review:
            i = self._review_index(self._review_section_key, row)
            if i >= 0:
                self._go(i)
            return
        self._go(row)

    def _omr_mark(self, row: int, choice: int):
        if self.review:
            self._omr_jump(row)  # 해설 모드에서는 마킹 대신 이동
            return
        if row != self.q_i:
            self._record_time()
            self.q_i = row
        self._answer(choice)

    def _submit_clicked(self):
        blank = len(self.questions) - len(self.answers[self._section()["key"]])
        msg = f"{self._section()['name']}을(를) 제출할까요?"
        if blank:
            msg += f"\n아직 풀지 않은 문항이 {blank}개 있습니다."
        sec = self.sec_i
        # 확인 창이 떠 있는 동안 시간이 끝나 다음 영역으로 넘어갔으면, 그 영역을 제출하지 않는다
        ok = QMessageBox.question(self, "제출", msg) == QMessageBox.Yes
        if ok and self.sec_i == sec and self.tick.isActive():
            self._end_section()

    def _end_section(self, timeout: bool = False):
        self.tick.stop()
        self._record_time()
        s = self._section()
        spent = self.section_clock.elapsed() / 1000
        over = self.limit is None or self.timing == "overtime"  # 시간 초과 허용이면 실제 걸린 시간 그대로
        self.elapsed[s["key"]] = spent if over else min(self.limit, spent)
        if self.timing == "overtime" and self.limit and spent >= self.limit:
            self.in_time.setdefault(s["key"], dict(self.answers[s["key"]]))
        self.sec_i += 1
        if self.sec_i < len(self.sections):
            self._show_intro()
            if timeout:  # 실전처럼: 시간이 끝나면 안내 화면 없이 바로 다음 영역 시작
                self._begin_section()
                self._notice(f"{s['name']} 시간 종료 → {self._section()['name']} 시작")
            return
        if timeout:
            QMessageBox.information(self, "시간 종료", f"{s['name']} 시간이 끝났습니다.")
        result = {
            "exam_id": self.exam["id"], "exam_name": self.exam["name"],
            "date": datetime.now().isoformat(timespec="seconds"), "mode": self.mode,
            **({"timing": self.timing} if self.timing != "strict" and self.mode != "retry" else {}),
            **({"base": self.base} if self.mode == "retry" and self.base else {}),
            "sections": [{"key": s["key"], "name": s["name"], "answers": self.answers[s["key"]],
                          "times": {k: round(v, 1) for k, v in self.times[s["key"]].items()},
                          "elapsed": round(self.elapsed.get(s["key"], 0), 1), "limit": s["minutes"] * 60,
                          **({"in_time": self.in_time[s["key"]]} if s["key"] in self.in_time else {}),
                          **({"numbers": [q["number"] for q in s["questions"]]} if self.mode == "retry" else {})}
                         for s in self.sections],
        }
        storage.save_result(self.exam["id"], result)
        self.finished.emit(result)

    def _quit(self):
        if self.review:
            self.closed.emit()
            return
        if QMessageBox.question(self, "그만두기", "응시를 중단할까요? 기록은 저장되지 않습니다.") == QMessageBox.Yes:
            self.tick.stop()
            self.closed.emit()

    # ------------------------------------------------------------ 해설(다시 보기)
    def start_review(self, exam: dict, result: dict, only_wrong: bool = False, focus: tuple[str, int] | None = None):
        self.exam = exam
        self.review = True
        self.exam_path = storage.exam_dir(exam["id"])
        self.result_answers = {s["key"]: s["answers"] for s in result["sections"]}
        by_key = {rs["key"]: rs for rs in result["sections"]}
        # 오답 다시 풀기 기록은 그때 푼 문항만 보여준다
        self.review_stats = storage.retry_stats(exam["id"], exam)
        self._review_secs = {s["key"]: storage.result_section(s, by_key[s["key"]])
                             for s in exam["sections"] if s["key"] in by_key}
        self.review_items = []
        for s in self._review_secs.values():
            for q in s["questions"]:
                mine = self.result_answers[s["key"]].get(str(q["number"]))
                if only_wrong and (q.get("answer") is None or mine == q.get("answer")):
                    continue
                self.review_items.append((s, q))
        if not self.review_items:
            QMessageBox.information(self, "다시 보기", "틀린 문항이 없습니다. 👏")
            return False
        self.r_i = 0
        if focus:
            for i, (s, q) in enumerate(self.review_items):
                if s["key"] == focus[0] and q["number"] == focus[1]:
                    self.r_i = i
        self._review_section_key = None
        self.tick.stop()
        self.timer_label.setText("해설 보기")
        self.timer_label.setStyleSheet("font-size: 18px; font-weight: bold; background: transparent;")
        self.quit_btn.setText("결과로 돌아가기")
        self.quit_btn.show()
        self.submit_btn.hide()
        self.stack.setCurrentIndex(1)
        self.omr_side.show()
        self._render_review()
        return True

    def _review_index(self, section_key, row):
        s = self._review_secs[section_key]
        q = s["questions"][row]
        for i, (rs, rq) in enumerate(self.review_items):
            if rs["key"] == section_key and rq is q:
                return i
        return -1

    def _render_review(self):
        s, q = self.review_items[self.r_i]
        answers = self.result_answers[s["key"]]
        if self._review_section_key != s["key"]:
            self.omr.build(s["questions"])
            self._review_section_key = s["key"]
            self._review_rows = {s["questions"].index(rq) for rs, rq in self.review_items if rs["key"] == s["key"]}
        idx = s["questions"].index(q)
        self.section_label.setText(s["name"])
        self.count_label.setText(f"{self.r_i + 1} / {len(self.review_items)}")
        self.view.show_question(self.exam_path, s, q, idx, len(s["questions"]),
                                answers.get(str(q["number"])), show_answer=True,
                                note=storage.fmt_retry(self.review_stats.get((s["key"], q["number"]))))
        self.omr.update_marks(s["questions"], answers, idx, show_answer=True, enabled=self._review_rows)
        self._update_nav()

    # 해설 모드에서는 q_i 대신 r_i 를 쓴다
    @property
    def q_i(self):
        return self.r_i if self.review else self._q_i

    @q_i.setter
    def q_i(self, v):
        self._q_i = v
