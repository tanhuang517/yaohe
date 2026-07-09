from PyQt5.QtWidgets import (QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QDesktopWidget, QWidget)
from PyQt5.QtCore import Qt, pyqtSignal


# ── 拼音到姓氏映射 ──────────────────────────────────────
PINYIN_SURNAMES = {
    "wang":  ["王", "汪"],
    "li":    ["李", "黎", "厉"],
    "zhang": ["张", "章"],
    "liu":   ["刘", "柳"],
    "chen":  ["陈", "沈", "程"],
    "yang":  ["杨", "阳", "洋"],
    "huang": ["黄"],
    "zhao":  ["赵"],
    "wu":    ["吴", "武", "伍"],
    "zhou":  ["周"],
    "xu":    ["徐", "许"],
    "sun":   ["孙"],
    "ma":    ["马"],
    "hu":    ["胡"],
    "zhu":   ["朱"],
    "guo":   ["郭"],
    "he":    ["何", "贺"],
    "gao":   ["高"],
    "lin":   ["林"],
    "luo":   ["罗"],
    "zheng": ["郑"],
    "liang": ["梁"],
    "xie":   ["谢"],
    "song":  ["宋"],
    "tang":  ["唐"],
    "han":   ["韩"],
    "cao":   ["曹"],
    "deng":  ["邓"],
    "xiao":  ["肖", "萧"],
    "feng":  ["冯", "丰", "峰"],
    "zeng":  ["曾"],
    "cheng": ["程"],
    "cai":   ["蔡"],
    "peng":  ["彭"],
    "pan":   ["潘"],
    "yuan":  ["袁"],
    "yu":    ["于", "余", "俞"],
    "dong":  ["董"],
    "su":    ["苏"],
    "ye":    ["叶"],
    "lv":    ["吕"],
    "wei":   ["魏", "卫", "韦"],
    "jiang": ["蒋", "江", "姜"],
    "tian":  ["田"],
    "du":    ["杜"],
    "ding":  ["丁"],
    "shen":  ["沈"],
    "ren":   ["任"],
    "yao":   ["姚"],
    "lu":    ["卢", "鲁", "陆"],
    "fu":    ["傅", "付"],
    "zhong": ["钟"],
    "cui":   ["崔"],
    "tan":   ["谭"],
    "liao":  ["廖"],
    "fan":   ["范"],
    "jin":   ["金", "靳"],
    "fang":  ["方"],
    "shi":   ["石", "史", "施"],
    "xia":   ["夏"],
    "qin":   ["秦", "覃"],
    "bai":   ["白"],
    "meng":  ["孟"],
    "dai":   ["戴"],
    "gu":    ["顾"],
    "hou":   ["侯"],
    "qian":  ["钱"],
    "yan":   ["严", "颜", "闫"],
    "kong":  ["孔"],
    "tao":   ["陶"],
    "long":  ["龙"],
    "wan":   ["万"],
    "duan":  ["段"],
    "lei":   ["雷"],
    "gong":  ["龚", "龚"],
    "yin":   ["尹"],
    "wen":   ["文", "温", "闻"],
    "rong":  ["荣"],
    "xue":   ["薛"],
    "you":   ["尤"],
    "mai":   ["麦"],
    "jia":   ["贾"],
    "an":    ["安"],
    "bi":    ["毕"],
    "chang": ["常"],
    "chu":   ["楚"],
    "dai":   ["代"],
    "guang": ["广"],
    "hao":   ["郝"],
    "hua":   ["华"],
    "ji":    ["纪", "季"],
    "jian":  ["简"],
    "jing":  ["景"],
    "kang":  ["康"],
    "ke":    ["柯"],
    "lan":   ["蓝"],
    "mao":   ["毛"],
    "miao":  ["苗"],
    "mo":    ["莫"],
    "niu":   ["牛"],
    "ou":    ["欧"],
    "ouyang":["欧阳"],
    "pang":  ["庞"],
    "qi":    ["齐", "祁"],
    "qiao":  ["乔"],
    "qiu":   ["邱"],
    "qu":    ["屈"],
    "ruan":  ["阮"],
    "shao":  ["邵"],
    "sima":  ["司马"],
    "tai":   ["邰"],
    "tong":  ["童"],
    "tu":    ["涂"],
    "xiang": ["向"],
    "xiong": ["熊"],
    "yue":   ["岳"],
    "zhan":  ["詹"],
    "zhuo":  ["卓"],
    "zou":   ["邹"],
}

