"""
金铲铲助手 - 阵容攻略悬浮窗 v2.0
S17星神赛季强势阵容完整攻略
纯Python + PyQt5，无需OCR依赖
"""

import sys
import os
import json
import logging
from pathlib import Path
from datetime import datetime

# PyQt5 for floating window
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QPushButton, QTextEdit,
                             QScrollArea, QListWidget, QListWidgetItem,
                             QComboBox, QLineEdit, QGroupBox, QFrame,
                             QSystemTrayIcon, QMenu, QAction, QSplitter)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QPoint, QSize, QSettings
from PyQt5.QtGui import QFont, QColor, QPalette, QIcon, QPainter, QBrush

# Configure logging
LOG_DIR = Path('logs')
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/app.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class CompositionData:
    """阵容数据管理"""
    
    def __init__(self, data_path='data/compositions.json'):
        self.data_path = data_path
        self.compositions = []
        self._load_data()
    
    def _load_data(self):
        """加载阵容数据"""
        try:
            if os.path.exists(self.data_path):
                with open(self.data_path, 'r', encoding='utf-8') as f:
                    self.compositions = json.load(f)
                logger.info(f"Loaded {len(self.compositions)} compositions")
            else:
                logger.warning("Compositions data not found")
        except Exception as e:
            logger.error(f"Failed to load compositions: {e}")
            self.compositions = []
    
    def get_all(self):
        """获取所有阵容"""
        return self.compositions
    
    def filter_by_rating(self, rating):
        """按评级筛选"""
        return [c for c in self.compositions if c.get('rating') == rating]
    
    def filter_by_tags(self, tags):
        """按标签筛选"""
        if not tags:
            return self.compositions
        result = []
        for comp in self.compositions:
            comp_tags = comp.get('tags', [])
            if any(tag in comp_tags for tag in tags):
                result.append(comp)
        return result
    
    def search(self, keyword):
        """搜索阵容"""
        keyword = keyword.lower()
        result = []
        for comp in self.compositions:
            if (keyword in comp.get('name', '').lower() or
                keyword in comp.get('summary', '').lower() or
                any(keyword in tag.lower() for tag in comp.get('tags', []))):
                result.append(comp)
        return result


