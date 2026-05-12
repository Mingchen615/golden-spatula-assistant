"""
金铲铲助手 - 金铲铲之战AI辅助工具 v1.1
Screen recognition + Team composition recommendation
适配腾讯手游助手窗口
"""

import sys
import os
import time
import json
import logging
import threading
import ctypes
from pathlib import Path
from datetime import datetime

import cv2
import numpy as np
from PIL import Image
import pytesseract

# PyQt5 for floating window
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QPushButton, QTextEdit,
                             QScrollArea, QTabWidget, QComboBox, QCheckBox,
                             QGroupBox, QSystemTrayIcon, QMenu, QAction,
                             QMessageBox, QSlider, QListWidget, QListWidgetItem,
                             QProgressBar)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QThread, QPoint, QSize, QSettings
from PyQt5.QtGui import QIcon, QFont, QPainter, QColor, QPen, QCursor

# Windows API for window control
import win32gui
import win32ui
import win32con
import win32api
import win32com.client
from ctypes import windll, Structure, c_long, byref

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


# Global hotkey support
class HotkeyManager:
    """全局快捷键管理器"""
    
    def __init__(self):
        self.hotkeys = {}
        self.callbacks = {}
        self.next_id = 1
        self.running = False
        self.thread = None
        
        # Constants
        self.MOD_ALT = 0x0001
        self.MOD_CONTROL = 0x0002
        self.MOD_SHIFT = 0x0004
        self.MOD_WIN = 0x0008
        self.MOD_NOREPEAT = 0x4000
        
        self.WM_HOTKEY = 0x0312
        
    def register(self, key, modifiers, callback):
        """注册快捷键"""
        vk = self._get_vk(key)
        if vk is None:
            return False
            
        hid = self.next_id
        self.next_id += 1
        
        mod = 0
        if modifiers.get('ctrl'):
            mod |= self.MOD_CONTROL
        if modifiers.get('alt'):
            mod |= self.MOD_ALT
        if modifiers.get('shift'):
            mod |= self.MOD_SHIFT
        if modifiers.get('win'):
            mod |= self.MOD_WIN
        mod |= self.MOD_NOREPEAT
        
        try:
            if ctypes.windll.user32.RegisterHotKey(None, hid, mod, vk):
                self.hotkeys[hid] = (vk, mod)
                self.callbacks[hid] = callback
                logger.info(f"Registered hotkey {hid}: {modifiers}+{key}")
                return True
        except Exception as e:
            logger.error(f"Failed to register hotkey: {e}")
        return False
    
    def _get_vk(self, key):
        """获取虚拟键码"""
        vk_map = {
            'F1': 0x70, 'F2': 0x71, 'F3': 0x72, 'F4': 0x73,
            'F5': 0x74, 'F6': 0x75, 'F7': 0x76, 'F8': 0x77,
            'F9': 0x78, 'F10': 0x79, 'F11': 0x7A, 'F12': 0x7B,
            'A': 0x41, 'B': 0x42, 'C': 0x43, 'D': 0x44, 'E': 0x45,
            'F': 0x46, 'G': 0x47, 'H': 0x48, 'I': 0x49, 'J': 0x4A,
            'K': 0x4B, 'L': 0x4C, 'M': 0x4D, 'N': 0x4E, 'O': 0x4F,
            'P': 0x50, 'Q': 0x51, 'R': 0x52, 'S': 0x53, 'T': 0x54,
            'U': 0x55, 'V': 0x56, 'W': 0x57, 'X': 0x58, 'Y': 0x59, 'Z': 0x5A,
            '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
            '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
        }
        return vk_map.get(key.upper())
    
    def unregister_all(self):
        """注销所有快捷键"""
        for hid in self.hotkeys:
            try:
                ctypes.windll.user32.UnregisterHotKey(None, hid)
            except:
                pass
        self.hotkeys.clear()
        self.callbacks.clear()