# 前缀索引
_PY_IDX = {}
for _py in PINYIN_SURNAMES:
    for _i in range(1, len(_py) + 1):
        _PY_IDX.setdefault(_py[:_i], set()).add(_py)


def surname_candidates(pinyin):
    """根据拼音返回候选姓氏"""
    pinyin = pinyin.lower().strip()
    if not pinyin:
        return []
    if pinyin in _PY_IDX:
        chars = []
        for fp in _PY_IDX[pinyin]:
            chars.extend(PINYIN_SURNAMES[fp])
        return list(dict.fromkeys(chars))
    return []


# ── 键盘布局 ──────────────────────────────────────────────
LETTERS = [
    ["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"],
    ["A", "S", "D", "F", "G", "H", "J", "K", "L"],
    ["Z", "X", "C", "V", "B", "N", "M"],
]


class VirtualKeyboard(QWidget):
    key_pressed = pyqtSignal(str)
    candidate_selected = pyqtSignal(str)
    backspace = pyqtSignal()
    clear = pyqtSignal()

    def __init__(self, parent=None, sw=1024, sh=600):
        super().__init__(parent)
        self.sw = sw
        self.sh = sh
        self._shifted = False
        self._build()

    def _build(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(int(self.sh * 0.006))

        # 候选字栏
        self.cand_widget = QWidget()
        self.cand_widget.setFixedHeight(int(self.sh * 0.065))
        self.cand_layout = QHBoxLayout()
        self.cand_layout.setContentsMargins(
            int(self.sw * 0.02), 0, int(self.sw * 0.02), 0)
        self.cand_layout.setSpacing(int(self.sw * 0.008))
        self.cand_widget.setLayout(self.cand_layout)
        self.cand_widget.setVisible(False)
        layout.addWidget(self.cand_widget)

        # 键盘区域
        self.kb_container = QWidget()
        self.kb_layout = QVBoxLayout()
        self.kb_layout.setContentsMargins(
            int(self.sw * 0.01), 0, int(self.sw * 0.01), 0)
        self.kb_layout.setSpacing(int(self.sh * 0.006))
        self.kb_container.setLayout(self.kb_layout)
        self._draw_keys()
        layout.addWidget(self.kb_container, 1)
        self.setLayout(layout)

    def _draw_keys(self):
        bh = int(self.sh * 0.078)
        bw = int(self.sw * 0.088)
        gap = int(self.sw * 0.005)
        fs = int(min(self.sw, self.sh) * 0.033)

        for ri, row in enumerate(LETTERS):
            rl = QHBoxLayout()
            rl.setSpacing(gap)

            # 固定宽度缩进，模拟标准QWERTY偏移
            if ri == 1:
                indent = int(bw * 0.5)  # 第2行缩进半个键宽
                spacer = QWidget()
                spacer.setFixedWidth(indent)
                rl.addWidget(spacer)
            elif ri == 2:
                indent = int(bw * 1.5 + gap)  # 第3行缩进1.5个键宽
                spacer = QWidget()
                spacer.setFixedWidth(indent)
                rl.addWidget(spacer)

            for k in row:
                d = k.upper() if self._shifted else k.lower()
                btn = QPushButton(d)
                btn.setFixedSize(bw, bh)
                btn.setStyleSheet(f"""
                    QPushButton {{
                        font-size:{fs}px;font-weight:bold;
                        background:#fff;color:#333;
                        border:1px solid #ccc;border-radius:6px;
                    }}
                    QPushButton:pressed {{ background:#b2dfdb; }}
                """)
                btn.clicked.connect(lambda _, x=k: self._key_hit(x))
                rl.addWidget(btn)

            if ri == 2:
                del_btn = self._spec("⌫", "#ef9a9a", bh)
                del_btn.setFixedWidth(int(bw * 1.3))
                del_btn.clicked.connect(self.backspace.emit)
                rl.addWidget(del_btn)

            # 末尾也加 spacer 让剩余空间对称
            rl.addStretch()

            self.kb_layout.addLayout(rl)

        # 底栏
        br = QHBoxLayout()
        br.setSpacing(int(self.sw * 0.01))

        shift = self._spec("⇧", "#e0e0e0", bh)
        shift.setFixedWidth(int(self.sw * 0.09))
        shift.clicked.connect(self._tog_shift)
        br.addWidget(shift)

        space = QPushButton("空格")
        space.setFixedHeight(bh)
        space.setStyleSheet(f"""
            QPushButton {{
                font-size:{fs}px;font-weight:bold;
                background:#fff;color:#999;
                border:1px solid #ccc;border-radius:6px;
            }}
            QPushButton:pressed {{ background:#b2dfdb; }}
        """)
        space.clicked.connect(lambda: self.key_pressed.emit(" "))
        br.addWidget(space, 1)

        clr = self._spec("清空", "#ffcc80", bh)
        clr.setFixedWidth(int(self.sw * 0.12))
        clr.clicked.connect(self.clear.emit)
        br.addWidget(clr)

        self.kb_layout.addLayout(br)

    def _spec(self, txt, color, h):
        fs = int(min(self.sw, self.sh) * 0.029)
        b = QPushButton(txt)
        b.setFixedHeight(h)
        b.setStyleSheet(f"""
            QPushButton {{
                font-size:{fs}px;font-weight:bold;
                background:{color};color:#555;
                border:1px solid #ccc;border-radius:6px;
            }}
            QPushButton:pressed {{ background:#bdbdbd; }}
        """)
        return b

    def _key_hit(self, key):
        display = key.upper() if self._shifted else key.lower()
        self.key_pressed.emit(display)
        if self._shifted:
            self._tog_shift()

    def _tog_shift(self):
        self._shifted = not self._shifted
        self._refresh()

    def _refresh(self):
        while self.kb_layout.count():
            item = self.kb_layout.takeAt(0)
            if item.layout():
                while item.layout().count():
                    child = item.layout().takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()
                item.layout().deleteLater()
        self._draw_keys()

    def show_candidates(self, cands):
        while self.cand_layout.count():
            item = self.cand_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not cands:
            self.cand_widget.setVisible(False)
            return
        self.cand_widget.setVisible(True)
        bh = int(self.sh * 0.058)
        fs = int(min(self.sw, self.sh) * 0.036)
        for ch in cands[:12]:
            btn = QPushButton(ch)
            btn.setFixedHeight(bh)
            btn.setMinimumWidth(int(self.sw * 0.07))
            btn.setStyleSheet(f"""
                QPushButton {{
                    font-size:{fs}px;font-weight:bold;
                    background:#e0f2f1;color:#00695c;
                    border:1px solid #80cbc4;border-radius:6px;
                }}
                QPushButton:pressed {{ background:#4db6ac;color:#fff; }}
            """)
            btn.clicked.connect(lambda _, c=ch: self.candidate_selected.emit(c))
            self.cand_layout.addWidget(btn)
        self.cand_layout.addStretch()

    def hide_candidates(self):
        self.cand_widget.setVisible(False)


# ── 姓名输入子页面 ──────────────────────────────────────────
class NameInputPage(QWidget):
    confirmed = pyqtSignal(str)   # 确定，携带姓名（如"张先生"）
    cancelled = pyqtSignal()      # 取消

    def __init__(self, parent=None):
        super().__init__(parent)

        screen = QDesktopWidget().screenGeometry()
        sw = screen.width()
        sh = screen.height()

        self.setStyleSheet("""
            NameInputPage {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                    stop:0 #e0f7fa, stop:1 #b2ebf2);
            }
        """)

        self._gender = None   # "先生" | "女士"
        self._surname = ""     # 选中的姓氏

        main = QVBoxLayout()
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)

        # ── 顶部区域 ──
        top = QWidget()
        tl = QVBoxLayout()
        m = int(min(sw, sh) * 0.04)
        tl.setContentsMargins(m, m, m, int(m * 0.3))
        tl.setSpacing(int(sh * 0.02))

        # 标题
        tf = int(min(sw, sh) * 0.05)
        title = QLabel("请输入姓氏")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet(f"font-size:{tf}px;font-weight:bold;color:#00796b;")
        tl.addWidget(title)

        # 预览行：姓氏 + 先生/女士
        preview_row = QHBoxLayout()
        preview_row.setSpacing(int(sw * 0.03))
        pf = int(min(sw, sh) * 0.045)

        label_style = (
            "font-size:%dpx;font-weight:bold;"
            "background:white;border:2px solid #00796b;border-radius:12px;"
            "padding:8px 0px;" % pf
        )
        self.lbl_surname = QLabel("")
        self.lbl_surname.setAlignment(Qt.AlignCenter)
        self.lbl_surname.setMinimumHeight(int(sh * 0.07))
        self.lbl_surname.setStyleSheet(label_style + "color:#00796b;")

        self.lbl_gender = QLabel("")
        self.lbl_gender.setAlignment(Qt.AlignCenter)
        self.lbl_gender.setMinimumHeight(int(sh * 0.07))
        self.lbl_gender.setStyleSheet(label_style + "color:#c62828;")

        preview_row.addWidget(self.lbl_surname, 1)
        preview_row.addWidget(self.lbl_gender, 1)
        tl.addLayout(preview_row)

        # 拼音栏
        pf2 = int(min(sw, sh) * 0.033)
        self.pinyin_input = QLineEdit()
        self.pinyin_input.setPlaceholderText("输入姓氏拼音（如：zhang）")
        self.pinyin_input.setAlignment(Qt.AlignCenter)
        self.pinyin_input.setMaxLength(20)
        self.pinyin_input.setStyleSheet(f"""
            QLineEdit {{
                font-size:{pf2}px;
                padding:{int(sh*0.015)}px {int(sw*0.03)}px;
                border:2px dashed #80cbc4;border-radius:10px;
                background:#f5fffe;color:#00695c;
            }}
        """)
        self.pinyin_input.textChanged.connect(self._on_pinyin)
        tl.addWidget(self.pinyin_input)

        top.setLayout(tl)
        main.addWidget(top)

        # ── 键盘 ──
        self.kb = VirtualKeyboard(self, sw=sw, sh=sh)
        self.kb.key_pressed.connect(self._on_key)
        self.kb.candidate_selected.connect(self._on_candidate)
        self.kb.backspace.connect(self._on_bs)
        self.kb.clear.connect(self._on_clear)
        # 限制键盘区域总高度，防止底部按钮被挤出屏幕
        self.kb.setFixedHeight(int(sh * 0.42))
        main.addWidget(self.kb)

        # ── 底部按钮 ──
        bottom = QWidget()
        bl = QVBoxLayout()
        bl.setContentsMargins(int(sw * 0.05), int(sh * 0.005),
                              int(sw * 0.05), int(sh * 0.008))
        bl.setSpacing(int(sh * 0.003))

        # 性别选择 & 确认取消 共用样式参数
        gf = int(min(sw, sh) * 0.032)
        gp = int(sh * 0.014)
        hp = int(sw * 0.08)   # 水平padding，两组按钮统一

        # 性别选择
        gender_row = QHBoxLayout()
        gender_row.setSpacing(int(sw * 0.05))

        self.btn_mr = QPushButton("♂ 先生")
        self.btn_mr.setCheckable(True)
        self.btn_mr.setStyleSheet(f"""
            QPushButton {{
                font-size:{gf}px;font-weight:bold;
                padding:{gp}px {hp}px;
                background:#bbdefb;color:#1565c0;
                border:2px solid #90caf9;border-radius:12px;
            }}
            QPushButton:checked {{
                background:#1565c0;color:#fff;border-color:#0d47a1;
            }}
        """)
        self.btn_mr.toggled.connect(self._on_gender)
        gender_row.addWidget(self.btn_mr, 1)

        self.btn_mrs = QPushButton("♀ 女士")
        self.btn_mrs.setCheckable(True)
        self.btn_mrs.setStyleSheet(f"""
            QPushButton {{
                font-size:{gf}px;font-weight:bold;
                padding:{gp}px {hp}px;
                background:#f8bbd0;color:#c2185b;
                border:2px solid #f48fb1;border-radius:12px;
            }}
            QPushButton:checked {{
                background:#c2185b;color:#fff;border-color:#880e4f;
            }}
        """)
        self.btn_mrs.toggled.connect(self._on_gender)
        gender_row.addWidget(self.btn_mrs, 1)

        bl.addLayout(gender_row)

        # 确认/取消
        btn_row = QHBoxLayout()
        btn_row.setSpacing(int(sw * 0.05))

        cancel = QPushButton("取消")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.setStyleSheet(f"""
            QPushButton {{
                font-size:{gf}px;font-weight:bold;
                padding:{gp}px {hp}px;
                background:#9e9e9e;color:#fff;
                border:none;border-radius:12px;
            }}
            QPushButton:hover {{ background:#757575; }}
        """)
        cancel.clicked.connect(self.cancelled.emit)
        btn_row.addWidget(cancel, 1)

        confirm = QPushButton("确认注册")
        confirm.setCursor(Qt.PointingHandCursor)
        confirm.setStyleSheet(f"""
            QPushButton {{
                font-size:{gf}px;font-weight:bold;
                padding:{gp}px {hp}px;
                background:#00796b;color:#fff;
                border:none;border-radius:12px;
            }}
            QPushButton:hover {{ background:#004d40; }}
        """)
        confirm.clicked.connect(self._on_confirm)
        btn_row.addWidget(confirm, 1)

        bl.addLayout(btn_row)
        bottom.setLayout(bl)
        main.addWidget(bottom)

        self.setLayout(main)

    def reset_inputs(self):
        """每次进入页面时重置输入状态"""
        self._gender = None
        self._surname = ""
        self.pinyin_input.clear()
        self.btn_mr.setChecked(False)
        self.btn_mrs.setChecked(False)
        self.kb.hide_candidates()
        self._update_preview()
        self.pinyin_input.setFocus()

    # ── 逻辑 ────────────────────────────────────

    def _on_gender(self, checked):
        # 互斥
        sender = self.sender()
        if checked:
            if sender is self.btn_mr:
                self.btn_mrs.setChecked(False)
                self._gender = "先生"
            else:
                self.btn_mr.setChecked(False)
                self._gender = "女士"
        else:
            if not self.btn_mr.isChecked() and not self.btn_mrs.isChecked():
                self._gender = None
        self._update_preview()

    def _on_key(self, key):
        p = self.pinyin_input
        cur = p.cursorPosition()
        txt = p.text()
        p.setText(txt[:cur] + key + txt[cur:])
        p.setCursorPosition(cur + len(key))
        p.setFocus()

    def _on_candidate(self, ch):
        """选中候选姓氏 → 替换拼音"""
        self.pinyin_input.clear()
        self.kb.hide_candidates()
        self._surname = ch
        self._update_preview()

    def _on_bs(self):
        # 优先退格拼音输入行；拼音为空才删姓氏
        if self.pinyin_input.text():
            self.pinyin_input.backspace()
        elif self._surname:
            self._surname = ""
            self._update_preview()

    def _on_clear(self):
        # 优先清空拼音行；拼音为空才清姓氏
        if self.pinyin_input.text():
            self.pinyin_input.clear()
            self.kb.hide_candidates()
        else:
            self._surname = ""
            self._update_preview()

    def _on_pinyin(self, text):
        text = text.lower().strip()
        if not text:
            self.kb.hide_candidates()
            return
        segs = text.split()
        cur = segs[-1] if segs else text
        cands = surname_candidates(cur)
        self.kb.show_candidates(cands)

    def _update_preview(self):
        s = self._surname
        g = self._gender or ""
        self.lbl_surname.setText(s)
        self.lbl_gender.setText(g)

    def _on_confirm(self):
        s = self._surname.strip()
        # 如果姓氏为空但拼音行有内容，尝试用拼音行内容
        if not s:
            s = self.pinyin_input.text().strip()
        if not s:
            self.pinyin_input.setFocus()
            return
        if not self._gender:
            # 闪烁提示选性别
            self.btn_mr.setStyleSheet(
                self.btn_mr.styleSheet().replace("#bbdefb", "#ef9a9a"))
            self.btn_mrs.setStyleSheet(
                self.btn_mrs.styleSheet().replace("#f8bbd0", "#ef9a9a"))
            return
        name = self.get_name()
        self.confirmed.emit(name)

    def get_name(self):
        """返回最终拼接的名字，如 张先生 或 李女士"""
        s = self._surname
        g = self._gender or ""
        return f"{s}{g}".strip()

    def keyPressEvent(self, event):
        """空格=选候选，Enter=确认"""
        focused = self.focusWidget()
        if focused is self.pinyin_input:
            if event.key() == Qt.Key_Space:
                txt = self.pinyin_input.text().strip()
                if txt:
                    segs = txt.split()
                    cur = segs[-1] if segs else txt
                    cands = surname_candidates(cur)
                    if cands:
                        self._on_candidate(cands[0])
                return
            elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
                txt = self.pinyin_input.text().strip()
                if txt:
                    self._surname = txt
                    self._update_preview()
                    self.pinyin_input.clear()
                    self.kb.hide_candidates()
                return
        elif event.key() == Qt.Key_Backspace:
            s = self._surname
            if s:
                self._surname = s[:-1] if len(s) > 1 else ""
                self._update_preview()
            return
        super().keyPressEvent(event)