class FloatingWindow(QMainWindow):
    """阵容攻略悬浮窗主界面"""
    
    def __init__(self):
        super().__init__()
        
        # 数据
        self.data = CompositionData()
        self.current_comp = None
        
        # 设置
        self.settings = QSettings('GoldenSpatula', 'StrategyGuide')
        self._load_window_state()
        
        # 初始化UI
        self.init_ui()
        self.init_tray()
        
        # 加载阵容列表
        self.refresh_composition_list()
        
        # 定时器
        self.timer = QTimer()
        self.timer.timeout.connect(self._auto_refresh)
        self.timer.start(60000)  # 每分钟检查一次
    
    def _load_window_state(self):
        """加载窗口状态"""
        geometry = self.settings.value('geometry')
        if geometry:
            self.restoreGeometry(geometry)
        else:
            self.setGeometry(100, 100, 750, 600)
    
    def _save_window_state(self):
        """保存窗口状态"""
        self.settings.setValue('geometry', self.saveGeometry())
    
    def init_ui(self):
        """初始化UI"""
        self.setWindowTitle("金铲铲助手 - S17阵容攻略")
        
        # 窗口属性
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMinimumWidth(650)
        self.setMinimumHeight(500)
        
        # 主容器
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 整体布局
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # 标题栏
        title_bar = self._create_title_bar()
        main_layout.addWidget(title_bar)
        
        # 内容区域
        content = QWidget()
        content.setStyleSheet("""
            QWidget {
                background: rgba(15, 15, 25, 0.97);
                border-radius: 0 0 12px 12px;
            }
        """)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(10, 10, 10, 10)
        content_layout.setSpacing(10)
        
        # 搜索栏
        search_bar = self._create_search_bar()
        content_layout.addWidget(search_bar)
        
        # 主内容区域 - 左侧列表 + 右侧详情
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(2)
        splitter.setStyleSheet("""
            QSplitter::handle {
                background: #333;
            }
        """)
        
        # 左侧阵容列表
        left_panel = self._create_left_panel()
        splitter.addWidget(left_panel)
        splitter.setStretchFactor(0, 2)
        
        # 右侧详情
        right_panel = self._create_right_panel()
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(1, 5)
        
        content_layout.addWidget(splitter)
        main_layout.addWidget(content)
    
    def _create_title_bar(self):
        """创建标题栏"""
        title_bar = QWidget()
        title_bar.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, 
                    stop:0 #1a1a2e, stop:0.5 #16213e, stop:1 #1a1a2e);
                border-radius: 12px 12px 0 0;
            }
        """)
        title_bar.setFixedHeight(38)
        
        layout = QHBoxLayout(title_bar)
        layout.setContentsMargins(15, 0, 10, 0)
        
        # 拖动区域
        self.drag_position = None
        
        # 标题
        title = QLabel(" 金铲铲助手 - S17星神赛季阵容攻略")
        title.setStyleSheet("""
            color: #ffd700; 
            font-weight: bold; 
            font-size: 14px;
            font-family: Microsoft YaHei;
        """)
        layout.addWidget(title)
        
        layout.addStretch()
        
        # 快捷键提示
        hint = QLabel("F11显隐 | 拖动移动")
        hint.setStyleSheet("color: #666; font-size: 10px;")
        layout.addWidget(hint)
        
        # 按钮
        btn_style = """
            QPushButton {
                background: transparent;
                color: #fff;
                border: none;
                padding: 5px 12px;
                font-size: 16px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background: rgba(255,255,255,0.1);
            }
        """
        
        self.min_btn = QPushButton("-")
        self.min_btn.setStyleSheet(btn_style)
        self.min_btn.clicked.connect(self.showMinimized)
        layout.addWidget(self.min_btn)
        
        self.close_btn = QPushButton("x")
        self.close_btn.setStyleSheet(btn_style)
        self.close_btn.clicked.connect(self.hide)
        layout.addWidget(self.close_btn)
        
        return title_bar
    
    def _create_search_bar(self):
        """创建搜索栏"""
        search_widget = QWidget()
        search_widget.setStyleSheet("""
            QWidget {
                background: rgba(30, 30, 50, 0.8);
                border-radius: 8px;
                padding: 8px;
            }
        """)
        layout = QHBoxLayout(search_widget)
        layout.setContentsMargins(5, 0, 5, 0)
        
        # 搜索框
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索阵容名称、羁绊或标签...")
        self.search_input.setStyleSheet("""
            QLineEdit {
                background: rgba(20, 20, 40, 0.9);
                border: 1px solid #444;
                border-radius: 5px;
                padding: 6px 10px;
                color: #fff;
                font-size: 13px;
            }
            QLineEdit:focus {
                border: 1px solid #ffd700;
            }
        """)
        self.search_input.textChanged.connect(self.on_search_changed)
        layout.addWidget(self.search_input, 3)
        
        # 评级筛选
        self.rating_combo = QComboBox()
        self.rating_combo.addItems(["全部", "T0", "T1", "T2"])
        self.rating_combo.setStyleSheet("""
            QComboBox {
                background: rgba(20, 20, 40, 0.9);
                border: 1px solid #444;
                border-radius: 5px;
                padding: 6px 10px;
                color: #fff;
                font-size: 13px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #888;
            }
        """)
        self.rating_combo.currentTextChanged.connect(self.on_filter_changed)
        layout.addWidget(self.rating_combo, 1)
        
        # 标签筛选
        self.tag_combo = QComboBox()
        self.tag_combo.addItems(["全部", "赌狗", "运营", "九五", "狙神", "暗星", "法系", "物理"])
        self.tag_combo.setStyleSheet(self.rating_combo.styleSheet())
        self.tag_combo.currentTextChanged.connect(self.on_filter_changed)
        layout.addWidget(self.tag_combo, 1)
        
        return search_widget
    
    def _create_left_panel(self):
        """创建左侧阵容列表面板"""
        panel = QWidget()
        panel.setStyleSheet("""
            QWidget {
                background: rgba(25, 25, 45, 0.95);
                border-radius: 8px;
            }
        """)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 8, 8, 8)
        
        # 标题
        header = QLabel(" 阵容列表")
        header.setStyleSheet("""
            color: #ffd700;
            font-weight: bold;
            font-size: 13px;
            padding: 5px;
        """)
        layout.addWidget(header)
        
        # 阵容列表
        self.comp_list = QListWidget()
        self.comp_list.setStyleSheet("""
            QListWidget {
                background: transparent;
                border: none;
                outline: none;
            }
            QListWidget::item {
                padding: 10px 8px;
                margin: 3px 0;
                border-radius: 6px;
                background: rgba(40, 40, 70, 0.6);
                color: #ddd;
                font-size: 13px;
            }
            QListWidget::item:hover {
                background: rgba(60, 60, 100, 0.8);
            }
            QListWidget::item:selected {
                background: rgba(255, 215, 0, 0.25);
                color: #ffd700;
                border-left: 3px solid #ffd700;
            }
        """)
        self.comp_list.itemClicked.connect(self.on_comp_selected)
        layout.addWidget(self.comp_list)
        
        return panel
    
    def _create_right_panel(self):
        """创建右侧阵容详情面板"""
        panel = QWidget()
        panel.setStyleSheet("""
            QWidget {
                background: rgba(20, 20, 40, 0.95);
                border-radius: 8px;
            }
        """)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(8)
        
        # 滚动区域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: rgba(50, 50, 80, 0.5);
                width: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: rgba(100, 100, 150, 0.8);
                border-radius: 4px;
            }
        """)
        
        # 详情内容
        self.detail_widget = QWidget()
        self.detail_layout = QVBoxLayout(self.detail_widget)
        self.detail_layout.setSpacing(12)
        
        # 初始化空状态
        self._show_empty_state()
        
        scroll.setWidget(self.detail_widget)
        layout.addWidget(scroll)
        
        return panel
    
    def _show_empty_state(self):
        """显示空状态"""
        # 清空现有内容
        while self.detail_layout.count():
            item = self.detail_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        empty = QLabel("👈 点击左侧阵容查看详情")
        empty.setStyleSheet("""
            color: #666;
            font-size: 16px;
            padding: 50px;
            alignment: center;
        """)
        self.detail_layout.addWidget(empty)
        self.detail_layout.addStretch()
    
    def refresh_composition_list(self):
        """刷新阵容列表"""
        self.comp_list.clear()
        
        # 获取筛选条件
        rating = self.rating_combo.currentText()
        tag = self.tag_combo.currentText()
        keyword = self.search_input.text()
        
        # 获取数据
        comps = self.data.get_all()
        
        # 应用筛选
        if rating != "全部":
            comps = [c for c in comps if c.get('rating') == rating]
        if tag != "全部":
            comps = [c for c in comps if tag in c.get('tags', [])]
        if keyword:
            kw = keyword.lower()
            comps = [c for c in comps if 
                     kw in c.get('name', '').lower() or
                     kw in c.get('summary', '').lower() or
                     any(kw in t.lower() for t in c.get('tags', []))]
        
        # 排序 - T0优先
        comps.sort(key=lambda x: (0 if x.get('rating') == 'T0' else 1 if x.get('rating') == 'T1' else 2))
        
        # 添加到列表
        for comp in comps:
            rating = comp.get('rating', '')
            name = comp.get('name', '')
            rating_color = {'T0': '#ff4757', 'T1': '#ffa502', 'T2': '#2ed573'}.get(rating, '#888')
            
            item = QListWidgetItem(f"  {rating}  {name}")
            item.setData(Qt.UserRole, comp.get('id'))
            
            # 设置样式
            item.setForeground(QColor('#ddd'))
            
            self.comp_list.addItem(item)
    
    def on_search_changed(self, text):
        """搜索变化"""
        self.refresh_composition_list()
    
    def on_filter_changed(self):
        """筛选变化"""
        self.refresh_composition_list()
    
    def on_comp_selected(self, item):
        """阵容选中"""
        comp_id = item.data(Qt.UserRole)
        
        # 查找阵容数据
        for comp in self.data.get_all():
            if comp.get('id') == comp_id:
                self.current_comp = comp
                self._show_comp_detail(comp)
                break
    
    def _show_comp_detail(self, comp):
        """显示阵容详情"""
        # 清空现有内容
        while self.detail_layout.count():
            item = self.detail_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # 基础样式
        title_style = "color: #ffd700; font-weight: bold; font-size: 18px;"
        section_style = "color: #87ceeb; font-weight: bold; font-size: 13px; padding: 5px 0;"
        text_style = "color: #ccc; font-size: 12px; line-height: 1.6;"
        
        # === 标题区域 ===
        title_widget = QWidget()
        title_layout = QHBoxLayout(title_widget)
        title_layout.setContentsMargins(0, 0, 0, 10)
        
        rating = comp.get('rating', '')
        rating_bg = {'T0': '#ff4757', 'T1': '#ffa502', 'T2': '#2ed573'}.get(rating, '#888')
        
        rating_label = QLabel(f"  {rating}  ")
        rating_label.setStyleSheet(f"""
            background: {rating_bg};
            color: white;
            padding: 4px 12px;
            border-radius: 4px;
            font-weight: bold;
        """)
        title_layout.addWidget(rating_label)
        
        name_label = QLabel(comp.get('name', ''))
        name_label.setStyleSheet(title_style)
        title_layout.addWidget(name_label)
        
        title_layout.addStretch()
        self.detail_layout.addWidget(title_widget)
        
        # === 简介 ===
        summary = QLabel(comp.get('summary', ''))
        summary.setStyleSheet(text_style)
        summary.setWordWrap(True)
        self.detail_layout.addWidget(summary)
        
        # === 标签 ===
        tags = comp.get('tags', [])
        tags_widget = QWidget()
        tags_layout = QHBoxLayout(tags_widget)
        tags_layout.setContentsMargins(0, 5, 0, 5)
        for tag in tags:
            tag_label = QLabel(tag)
            tag_label.setStyleSheet("""
                background: rgba(100, 100, 150, 0.4);
                color: #aaa;
                padding: 3px 10px;
                border-radius: 3px;
                font-size: 11px;
            """)
            tags_layout.addWidget(tag_label)
        tags_layout.addStretch()
        self.detail_layout.addWidget(tags_widget)
        
        # === 分割线 ===
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background: #333;")
        self.detail_layout.addWidget(line)
        
        # === 棋子列表 ===
        self._add_section("最终成型棋子", self._create_units_section(comp), text_style, section_style)
        
        # === 核心羁绊 ===
        bonds = comp.get('core_bonds', [])
        if bonds:
            bonds_text = " | ".join(bonds)
            bonds_label = QLabel(bonds_text)
            bonds_label.setStyleSheet("""
                color: #dda0dd;
                font-size: 13px;
                font-weight: bold;
                padding: 8px;
                background: rgba(100, 50, 150, 0.2);
                border-radius: 6px;
            """)
            self._add_section("核心羁绊", bonds_label, text_style, section_style)
        
        # === 装备分配 ===
        equipment = comp.get('equipment', [])
        if equipment:
            self._add_section("装备分配", self._create_equipment_section(equipment), text_style, section_style)
        
        # === 站位建议 ===
        positioning = comp.get('positioning', {})
        if positioning:
            self._add_section("站位建议", self._create_positioning_section(positioning), text_style, section_style)
        
        # === 过渡阵容 ===
        transition = comp.get('transition', {})
        if transition:
            self._add_section("过渡思路", self._create_transition_section(transition), text_style, section_style)
        
        # === 运营节奏 ===
        timing = comp.get('timing', [])
        if timing:
            self._add_section("运营节奏", self._create_timing_section(timing), text_style, section_style)
        
        # === 小贴士 ===
        tips = comp.get('tips', '')
        if tips:
            tips_label = QLabel(f"💡 {tips}")
            tips_label.setStyleSheet("""
                color: #ffa502;
                font-size: 12px;
                padding: 10px;
                background: rgba(255, 165, 0, 0.1);
                border-radius: 6px;
                border-left: 3px solid #ffa502;
            """)
            tips_label.setWordWrap(True)
            self._add_section("", tips_label, text_style, section_style)
        
        self.detail_layout.addStretch()
    
    def _add_section(self, title, content, text_style, section_style):
        """添加一个区域"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(5)
        
        if title:
            title_label = QLabel(title)
            title_label.setStyleSheet(section_style)
            layout.addWidget(title_label)
        
        layout.addWidget(content)
        self.detail_layout.addWidget(widget)
    
    def _create_units_section(self, comp):
        """创建棋子区域"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(4)
        
        units = comp.get('core_units', [])
        
        # 分成前排和后排
        front = [u for u in units if '前排' in u.get('position', '') or '主坦' in u.get('position', '')]
        back = [u for u in units if '后排' in u.get('position', '') or '输出' in u.get('position', '') or '辅助' in u.get('position', '') or '控制' in u.get('position', '')]
        others = [u for u in units if u not in front and u not in back]
        
        def create_unit_label(unit):
            cost = unit.get('cost', 1)
            cost_stars = '⭐' * min(cost, 5)
            name = unit.get('name', '')
            pos = unit.get('position', '')
            return f"{name} <span style='color:#888'>({cost_stars} | {pos})</span>"
        
        if front:
            front_widget = QWidget()
            front_layout = QHBoxLayout(front_widget)
            front_layout.setContentsMargins(0, 0, 0, 0)
            front_label = QLabel("前排:")
            front_label.setStyleSheet("color: #ff6b6b; font-size: 12px; min-width: 45px;")
            front_layout.addWidget(front_label)
            for u in front:
                label = QLabel(create_unit_label(u))
                label.setStyleSheet("font-size: 12px;")
                front_layout.addWidget(label)
                front_layout.addSpacing(10)
            front_layout.addStretch()
            layout.addWidget(front_widget)
        
        if back:
            back_widget = QWidget()
            back_layout = QHBoxLayout(back_widget)
            back_layout.setContentsMargins(0, 0, 0, 0)
            back_label = QLabel("后排:")
            back_label.setStyleSheet("color: #87ceeb; font-size: 12px; min-width: 45px;")
            back_layout.addWidget(back_label)
            for u in back:
                label = QLabel(create_unit_label(u))
                label.setStyleSheet("font-size: 12px;")
                back_layout.addWidget(label)
                back_layout.addSpacing(10)
            back_layout.addStretch()
            layout.addWidget(back_widget)
        
        if others:
            for u in others:
                row = QWidget()
                row_layout = QHBoxLayout(row)
                row_layout.setContentsMargins(0, 0, 0, 0)
                row_layout.addWidget(QLabel("    "))
                label = QLabel(create_unit_label(u))
                label.setStyleSheet("font-size: 12px;")
                row_layout.addWidget(label)
                row_layout.addStretch()
                layout.addWidget(row)
        
        return widget
    
    def _create_equipment_section(self, equipment):
        """创建装备区域"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(6)
        
        for eq in equipment:
            eq_widget = QWidget()
            eq_widget.setStyleSheet("""
                background: rgba(50, 50, 80, 0.4);
                border-radius: 6px;
                padding: 8px 10px;
            """)
            eq_layout = QVBoxLayout(eq_widget)
            eq_layout.setSpacing(3)
            
            # 角色
            role = eq.get('role', '')
            role_label = QLabel(f"【{role}】")
            role_color = '#ffd700' if '主C' in role else '#87ceeb' if '副C' in role else '#aaa'
            role_label.setStyleSheet(f"color: {role_color}; font-weight: bold; font-size: 12px;")
            eq_layout.addWidget(role_label)
            
            # 装备
            items = eq.get('items', [])
            items_text = " + ".join(items)
            items_label = QLabel(f"⚔️ {items_text}")
            items_label.setStyleSheet("color: #ccc; font-size: 12px;")
            eq_layout.addWidget(items_label)
            
            # 备注
            note = eq.get('note', '')
            if note:
                note_label = QLabel(f"<span style='color:#888'>{note}</span>")
                note_label.setStyleSheet("font-size: 11px;")
                eq_layout.addWidget(note_label)
            
            layout.addWidget(eq_widget)
        
        return widget
    
    def _create_positioning_section(self, positioning):
        """创建站位区域"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(5)
        
        front = positioning.get('front', '')
        back = positioning.get('back', '')
        tips = positioning.get('tips', '')
        
        if front:
            front_label = QLabel(f"前排: {front}")
            front_label.setStyleSheet("color: #ff6b6b; font-size: 12px;")
            layout.addWidget(front_label)
        
        if back:
            back_label = QLabel(f"后排: {back}")
            back_label.setStyleSheet("color: #87ceeb; font-size: 12px;")
            layout.addWidget(back_label)
        
        if tips:
            tips_label = QLabel(f"技巧: {tips}")
            tips_label.setStyleSheet("color: #ffa502; font-size: 12px; padding-top: 5px;")
            layout.addWidget(tips_label)
        
        return widget
    
    def _create_transition_section(self, transition):
        """创建过渡区域"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(5)
        
        early = transition.get('early', '')
        mid = transition.get('mid', '')
        
        if early:
            early_label = QLabel(f"前期: {early}")
            early_label.setStyleSheet("color: #aaa; font-size: 12px;")
            layout.addWidget(early_label)
        
        if mid:
            mid_label = QLabel(f"中期: {mid}")
            mid_label.setStyleSheet("color: #aaa; font-size: 12px;")
            layout.addWidget(mid_label)
        
        return widget
    
    def _create_timing_section(self, timing):
        """创建运营节奏区域"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(6)
        
        for t in timing:
            stage = t.get('stage', '')
            action = t.get('action', '')
            
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(10)
            
            stage_label = QLabel(stage)
            stage_label.setStyleSheet("""
                background: rgba(100, 100, 150, 0.4);
                color: #ffd700;
                padding: 4px 10px;
                border-radius: 4px;
                font-weight: bold;
                font-size: 12px;
                min-width: 60px;
            """)
            row_layout.addWidget(stage_label)
            
            action_label = QLabel(action)
            action_label.setStyleSheet("color: #ccc; font-size: 12px;")
            action_label.setWordWrap(True)
            row_layout.addWidget(action_label)
            
            layout.addWidget(row)
        
        return widget
    
    def init_tray(self):
        """初始化系统托盘"""
        self.tray = QSystemTrayIcon(self)
        self.tray.setToolTip("金铲铲助手 - S17阵容攻略")
        
        # 创建菜单
        menu = QMenu()
        menu.addAction("显示窗口", self.show)
        menu.addSeparator()
        menu.addAction("退出", self.close)
        
        self.tray.setContextMenu(menu)
        self.tray.show()
    
    def _auto_refresh(self):
        """自动刷新"""
        pass  # 可扩展为检查版本更新等
    
    def toggle_visibility(self):
        """切换可见性"""
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.activateWindow()
    
    def closeEvent(self, event):
        """关闭事件"""
        self._save_window_state()
        event.ignore()
        self.hide()
    
    def mousePressEvent(self, event):
        """鼠标按下"""
        if event.button() == Qt.LeftButton:
            self.drag_position = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
    
    def mouseMoveEvent(self, event):
        """鼠标移动"""
        if event.buttons() == Qt.LeftButton and self.drag_position:
            self.move(event.globalPos() - self.drag_position)
            event.accept()
    
    def mouseDoubleClickEvent(self, event):
        """双击标题栏最小化"""
        if event.pos().y() < 40:
            self.showMinimized()


def main():
    """主函数"""
    app = QApplication(sys.argv)
    
    # 全局样式
    app.setStyleSheet("""
        QToolTip {
            background: rgba(30, 30, 50, 0.95);
            color: #ffd700;
            border: 1px solid #ffd700;
            padding: 5px;
            border-radius: 5px;
        }
    """)
    
    # 创建窗口
    window = FloatingWindow()
    window.show()
    
    # 注册快捷键
    from ctypes import windll
    
    def toggle_visibility():
        window.toggle_visibility()
    
    # 简单的F11快捷键处理
    from PyQt5.QtWidgets import QShortcut
    from PyQt5.QtGui import QKeySequence
    
    shortcut = QShortcut(QKeySequence("F11"), window)
    shortcut.activated.connect(toggle_visibility)
    
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