class WindowCapture:
    """窗口截图模块 - 适配腾讯手游助手"""
    
    def __init__(self, window_title=None):
        self.hwnd = None
        self.window_title = window_title
        self.scale = 1.0
        self.border_left = 0
        self.border_top = 0
        self._find_window()
    
    def _find_window(self):
        """查找腾讯手游助手窗口"""
        if self.window_title:
            self.hwnd = win32gui.FindWindow(None, self.window_title)
        else:
            # 自动查找
            targets = [
                '腾讯手游助手',
                'GameCharacter',
                '天天模拟器',
                '雷电模拟器',
                'MuMu模拟器',
                '夜神模拟器',
                '逍遥模拟器',
                'BlueStacks'
            ]
            for title in targets:
                try:
                    self.hwnd = win32gui.FindWindow(None, title)
                    if self.hwnd:
                        self.window_title = title
                        logger.info(f"Found window: {title}")
                        break
                except:
                    continue
        
        if not self.hwnd:
            logger.warning("Game window not found!")
    
    def capture(self, region=None):
        """截取窗口或指定区域"""
        if not self.hwnd:
            self._find_window()
            if not self.hwnd:
                return None
        
        try:
            # 获取窗口位置
            left, top, right, bottom = win32gui.GetWindowRect(self.hwnd)
            width = right - left
            height = bottom - top
            
            # 创建兼容DC
            hWndDC = win32gui.GetWindowDC(self.hwnd)
            mfcDC = win32ui.CreateDCFromHandle(hWndDC)
            saveDC = mfcDC.CreateCompatibleDC()
            
            # 创建位图
            saveBitMap = win32ui.CreateBitmap()
            saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
            saveDC.SelectObject(saveBitMap)
            
            # 复制像素
            saveDC.BitBlt((0, 0), (width, height), mfcDC, (0, 0), win32con.SRCCOPY)
            
            # 获取位图信息
            bmpinfo = saveBitMap.GetInfo()
            bmpstr = saveBitMap.GetBitmapBits(True)
            
            # 转换为PIL Image
            img = Image.frombuffer(
                'RGB', 
                (bmpinfo['bmWidth'], bmpinfo['bmHeight']), 
                bmpstr, 'raw', 'BGRX', 0, 1
            )
            
            # 释放资源
            win32gui.DeleteObject(saveBitMap.GetHandle())
            saveDC.DeleteDC()
            mfcDC.DeleteDC()
            win32gui.ReleaseDC(self.hwnd, hWndDC)
            
            # 裁剪指定区域
            if region:
                x, y, w, h = region
                img = img.crop((x, y, x + w, y + h))
            
            return np.array(img)
            
        except Exception as e:
            logger.error(f"Capture failed: {e}")
            return None
    
    def get_window_rect(self):
        """获取窗口矩形"""
        if self.hwnd:
            return win32gui.GetWindowRect(self.hwnd)
        return None
    
    def refresh_window(self):
        """刷新窗口句柄"""
        self.hwnd = None
        self._find_window()
    
    def bring_to_front(self):
        """将窗口置于前台"""
        if self.hwnd:
            try:
                win32gui.SetForegroundWindow(self.hwnd)
                win32gui.ShowWindow(self.hwnd, 9)  # SW_RESTORE
            except Exception as e:
                logger.error(f"Failed to bring window to front: {e}")


class OCRProcessor:
    """OCR文字识别模块"""
    
    def __init__(self):
        self.config = '--psm 7 --oem 3'
    
    def recognize_gold(self, image):
        """识别金币数量"""
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
            text = pytesseract.image_to_string(binary, config='--psm 8 digits')
            text = ''.join(filter(str.isdigit, text))
            if text:
                return int(text[:4])
            return 0
        except Exception as e:
            logger.debug(f"Gold OCR failed: {e}")
            return 0
    
    def recognize_level(self, image):
        """识别玩家等级"""
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
            text = pytesseract.image_to_string(binary, config='--psm 8 digits')
            text = ''.join(filter(str.isdigit, text))
            if text:
                return int(text[:2])
            return 1
        except:
            return 1
    
    def recognize_text(self, image, config='--psm 7'):
        """通用文字识别"""
        try:
            return pytesseract.image_to_string(image, config=config)
        except Exception as e:
            logger.debug(f"OCR failed: {e}")
            return ""


class GameState:
    """游戏状态"""
    
    def __init__(self):
        self.gold = 0
        self.level = 1
        self.champions = []
        self.board = []
        self.items = []
        self.round = 1
        self.stage = "PVP"
        self.traits = {}
        self.last_update = None
    
    def update(self, gold=None, level=None, champions=None, traits=None):
        """更新状态"""
        if gold is not None:
            self.gold = gold
        if level is not None:
            self.level = level
        if champions is not None:
            self.champions = champions
        if traits is not None:
            self.traits = traits
        self.last_update = datetime.now()


