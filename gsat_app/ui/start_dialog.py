"""응시 시작 전 설정: 풀 영역(영역별 풀기)과 시간 방식.

시간 방식
- strict:   실전처럼 시간이 끝나면 자동 제출
- overtime: 시간이 지나도 계속 풀기 (초과 시간과 '시간 안에 푼 점수'를 따로 기록)
- none:     시간 제한 없이 걸린 시간만 잰다
"""
from __future__ import annotations

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QRadioButton, QVBoxLayout)

TIMINGS = [
    ("strict", "실전처럼: 시간이 끝나면 자동 제출 후 바로 다음 영역 시작"),
    ("overtime", "시간이 지나도 계속 풀기  (초과 시간과 시간 안에 맞힌 수를 따로 기록)"),
    ("none", "시간 제한 없음  (걸린 시간만 측정)"),
]


class StartDialog(QDialog):
    def __init__(self, exam: dict, full: bool, parent=None):
        super().__init__(parent)
        self.full = full
        self.setWindowTitle("실전 응시" if full else "영역별 풀기")
        self.resize(560, 0)
        self.keys: list[str] = []
        self.timing = "strict"
        self.settings = QSettings("GSATPractice", "GSATPractice")
        sections = [s for s in exam["sections"] if s["questions"]]

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 16)
        lay.setSpacing(10)
        title = QLabel(exam["name"])
        title.setObjectName("title")
        title.setWordWrap(True)
        lay.addWidget(title)

        head = QLabel("응시 영역" if full else "풀 영역 (여러 개 고르면 차례로 풉니다)")
        head.setObjectName("section")
        lay.addWidget(head)
        box = QFrame()
        box.setObjectName("card")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(14, 10, 14, 10)
        self.checks: list[tuple[str, QCheckBox]] = []
        last = self.settings.value("start/sections", "")
        last = set(last.split("|")) if isinstance(last, str) and last else set()
        for i, s in enumerate(sections):
            text = f"{s['name']}   ·   {len(s['questions'])}문항 / {s['minutes']}분"
            if full:
                bl.addWidget(QLabel(text))
                continue
            c = QCheckBox(text)
            c.setChecked(s["name"] in last if last & {x["name"] for x in sections} else i == 0)
            c.toggled.connect(self._update)
            bl.addWidget(c)
            self.checks.append((s["key"], c))
        lay.addWidget(box)

        head = QLabel("시간")
        head.setObjectName("section")
        lay.addWidget(head)
        self.group = QButtonGroup(self)
        saved = self.settings.value(f"start/timing_{'full' if full else 'section'}", "strict")
        for i, (key, text) in enumerate(TIMINGS):
            r = QRadioButton(text)
            r.setProperty("timing", key)
            r.setChecked(key == saved or (i == 0 and saved not in dict(TIMINGS)))
            self.group.addButton(r)
            lay.addWidget(r)

        lay.addSpacing(6)
        row = QHBoxLayout()
        row.addStretch()
        cancel = QPushButton("취소")
        cancel.clicked.connect(self.reject)
        self.ok = QPushButton("시작")
        self.ok.setObjectName("primary")
        self.ok.setMinimumHeight(36)
        self.ok.setMinimumWidth(110)
        self.ok.clicked.connect(self._accept)
        row.addWidget(cancel)
        row.addWidget(self.ok)
        lay.addLayout(row)
        self._sections = sections
        self._update()

    def _update(self, *_):
        if not self.full:
            self.ok.setEnabled(any(c.isChecked() for _k, c in self.checks))

    def _accept(self):
        if self.full:
            self.keys = [s["key"] for s in self._sections]
        else:
            self.keys = [k for k, c in self.checks if c.isChecked()]
            names = [s["name"] for s in self._sections if s["key"] in self.keys]
            self.settings.setValue("start/sections", "|".join(names))
        self.timing = self.group.checkedButton().property("timing")
        self.settings.setValue(f"start/timing_{'full' if self.full else 'section'}", self.timing)
        self.accept()