class TeamRecommender:
    """阵容推荐引擎"""
    
    def __init__(self, data_path='data/compositions.json'):
        self.data_path = data_path
        self.compositions = []
        self._load_compositions()
    
    def _load_compositions(self):
        """加载阵容数据"""
        try:
            if os.path.exists(self.data_path):
                with open(self.data_path, 'r', encoding='utf-8') as f:
                    self.compositions = json.load(f)
                logger.info(f"Loaded {len(self.compositions)} compositions")
            else:
                self._create_default_compositions()
        except Exception as e:
            logger.warning(f"Failed to load compositions: {e}")
            self._create_default_compositions()
    
    def _create_default_compositions(self):
        """创建默认阵容"""
        self.compositions = [
            {
                "name": "6法星神",
                "level": 8,
                "min_level": 6,
                "core_units": ["卡萨丁", "弗拉基米尔", "佐伊", "辛德拉", "阿狸", "维克兹"],
                "traits": {"星神": 6, "法师": 6},
                "items": ["蓝霸符", "帽子", "法爆"],
                "carry": "佐伊",
                "tank": "卡萨丁",
                "rating": 9,
                "difficulty": "medium",
                "tips": "法师过渡平滑，后期转星神法"
            },
            {
                "name": "4斗2枪",
                "level": 8,
                "min_level": 5,
                "core_units": ["蔚", "挖掘机", "机器人", "狼人", "EZ", "琴女"],
                "traits": {"星神": 4, "斗士": 4, "强袭枪手": 2},
                "items": ["死亡之舞", "泰坦", "春哥"],
                "carry": "EZ",
                "tank": "蔚",
                "rating": 8,
                "difficulty": "easy",
                "tips": "斗士过渡，速8找EZ"
            },
            {
                "name": "4刺星神",
                "level": 7,
                "min_level": 5,
                "core_units": ["梦魇", "皎月", "卡特琳娜", "艾克", "泰隆"],
                "traits": {"星神": 4, "刺客": 4},
                "items": ["火炮", "无尽", "轻语"],
                "carry": "梦魇",
                "tank": "皎月",
                "rating": 8,
                "difficulty": "medium",
                "tips": "刺客爆发高"
            },
            {
                "name": "3狙宇航",
                "level": 8,
                "min_level": 6,
                "core_units": ["寒冰", "烬", "女警", "纳尔", "泰坦", "猴子"],
                "traits": {"宇航员": 3, "狙神": 3, "重装": 2},
                "items": ["羊刀", "破败", "分裂弓"],
                "carry": "寒冰",
                "tank": "纳尔",
                "rating": 8,
                "difficulty": "easy",
                "tips": "狙神配合宇航员射程"
            },
            {
                "name": "赌狗VN",
                "level": 6,
                "min_level": 3,
                "core_units": ["VN", "韦鲁斯", "艾希", "卡尔玛", "璐璐", "琴女"],
                "traits": {"暗星": 4, "狙神": 2, "仙术师": 2},
                "items": ["羊刀", "分裂弓", "水银"],
                "carry": "VN",
                "tank": "璐璐",
                "rating": 7,
                "difficulty": "hard",
                "tips": "6人口搜3星VN"
            }
        ]
    
    def recommend(self, game_state):
        """基于当前游戏状态推荐阵容"""
        if not self.compositions:
            return []
        
        available = []
        for comp in self.compositions:
            min_level = comp.get("min_level", 1)
            if game_state.level >= min_level:
                score = comp.get("rating", 5)
                # 金币足够时优先推荐
                if game_state.gold >= 50:
                    score += 2
                # 难度权重
                diff_map = {"easy": 1, "medium": 0, "hard": -1}
                score += diff_map.get(comp.get("difficulty", "medium"), 0)
                available.append((comp, score))
        
        available.sort(key=lambda x: x[1], reverse=True)
        return [comp for comp, _ in available[:5]]
    
    def get_composition_detail(self, name):
        """获取阵容详情"""
        for comp in self.compositions:
            if comp["name"] == name:
                return comp
        return None


class FloatingWindow(QMainWindow):
    """悬浮窗主界面"""
    
    toggle_monitoring_signal = pyqtSignal()
    refresh_signal = pyqtSignal()
    
    # UI区域百分比坐标定义 (适用于腾讯手游助手窗口，分辨率约1588x948)
    UI_REGIONS = {
        'gold': {'x': 0.72, 'y': 0.88, 'w': 0.06, 'h': 0.05},        # 底部金币
        'level': {'x': 0.42, 'y': 0.88, 'w': 0.04, 'h': 0.04},      # 底部等级
        'stage': {'x': 0.46, 'y': 0.02, 'w': 0.08, 'h': 0.04},      # 顶部阶段
        'shop': {'x': 0.20, 'y': 0.82, 'w': 0.60, 'h': 0.15},       # 底部商店区域
        'synergies': {'x': 0.01, 'y': 0.15, 'w': 0.12, 'h': 0.50},  # 左侧羁绊
        'health': {'x': 0.01, 'y': 0.05, 'w': 0.06, 'h': 0.04},     # 左上角生命值
        'board': {'x': 0.20, 'y': 0.30, 'w': 0.60, 'h': 0.50},      # 中央棋盘
    }
    
    # 羁绊关键词映射（用于识别当前羁绊）
    TRAIT_KEYWORDS = {
        '星神': ['星神', '星神'],
        '法师': ['法师', '大魔法师'],
        '刺客': ['刺客'],
        '斗士': ['斗士', '斗士'],
        '枪手': ['枪手', '强袭枪手'],
        '狙神': ['狙神'],
        '宇航员': ['宇航员'],
        '重装': ['重装', '重装战士'],
        '剑士': ['剑士'],
        '未来战士': ['未来战士'],
        '暗星': ['暗星'],
        '圣光': ['圣光', '圣光卫士'],
        '破败': ['破败', '破败军团'],
        '福星': ['福星'],
        '银河魔装': ['银河魔装', '魔装机神'],
        '游侠': ['游侠'],
        '秘术师': ['秘术师', '仙术师'],
        '挑战者': ['挑战者'],
        '神谕者': ['神谕者', '织命人'],
        '狂战士': ['狂战士'],
        '海魔人': ['海魔人'],
        '新星特攻队': ['新星特攻队'],
    }
    
    def __init__(self):
        super().__init__()
        self.capture = WindowCapture()
        self.ocr = OCRProcessor()
        self.recommender = TeamRecommender()
        self.game_state = GameState()
        self.hotkey_manager = HotkeyManager()
        
        # 监控状态
        self.monitoring = False
        self.monitor_thread = None
        self.monitor_interval = 2
        
        # 设置
        self.settings = QSettings('GoldenSpatula', 'Assistant')
        
        # 初始化UI
        self.init_ui()
        self.init_hotkeys()
        
        # 定时器
        self.timer = QTimer()
        self.timer.timeout.connect(self._update_game_display)
        self.timer.start(2000)
        
        # 托盘图标
        self.init_tray()
    
    def init_ui(self):
        """初始化UI"""
        self.setWindowTitle("金铲铲助手 v1.1")
        self.setGeometry(100, 100, 380, 650)
        
        # 窗口属性
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        # 主容器
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(5, 5, 5, 5)
        
        # 标题栏
        title_bar = self._create_title_bar()
        layout.addWidget(title_bar)
        
        # 内容区域
        content = QWidget()
        content.setStyleSheet("""
            QWidget {
                background: rgba(20, 20, 40, 0.95);
                border-radius: 0 0 10px 10px;
            }
        """)
        content_layout = QVBoxLayout(content)
        
        # 标签页
        self.tabs = QTabWidget()
        self.tabs.addTab(self._create_overview_tab(), "总览")
        self.tabs.addTab(self._create_compositions_tab(), "阵容")
        self.tabs.addTab(self._create_settings_tab(), "设置")
        content_layout.addWidget(self.tabs)
        
        layout.addWidget(content)
        
        # 状态栏
        self.status_label = QLabel("Window not found")
        self.status_label.setStyleSheet("""
            QLabel {
                background: #1a1a2e;
                color: #ff6b6b;
                padding: 5px;
                border-radius: 5px;
                font-size: 12px;
            }
        """)
        layout.addWidget(self.status_label)
    
    def _create_title_bar(self):
        """创建标题栏"""
        title_bar = QWidget()
        title_bar.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, 
                    stop:0 #1a1a2e, stop:1 #16213e);
                border-radius: 10px 10px 0 0;
            }
        """)
        title_bar.setFixedHeight(35)
        
        layout = QHBoxLayout(title_bar)
        layout.setContentsMargins(10, 5, 5, 5)
        
        # 标题
        title = QLabel(" 金铲铲助手 S17")
        title.setStyleSheet("""
            color: #ffd700; 
            font-weight: bold; 
            font-size: 13px;
            font-family: Microsoft YaHei;
        """)
        layout.addWidget(title)
        
        layout.addStretch()
        
        # 快捷键提示
        hint = QLabel("F9:开始/停止  F10:刷新  F11:显隐")
        hint.setStyleSheet("color: #666; font-size: 10px;")
        layout.addWidget(hint)
        
        # 按钮
        btn_style = """
            QPushButton {
                background: transparent;
                color: #fff;
                border: none;
                padding: 5px 10px;
                font-size: 16px;
            }
            QPushButton:hover {
                background: rgba(255,255,255,0.1);
                border-radius: 3px;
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
    
    def _create_overview_tab(self):
        """总览页面"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(8)
        
        # 状态卡片
        state_card = QGroupBox("游戏状态")
        state_layout = QVBoxLayout()
        state_layout.setSpacing(5)
        
        self.gold_label = QLabel("金币: 0")
        self.level_label = QLabel("等级: 1")
        self.round_label = QLabel("阶段: 1-1")
        
        for label in [self.gold_label, self.level_label, self.round_label]:
            label.setStyleSheet("""
                font-size: 13px; 
                padding: 5px;
                background: rgba(0,0,0,0.2);
                border-radius: 3px;
            """)
            state_layout.addWidget(label)
        
        state_card.setLayout(state_layout)
        layout.addWidget(state_card)
        
        # 羁绊
        traits_card = QGroupBox("当前羁绊")
        traits_layout = QVBoxLayout()
        self.traits_label = QLabel("暂无")
        self.traits_label.setStyleSheet("color: #888; font-size: 12px;")
        traits_layout.addWidget(self.traits_label)
        traits_card.setLayout(traits_layout)
        layout.addWidget(traits_card)
        
        # 操作按钮
        ops_layout = QHBoxLayout()
        
        self.start_btn = QPushButton("开始监控")
        self.start_btn.clicked.connect(self.toggle_monitoring)
        self.start_btn.setStyleSheet("""
            QPushButton {
                background: #2ecc71;
                color: white;
                padding: 10px;
                border: none;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover { background: #27ae60; }
        """)
        ops_layout.addWidget(self.start_btn)
        
        self.refresh_btn = QPushButton("刷新推荐")
        self.refresh_btn.clicked.connect(self.refresh_recommendations)
        self.refresh_btn.setStyleSheet("""
            QPushButton {
                background: #3498db;
                color: white;
                padding: 10px;
                border: none;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover { background: #2980b9; }
        """)
        ops_layout.addWidget(self.refresh_btn)
        
        layout.addLayout(ops_layout)
        
        # 版本信息
        version_label = QLabel("S17星神赛季 | v1.1")
        version_label.setStyleSheet("color: #555; font-size: 10px; alignment: center;")
        layout.addWidget(version_label)
        
        return widget
    
    def _create_compositions_tab(self):
        """阵容推荐页面"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        comp_group = QGroupBox("推荐阵容")
        comp_layout = QVBoxLayout()
        self.comp_list = QListWidget()
        self.comp_list.itemClicked.connect(self.show_composition_detail)
        self.comp_list.setStyleSheet("""
            QListWidget {
                background: rgba(0, 0, 0, 0.3);
                border: 1px solid #444;
                border-radius: 5px;
                padding: 5px;
            }
            QListWidget::item {
                padding: 10px;
                border-bottom: 1px solid #333;
                color: #fff;
            }
            QListWidget::item:selected {
                background: rgba(255, 215, 0, 0.2);
            }
        """)
        layout.addWidget(self.comp_list)
        
        self.refresh_recommendations()
        
        return widget
    
    def _create_settings_tab(self):
        """设置页面"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)
        
        # 窗口选择
        window_group = QGroupBox("游戏窗口")
        window_layout = QHBoxLayout()
        self.window_combo = QComboBox()
        self.window_combo.addItems(["自动检测", "腾讯手游助手", "GameCharacter", 
                                    "雷电模拟器", "Nox", "MuMu"])
        window_layout.addWidget(self.window_combo)
        
        self.detect_btn = QPushButton("检测窗口")
        self.detect_btn.clicked.connect(self.detect_window)
        self.detect_btn.setStyleSheet("""
            QPushButton {
                background: #9b59b6;
                color: white;
                padding: 5px 10px;
                border: none;
                border-radius: 3px;
            }
        """)
        window_layout.addWidget(self.detect_btn)
        window_group.setLayout(window_layout)
        layout.addWidget(window_group)
        
        # 监控间隔
        interval_group = QGroupBox("截图间隔")
        interval_layout = QHBoxLayout()
        self.interval_slider = QSlider(Qt.Horizontal)
        self.interval_slider.setMinimum(1)
        self.interval_slider.setMaximum(10)
        self.interval_slider.setValue(2)
        self.interval_slider.valueChanged.connect(self.on_interval_changed)
        self.interval_label = QLabel("2s")
        interval_layout.addWidget(self.interval_slider)
        interval_layout.addWidget(self.interval_label)
        interval_group.setLayout(interval_layout)
        layout.addWidget(interval_group)
        
        # 赛季选择
        season_group = QGroupBox("赛季选择")
        season_layout = QHBoxLayout()
        self.season_combo = QComboBox()
        self.season_combo.addItems(["S17星神赛季", "S16符文之地", "S15怪兽赛季"])
        season_layout.addWidget(self.season_combo)
        season_group.setLayout(season_layout)
        layout.addWidget(season_group)
        
        # 关于
        about_text = """
        <b>金铲铲助手</b><br>
        版本: 1.1<br>
        赛季: S17星神<br>
        <br>
        AI屏幕识别 + 阵容推荐<br>
        仅供学习交流使用
        """
        about_label = QLabel(about_text)
        about_label.setStyleSheet("color: #888; padding: 10px; font-size: 11px;")
        layout.addWidget(about_label)
        
        layout.addStretch()
        return widget
    
    def init_hotkeys(self):
        """初始化快捷键"""
        self.hotkey_manager.register('F9', {}, self.toggle_monitoring)
        self.hotkey_manager.register('F10', {}, self.refresh_recommendations)
        self.hotkey_manager.register('F11', {}, self.toggle_visibility)
    
    def init_tray(self):
        """初始化系统托盘"""
        self.tray = QSystemTrayIcon(self)
        self.tray.setToolTip("金铲铲助手")
        
        # 创建菜单
        menu = QMenu()
        menu.addAction("Show", self.show)
        menu.addAction("Start/Stop", self.toggle_monitoring)
        menu.addSeparator()
        menu.addAction("Exit", self.quit_app)
        
        self.tray.setContextMenu(menu)
        self.tray.show()
    
    def detect_window(self):
        """检测游戏窗口"""
        self.capture.refresh_window()
        if self.capture.hwnd:
            self.status_label.setText(f"已连接: {self.capture.window_title}")
            self.status_label.setStyleSheet("""
                QLabel {
                    background: #1a1a2e;
                    color: #2ecc71;
                    padding: 5px;
                    border-radius: 5px;
                    font-size: 12px;
                }
            """)
        else:
            self.status_label.setText("Window not found")
    
    def on_interval_changed(self, value):
        """监控间隔改变"""
        self.monitor_interval = value
        self.interval_label.setText(f"{value}s")
    
    def show_composition_detail(self, item):
        """显示阵容详情"""
        comp_name = item.text().split()[0]
        comp = self.recommender.get_composition_detail(comp_name)
        if comp:
            detail = f"""
{'='*40}
{comp['name']}
{'='*40}
Level: {comp['level']} | Rating: {'*' * comp['rating']}
Difficulty: {comp['difficulty']}

Core Units:
{', '.join(comp['core_units'])}

Traits:
{', '.join([f'{k}: {v}' for k, v in comp['traits'].items()])}

Items:
{', '.join(comp['items'])}

Main Carry: {comp['carry']}
Tank: {comp['tank']}

Tips: {comp.get('tips', 'N/A')}
{'='*40}
"""
            QMessageBox.information(self, "Comp Details", detail)
    
    def toggle_monitoring(self):
        """切换监控状态"""
        if self.monitoring:
            self.stop_monitoring()
        else:
            self.start_monitoring()
    
    def start_monitoring(self):
        """开始监控"""
        self.capture.refresh_window()
        
        if self.capture.hwnd:
            self.monitoring = True
            self.start_btn.setText("停止监控")
            self.start_btn.setStyleSheet("""
                QPushButton {
                    background: #e74c3c;
                    color: white;
                    padding: 10px;
                    border: none;
                    border-radius: 5px;
                    font-weight: bold;
                }
                QPushButton:hover { background: #c0392b; }
            """)
            self.status_label.setText("监控中...")
            self.status_label.setStyleSheet("""
                QLabel {
                    background: #1a1a2e;
                    color: #2ecc71;
                    padding: 5px;
                    border-radius: 5px;
                    font-size: 12px;
                }
            """)
            
            self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self.monitor_thread.start()
        else:
            self.status_label.setText("未找到窗口!")
    
    def stop_monitoring(self):
        """停止监控"""
        self.monitoring = False
        self.start_btn.setText("开始监控")
        self.start_btn.setStyleSheet("""
            QPushButton {
                background: #2ecc71;
                color: white;
                padding: 10px;
                border: none;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover { background: #27ae60; }
        """)
        self.status_label.setText("已停止")
        self.status_label.setStyleSheet("""
            QLabel {
                background: #1a1a2e;
                color: #f39c12;
                padding: 5px;
                border-radius: 5px;
                font-size: 12px;
            }
        """)
    
    def _monitor_loop(self):
        """监控循环"""
        while self.monitoring:
            try:
                screenshot = self.capture.capture()
                if screenshot is not None:
                    self._analyze_game_state(screenshot)
            except Exception as e:
                logger.error(f"Monitor error: {e}")
            
            time.sleep(self.monitor_interval)
    
    def _analyze_game_state(self, screenshot):
        """分析游戏状态 - 使用OCR和模板匹配识别游戏UI元素"""
        try:
            # 获取截图尺寸
            img_height, img_width = screenshot.shape[:2]
            logger.info(f"Analyzing screenshot: {img_width}x{img_height}")
            
            # 1. 识别金币数量
            gold = self._extract_region(screenshot, img_width, img_height, 'gold')
            gold_value = self.ocr.recognize_gold(gold)
            if gold_value > 0:
                self.game_state.gold = gold_value
                logger.info(f"Recognized gold: {gold_value}")
            
            # 2. 识别等级
            level = self._extract_region(screenshot, img_width, img_height, 'level')
            level_value = self.ocr.recognize_level(level)
            if 1 <= level_value <= 10:
                self.game_state.level = level_value
                logger.info(f"Recognized level: {level_value}")
            
            # 3. 识别对局阶段
            stage = self._extract_region(screenshot, img_width, img_height, 'stage')
            stage_text = self.ocr.recognize_text(stage, '--psm 7')
            parsed_stage = self._parse_stage(stage_text)
            if parsed_stage:
                self.game_state.round = parsed_stage
                logger.info(f"Recognized stage: {parsed_stage}")
            
            # 4. 识别当前羁绊
            synergies = self._extract_region(screenshot, img_width, img_height, 'synergies')
            detected_traits = self._recognize_traits(synergies)
            if detected_traits:
                self.game_state.traits = detected_traits
                logger.info(f"Recognized traits: {detected_traits}")
            
            # 5. 识别商店英雄（5张卡片）
            shop = self._extract_region(screenshot, img_width, img_height, 'shop')
            shop_champions = self._recognize_shop_champions(shop)
            if shop_champions:
                self.game_state.champions = shop_champions
                logger.info(f"Recognized shop champions: {shop_champions}")
            
            # 6. 识别棋盘英雄
            board = self._extract_region(screenshot, img_width, img_height, 'board')
            board_champions = self._recognize_board_champions(board)
            if board_champions:
                self.game_state.board = board_champions
                logger.info(f"Recognized board champions: {board_champions}")
            
            # 7. 更新UI显示
            self._update_game_display()
            
            # 8. 重新计算阵容推荐
            self.refresh_recommendations()
            
        except Exception as e:
            logger.error(f"Game state analysis failed: {e}", exc_info=True)
    
    def _extract_region(self, screenshot, img_width, img_height, region_name):
        """根据百分比坐标提取图像区域"""
        if region_name not in self.UI_REGIONS:
            return None
        
        reg = self.UI_REGIONS[region_name]
        x = int(reg['x'] * img_width)
        y = int(reg['y'] * img_height)
        w = int(reg['w'] * img_width)
        h = int(reg['h'] * img_height)
        
        # 确保坐标在有效范围内
        x = max(0, min(x, img_width - 1))
        y = max(0, min(y, img_height - 1))
        w = min(w, img_width - x)
        h = min(h, img_height - y)
        
        if w <= 0 or h <= 0:
            return None
        
        return screenshot[y:y+h, x:x+w]
    
    def _parse_stage(self, text):
        """解析阶段文字，如 '2-1' -> '2-1'"""
        import re
        # 匹配类似 "2-1", "PVP", "1-1" 等格式
        match = re.search(r'(\d+-\d+)', text)
        if match:
            return match.group(1)
        # PVP阶段
        if 'PVP' in text.upper():
            return 'PVP'
        return None
    
    def _recognize_traits(self, image):
        """识别当前激活的羁绊"""
        if image is None:
            return {}
        
        try:
            # 转换为灰度并识别文字
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
            text = pytesseract.image_to_string(binary, config='--psm 6', lang='chi_sim+eng')
            
            logger.debug(f"Trait OCR text: {text}")
            
            detected_traits = {}
            for trait_name, keywords in self.TRAIT_KEYWORDS.items():
                for keyword in keywords:
                    if keyword in text:
                        # 尝试提取羁绊数量
                        count_match = re.search(rf'{keyword}\s*(\d+)', text)
                        if count_match:
                            count = int(count_match.group(1))
                        else:
                            # 默认数量为1或根据常见配置推断
                            count = 1
                        detected_traits[trait_name] = detected_traits.get(trait_name, 0) + count
                        break
            
            return detected_traits
            
        except Exception as e:
            logger.debug(f"Trait recognition failed: {e}")
            return {}
    
    def _recognize_shop_champions(self, image):
        """识别商店中的5个英雄"""
        if image is None:
            return []
        
        try:
            # 商店区域有5张卡牌，水平排列
            img_height, img_width = image.shape[:2]
            card_width = img_width // 5
            
            champions = []
            for i in range(5):
                card = image[:, i*card_width:(i+1)*card_width]
                
                # 提取英雄名称区域（卡片上部约60%高度）
                name_region = card[:int(img_height*0.6), :]
                
                # 简单颜色特征检测 - 英雄卡片的颜色特征
                avg_color = np.mean(card, axis=(0, 1))
                rarity = self._detect_rarity(avg_color)
                
                # OCR识别英雄名称
                gray = cv2.cvtColor(name_region, cv2.COLOR_RGB2GRAY)
                _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
                name_text = pytesseract.image_to_string(binary, config='--psm 6', lang='chi_sim+eng')
                
                # 清理识别结果
                name = self._clean_champion_name(name_text)
                if name:
                    champions.append({
                        'name': name,
                        'rarity': rarity
                    })
                    logger.debug(f"Recognized champion: {name} ({rarity})")
            
            return champions
            
        except Exception as e:
            logger.debug(f"Shop recognition failed: {e}")
            return []
    
    def _detect_rarity(self, avg_color):
        """根据颜色检测英雄稀有度"""
        # 1费: 白色/灰色 (R~180, G~180, B~180)
        # 2费: 绿色 (R~50, G~150, B~50)
        # 3费: 蓝色 (R~50, G~100, B~200)
        # 4费: 紫色 (R~150, G~50, B~200)
        # 5费: 金色 (R~220, G~180, B~50)
        
        r, g, b = avg_color[0], avg_color[1], avg_color[2]
        
        if r > 200 and g > 160 and b < 100:
            return 5  # 金色
        elif b > 150 and r < 100:
            return 4  # 紫色
        elif b > 150 and g > 80:
            return 3  # 蓝色
        elif g > 120 and r < 100:
            return 2  # 绿色
        else:
            return 1  # 1费
    
    def _clean_champion_name(self, text):
        """清理英雄名称识别结果"""
        import re
        # 移除空白和特殊字符
        text = re.sub(r'[^\u4e00-\u9fa5a-zA-Z0-9]', '', text)
        
        # 常见英雄名称修正
        corrections = {
            'VN': '薇恩', '寒冰': '艾希', '女警': '凯特琳',
            '奥巴马': '卢锡安', '小鱼人': '菲兹', '小法': '维迦',
            '波比': '菲欧娜', '猴子': '孙悟空', '霞': '洛',
        }
        
        for eng_name, cn_name in corrections.items():
            if eng_name in text:
                return cn_name
        
        # 如果是中文名称，直接返回
        if re.search(r'[\u4e00-\u9fa5]', text):
            return text[:4]  # 取前4个字符
        
        return text if len(text) >= 2 else None
    
    def _recognize_board_champions(self, image):
        """识别棋盘上的英雄"""
        if image is None:
            return []
        
        try:
            # 简化实现：使用模板匹配或颜色分割
            # 实际游戏中棋盘英雄位置固定，可以根据网格划分
            
            champions = []
            
            # 尝试使用颜色分割识别英雄单位
            hsv = cv2.cvtColor(image, cv2.COLOR_RGB2HSV)
            
            # 英雄单位通常有明显的边框颜色
            # 这里简化处理，实际需要更复杂的检测
            
            return champions
            
        except Exception as e:
            logger.debug(f"Board recognition failed: {e}")
            return []
    
    def _update_game_display(self):
        """更新游戏状态显示"""
        self.gold_label.setText(f"金币: {self.game_state.gold}")
        self.level_label.setText(f"等级: {self.game_state.level}")
        self.round_label.setText(f"阶段: {self.game_state.round}")
        
        # 更新羁绊显示
        if self.game_state.traits:
            trait_str = ', '.join([f"{k}:{v}" for k, v in self.game_state.traits.items()])
            self.traits_label.setText(trait_str)
            self.traits_label.setStyleSheet("color: #2ecc71; font-size: 12px;")
        else:
            self.traits_label.setText("None detected")
            self.traits_label.setStyleSheet("color: #888; font-size: 12px;")
    
    def refresh_recommendations(self):
        """刷新推荐 - 考虑当前羁绊匹配"""
        recommendations = self._get_trait_matched_recommendations()
        
        self.comp_list.clear()
        for comp in recommendations:
            rating_stars = "★" * comp.get("rating", 5)
            # 显示羁绊匹配度
            match_info = self._get_match_info(comp)
            item = QListWidgetItem(f"{comp['name']} {rating_stars} {match_info}")
            self.comp_list.addItem(item)
    
    def _get_trait_matched_recommendations(self):
        """基于羁绊匹配度推荐阵容"""
        if not self.recommender.compositions:
            return []
        
        available = []
        for comp in self.recommender.compositions:
            # 检查等级要求
            min_level = comp.get("min_level", 1)
            if self.game_state.level < min_level:
                continue
            
            score = comp.get("rating", 5) * 10  # 基础分
            
            # 计算羁绊匹配度
            comp_traits = comp.get("traits", {})
            if self.game_state.traits and comp_traits:
                trait_score = self._calculate_trait_match(comp_traits)
                score += trait_score
                logger.debug(f"{comp['name']} trait match score: {trait_score}")
            
            # 金币足够时提升优先级
            if self.game_state.gold >= 50:
                score += 20
            
            # 难度权重
            diff_map = {"easy": 10, "medium": 5, "hard": 0}
            score += diff_map.get(comp.get("difficulty", "medium"), 5)
            
            available.append((comp, score))
        
        # 按分数排序
        available.sort(key=lambda x: x[1], reverse=True)
        return [comp for comp, _ in available[:5]]
    
    def _calculate_trait_match(self, comp_traits):
        """计算羁绊匹配分数"""
        if not self.game_state.traits:
            return 0
        
        score = 0
        total_trait_count = sum(comp_traits.values())
        
        for trait, required_count in comp_traits.items():
            # 检查当前拥有的羁绊
            current_count = self.game_state.traits.get(trait, 0)
            
            if current_count > 0:
                # 部分匹配
                if current_count >= required_count:
                    # 完全满足
                    score += required_count * 10
                else:
                    # 部分满足
                    score += current_count * 8
            else:
                # 未满足，减少分数
                score -= required_count * 2
        
        return max(0, score)
    
    def _get_match_info(self, comp):
        """获取阵容匹配信息"""
        comp_traits = comp.get("traits", {})
        if not self.game_state.traits:
            return ""
        
        matched = []
        missing = []
        
        for trait, required_count in comp_traits.items():
            current = self.game_state.traits.get(trait, 0)
            if current >= required_count:
                matched.append(f"{trait}({current}/{required_count})✓")
            elif current > 0:
                missing.append(f"{trait}({current}/{required_count})")
            else:
                missing.append(f"{trait}(0/{required_count})")
        
        if matched and missing:
            return f"[{' '.join(matched)[:20]}...]" if len(matched) > 2 else ""
        elif matched:
            return f"[✓{len(matched)}羁绊已满足]"
        elif missing:
            return f"[需{missing[0] if missing else ''}]"
        return ""
    
    def toggle_visibility(self):
        """切换显示/隐藏"""
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.activateWindow()
    
    def quit_app(self):
        """退出程序"""
        self.hotkey_manager.unregister_all()
        QApplication.quit()
    
    def mousePressEvent(self, event):
        """拖动窗口"""
        if event.button() == Qt.LeftButton:
            self.dragPosition = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
    
    def mouseMoveEvent(self, event):
        """移动窗口"""
        if event.buttons() == Qt.LeftButton:
            self.move(event.globalPos() - self.dragPosition)
            event.accept()


def main():
    """主函数"""
    # 管理员权限检查
    try:
        is_admin = ctypes.windll.shell32.IsUserAnAdmin()
        if not is_admin:
            print("[INFO] 建议以管理员身份运行")
    except:
        pass
    
    app = QApplication(sys.argv)
    app.setApplicationName("Golden Spatula Assistant")
    app.setOrganizationName("TFT Assistant")
    
    # 设置样式
    app.setStyleSheet("""
        QMainWindow {
            background: transparent;
        }
        QGroupBox {
            color: #ffd700;
            border: 1px solid #ffd700;
            border-radius: 5px;
            margin-top: 10px;
            font-weight: bold;
            font-size: 12px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 5px;
        }
    """)
    
    window = FloatingWindow()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
