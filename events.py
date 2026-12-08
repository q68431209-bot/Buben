# -*- coding: utf-8 -*-
"""
События/ивенты программы RemoteControl.

Здесь собраны все встроенные плагины событий (EVENTS) в виде словаря
EVENT_FILES: имя файла -> текст плагина. Основной файл программы
импортирует EVENT_FILES отсюда и при необходимости распаковывает плагины
в папку events (если рядом нет настоящей папки events/).

Каждый плагин — обычный Python-модуль со списком EVENTS.
"""

EVENT_FILES = {
    'advanced_pranks.py': r"""# events/advanced_pranks.py — 🎉 Продвинутые пранки (переворот, дребезг, закрытие окон)

EVENTS = [
    {
        "id": "prank_rotate_screen",
        "name": "🎉 Пранк: Перевернуть экран",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import subprocess, sys, os, tempfile\n"
            "\n"
            "prank_code = '''\n"
            "import ctypes\n"
            "from ctypes import wintypes\n"
            "import time, os\n"
            "\n"
            "user32 = ctypes.windll.user32\n"
            "DMDO_DEFAULT = 0\n"
            "DMDO_180 = 2\n"
            "ENUM_CURRENT_SETTINGS = -1\n"
            "DM_DISPLAYORIENTATION = 0x00000080\n"
            "DM_PELSWIDTH = 0x00080000\n"
            "DM_PELSHEIGHT = 0x00100000\n"
            "CDS_UPDATEREGISTRY = 0x01\n"
            "\n"
            "class DEVMODEW(ctypes.Structure):\n"
            "    _fields_ = [\n"
            "        ('dmDeviceName', wintypes.WCHAR * 32), ('dmSpecVersion', wintypes.WORD),\n"
            "        ('dmDriverVersion', wintypes.WORD), ('dmSize', wintypes.WORD),\n"
            "        ('dmDriverExtra', wintypes.WORD), ('dmFields', wintypes.DWORD),\n"
            "        ('dmPositionX', wintypes.LONG), ('dmPositionY', wintypes.LONG),\n"
            "        ('dmDisplayOrientation', wintypes.DWORD), ('dmDisplayFixedOutput', wintypes.DWORD),\n"
            "        ('dmColor', wintypes.SHORT), ('dmDuplex', wintypes.SHORT),\n"
            "        ('dmYResolution', wintypes.SHORT), ('dmTTOption', wintypes.SHORT),\n"
            "        ('dmCollate', wintypes.SHORT), ('dmFormName', wintypes.WCHAR * 32),\n"
            "        ('dmLogPixels', wintypes.WORD), ('dmBitsPerPel', wintypes.DWORD),\n"
            "        ('dmPelsWidth', wintypes.DWORD), ('dmPelsHeight', wintypes.DWORD),\n"
            "        ('dmDisplayFlags', wintypes.DWORD), ('dmDisplayFrequency', wintypes.DWORD),\n"
            "        ('dmICMMethod', wintypes.DWORD), ('dmICMIntent', wintypes.DWORD),\n"
            "        ('dmMediaType', wintypes.DWORD), ('dmDitherType', wintypes.DWORD),\n"
            "        ('dmReserved1', wintypes.DWORD), ('dmReserved2', wintypes.DWORD),\n"
            "        ('dmPanningWidth', wintypes.DWORD), ('dmPanningHeight', wintypes.DWORD),\n"
            "    ]\n"
            "\n"
            "def rotate_screen(orientation):\n"
            "    dm = DEVMODEW()\n"
            "    dm.dmSize = ctypes.sizeof(DEVMODEW)\n"
            "    if not user32.EnumDisplaySettingsW(None, ENUM_CURRENT_SETTINGS, ctypes.byref(dm)):\n"
            "        return\n"
            "    is_current_portrait = dm.dmDisplayOrientation in (1, 3)\n"
            "    is_new_portrait = orientation in (1, 3)\n"
            "    if is_current_portrait != is_new_portrait:\n"
            "        dm.dmPelsWidth, dm.dmPelsHeight = dm.dmPelsHeight, dm.dmPelsWidth\n"
            "    dm.dmDisplayOrientation = orientation\n"
            "    dm.dmFields = DM_DISPLAYORIENTATION | DM_PELSWIDTH | DM_PELSHEIGHT\n"
            "    user32.ChangeDisplaySettingsExW(None, ctypes.byref(dm), None, CDS_UPDATEREGISTRY, None)\n"
            "\n"
            "flag_path = os.path.join(os.environ.get('TEMP', 'C:\\\\Windows\\\\Temp'), 'stop_pranks.flag')\n"
            "rotate_screen(DMDO_180)\n"
            "\n"
            "while not os.path.exists(flag_path):\n"
            "    time.sleep(0.5)\n"
            "\n"
            "rotate_screen(DMDO_DEFAULT)\n"
            "'''\n"
            "\n"
            "temp_dir = tempfile.gettempdir()\n"
            "script_path = os.path.join(temp_dir, 'sys_prank_rotate.py')\n"
            "with open(script_path, 'w', encoding='utf-8') as f:\n"
            "    f.write(prank_code)\n"
            "\n"
            "flag_file = os.path.join(temp_dir, 'stop_pranks.flag')\n"
            "if os.path.exists(flag_file):\n"
            "    try: os.remove(flag_file)\n"
            "    except: pass\n"
            "\n"
            "subprocess.Popen([sys.executable, script_path], creationflags=0x00000008 | 0x08000000)\n"
            "print('[OK] 🎉 Пранк активирован. Экран перевернут. (Стоп: Остановить все пранки)')\n"
        )
    },
    {
        "id": "prank_mouse_debounce",
        "name": "🎉 Пранк: Дребезг контактов мыши",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import subprocess, sys, os, tempfile\n"
            "\n"
            "prank_code = '''\n"
            "import ctypes, ctypes.wintypes, time, random, os\n"
            "user32 = ctypes.windll.user32\n"
            "kernel32 = ctypes.windll.kernel32\n"
            "WH_MOUSE_LL = 14\n"
            "LLMHF_INJECTED = 0x00000001\n"
            "\n"
            "class POINT(ctypes.Structure):\n"
            "    _fields_ = [('x', ctypes.wintypes.LONG), ('y', ctypes.wintypes.LONG)]\n"
            "class MSLLHOOKSTRUCT(ctypes.Structure):\n"
            "    _fields_ = [('pt', POINT), ('mouseData', ctypes.wintypes.DWORD), ('flags', ctypes.wintypes.DWORD), ('time', ctypes.wintypes.DWORD), ('dwExtraInfo', ctypes.c_void_p)]\n"
            "\n"
            "def hook_proc(nCode, wParam, lParam):\n"
            "    if nCode >= 0:\n"
            "        info = ctypes.cast(lParam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents\n"
            "        # Игнорируем программные клики (наши собственные)\n"
            "        if not (info.flags & LLMHF_INJECTED):\n"
            "            if wParam == 0x0201: # WM_LBUTTONDOWN\n"
            "                clicks = random.randint(0, 3)\n"
            "                for _ in range(clicks):\n"
            "                    user32.mouse_event(0x0002, 0, 0, 0, 0) # Нажать\n"
            "                    user32.mouse_event(0x0004, 0, 0, 0, 0) # Отпустить\n"
            "                return 1 # Блокируем оригинальный клик\n"
            "            elif wParam == 0x0202: # WM_LBUTTONUP\n"
            "                return 1 # Блокируем оригинальное отпускание\n"
            "    return user32.CallNextHookEx(hook_id, nCode, wParam, lParam)\n"
            "\n"
            "HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, ctypes.wintypes.WPARAM, ctypes.wintypes.LPARAM)\n"
            "ptr = HOOKPROC(hook_proc)\n"
            "hook_id = user32.SetWindowsHookExW(WH_MOUSE_LL, ptr, kernel32.GetModuleHandleW(None), 0)\n"
            "flag_path = os.path.join(os.environ.get('TEMP', 'C:\\\\Windows\\\\Temp'), 'stop_pranks.flag')\n"
            "\n"
            "msg = ctypes.wintypes.MSG()\n"
            "while not os.path.exists(flag_path):\n"
            "    if user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):\n"
            "        user32.TranslateMessage(ctypes.byref(msg))\n"
            "        user32.DispatchMessageW(ctypes.byref(msg))\n"
            "    time.sleep(0.01)\n"
            "\n"
            "user32.UnhookWindowsHookEx(hook_id)\n"
            "'''\n"
            "\n"
            "temp_dir = tempfile.gettempdir()\n"
            "script_path = os.path.join(temp_dir, 'sys_prank_debounce.py')\n"
            "with open(script_path, 'w', encoding='utf-8') as f:\n"
            "    f.write(prank_code)\n"
            "\n"
            "flag_file = os.path.join(temp_dir, 'stop_pranks.flag')\n"
            "if os.path.exists(flag_file):\n"
            "    try: os.remove(flag_file)\n"
            "    except: pass\n"
            "\n"
            "subprocess.Popen([sys.executable, script_path], creationflags=0x00000008 | 0x08000000)\n"
            "print('[OK] 🎉 Пранк активирован. Клики теперь работают как при дребезге контактов (0-3 раза).')\n"
        )
    },
    {
        "id": "prank_close_random_window",
        "name": "🎉 Пранк: Случайное закрытие окон",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import subprocess, sys, os, tempfile\n"
            "\n"
            "prank_code = '''\n"
            "import ctypes, ctypes.wintypes, time, random, os\n"
            "user32 = ctypes.windll.user32\n"
            "WM_CLOSE = 0x0010\n"
            "GWL_EXSTYLE = -20\n"
            "WS_EX_TOOLWINDOW = 0x00000080\n"
            "WS_EX_APPWINDOW = 0x00040000\n"
            "WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.wintypes.BOOL, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)\n"
            "\n"
            "flag_path = os.path.join(os.environ.get('TEMP', 'C:\\\\Windows\\\\Temp'), 'stop_pranks.flag')\n"
            "\n"
            "def get_windows():\n"
            "    windows = []\n"
            "    def enum_callback(hwnd, lParam):\n"
            "        if not user32.IsWindowVisible(hwnd): return True\n"
            "        length = user32.GetWindowTextLengthW(hwnd)\n"
            "        if length == 0: return True\n"
            "        ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)\n"
            "        if (ex_style & WS_EX_TOOLWINDOW) and not (ex_style & WS_EX_APPWINDOW): return True\n"
            "        buffer = ctypes.create_unicode_buffer(length + 1)\n"
            "        user32.GetWindowTextW(hwnd, buffer, length + 1)\n"
            "        if buffer.value not in ('Program Manager', 'Windows Input Experience'):\n"
            "            windows.append(hwnd)\n"
            "        return True\n"
            "    user32.EnumWindows(WNDENUMPROC(enum_callback), 0)\n"
            "    return windows\n"
            "\n"
            "while not os.path.exists(flag_path):\n"
            "    time.sleep(random.randint(15, 30))\n"
            "    if os.path.exists(flag_path): break\n"
            "    wins = get_windows()\n"
            "    if wins:\n"
            "        target = random.choice(wins)\n"
            "        user32.PostMessageW(target, WM_CLOSE, 0, 0)\n"
            "'''\n"
            "\n"
            "temp_dir = tempfile.gettempdir()\n"
            "script_path = os.path.join(temp_dir, 'sys_prank_close.py')\n"
            "with open(script_path, 'w', encoding='utf-8') as f:\n"
            "    f.write(prank_code)\n"
            "\n"
            "flag_file = os.path.join(temp_dir, 'stop_pranks.flag')\n"
            "if os.path.exists(flag_file):\n"
            "    try: os.remove(flag_file)\n"
            "    except: pass\n"
            "\n"
            "subprocess.Popen([sys.executable, script_path], creationflags=0x00000008 | 0x08000000)\n"
            "print('[OK] 🎉 Пранк активирован. Открытые окна начнут случайно закрываться (раз в 15-30 сек).')\n"
        )
    }
]""",
    'mouse_click.py': r"""# events/mouse_click_block.py — Блокировка кликов (курсор двигается)

EVENTS = [
    {
        "id": "block_mouse_clicks",
        "name": "🚫 Блокировать клики мыши (курсор двигается)",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import subprocess, sys, os, tempfile\n"
            "\n"
            "# Фоновый код хука\n"
            "hook_code = '''\n"
            "import ctypes, ctypes.wintypes, time, os, sys\n"
            "\n"
            "user32 = ctypes.windll.user32\n"
            "kernel32 = ctypes.windll.kernel32\n"
            "\n"
            "WH_MOUSE_LL = 14\n"
            "WM_MOUSEMOVE = 0x0200\n"
            "\n"
            "HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, ctypes.wintypes.WPARAM, ctypes.wintypes.LPARAM)\n"
            "\n"
            "def low_level_mouse_proc(nCode, wParam, lParam):\n"
            "    if nCode >= 0:\n"
            "        # Если это НЕ движение мыши (клики, скролл и т.д.) — блокируем\n"
            "        if wParam != WM_MOUSEMOVE:\n"
            "            return 1\n"
            "    return user32.CallNextHookEx(hook_id, nCode, wParam, lParam)\n"
            "\n"
            "pointer = HOOKPROC(low_level_mouse_proc)\n"
            "\n"
            "user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, ctypes.c_void_p, ctypes.wintypes.DWORD]\n"
            "user32.SetWindowsHookExW.restype = ctypes.c_void_p\n"
            "user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.wintypes.WPARAM, ctypes.wintypes.LPARAM]\n"
            "user32.CallNextHookEx.restype = ctypes.c_ssize_t\n"
            "kernel32.GetModuleHandleW.restype = ctypes.c_void_p\n"
            "\n"
            "hook_id = user32.SetWindowsHookExW(WH_MOUSE_LL, pointer, kernel32.GetModuleHandleW(None), 0)\n"
            "flag_path = os.path.join(os.environ.get('TEMP', 'C:\\\\Windows\\\\Temp'), 'unblock_clicks.flag')\n"
            "\n"
            "# Ждем появления файла-флага для разблокировки\n"
            "msg = ctypes.wintypes.MSG()\n"
            "while True:\n"
            "    if os.path.exists(flag_path):\n"
            "        try: os.remove(flag_path)\n"
            "        except: pass\n"
            "        break\n"
            "    # Извлекаем сообщения, чтобы Windows не отключила хук\n"
            "    if user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):\n"
            "        user32.TranslateMessage(ctypes.byref(msg))\n"
            "        user32.DispatchMessageW(ctypes.byref(msg))\n"
            "    time.sleep(0.01)\n"
            "\n"
            "user32.UnhookWindowsHookEx(hook_id)\n"
            "'''\n"
            "\n"
            "# Сохраняем и запускаем фоновый процесс\n"
            "temp_dir = tempfile.gettempdir()\n"
            "hook_script = os.path.join(temp_dir, 'sys_mouse_click_block.py')\n"
            "with open(hook_script, 'w', encoding='utf-8') as f:\n"
            "    f.write(hook_code)\n"
            "\n"
            "flag_file = os.path.join(temp_dir, 'unblock_clicks.flag')\n"
            "if os.path.exists(flag_file):\n"
            "    try: os.remove(flag_file)\n"
            "    except: pass\n"
            "\n"
            "subprocess.Popen([sys.executable, hook_script], creationflags=0x00000008 | 0x08000000)\n"
            "print('[OK] Клики мыши заблокированы. Курсор свободно двигается.')\n"
            "print('[*] Для разблокировки запустите событие «Разблокировать клики».')\n"
        )
    },
    {
        "id": "unblock_mouse_clicks",
        "name": "✅ Разблокировать клики мыши",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import os, tempfile\n"
            "\n"
            "flag_file = os.path.join(tempfile.gettempdir(), 'unblock_clicks.flag')\n"
            "with open(flag_file, 'w') as f:\n"
            "    f.write('unlock')\n"
            "\n"
            "print('[OK] Сигнал на разблокировку отправлен. Клики вернутся через мгновение.')\n"
        )
    }
]""",
    'mouse_move.py': r"""# events/mouse_freezer.py — Жесткая блокировка мыши (чистый Python + ctypes)

EVENTS = [
    {
        "id": "freeze_mouse",
        "name": "🚫 Заморозить мышь (намертво)",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import ctypes\n"
            "import ctypes.wintypes\n"
            "import sys\n"
            "\n"
            "user32 = ctypes.windll.user32\n"
            "\n"
            "# 1. Устанавливаем скорость мыши на минимум (1 из 20)\n"
            "# SPI_SETMOUSESPEED = 0x0071\n"
            "user32.SystemParametersInfoW(0x0071, 0, 1, 0)\n"
            "\n"
            "# 2. Отключаем ускорение мыши\n"
            "# SPI_SETMOUSE = 0x0004\n"
            "user32.SystemParametersInfoW(0x0004, 0, ctypes.c_void_p(0), 0)\n"
            "\n"
            "# 3. Приковываем курсор к области 1x1 пиксель\n"
            "class RECT(ctypes.Structure):\n"
            "    _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long), ('right', ctypes.c_long), ('bottom', ctypes.c_long)]\n"
            "\n"
            "# Задаем координаты (например, левый верхний угол экрана)\n"
            "rect = RECT(0, 0, 1, 1)\n"
            "user32.ClipCursor(ctypes.byref(rect))\n"
            "\n"
            "print('[OK] Мышь полностью заблокирована.')\n"
            "print('[*] Курсор зафиксирован, скорость снижена до минимума.')\n"
            "print('[*] Для возврата используйте событие «Разморозить мышь».')\n"
        )
    },
    {
        "id": "unfreeze_mouse",
        "name": "✅ Разморозить мышь",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import ctypes\n"
            "import sys\n"
            "\n"
            "user32 = ctypes.windll.user32\n"
            "\n"
            "# 1. Возвращаем нормальную скорость (10 - стандарт Windows)\n"
            "user32.SystemParametersInfoW(0x0071, 0, 10, 0)\n"
            "\n"
            "# 2. Включаем ускорение мыши обратно\n"
            "# Значение 1 включает ускорение по умолчанию\n"
            "user32.SystemParametersInfoW(0x0004, 0, ctypes.c_void_p(1), 0)\n"
            "\n"
            "# 3. Освобождаем курсор\n"
            "user32.ClipCursor(None)\n"
            "\n"
            "print('[OK] Мышь разблокирована. Курсор свободен, скорость в норме.')\n"
        )
    }
]""",
    'prank.py': r"""# events/pranks.py — 🎉 Пранк-панель (безопасные и скрытные шалости)

EVENTS = [
{
"id": "prank_ghost_mouse",
"name": "🎉 Пранк: Мышь-призрак (дрожит)",
        "type": "MANUAL",
        "script_type": "python",
"targets": "selected",
"enabled": False,
        "payload": (
            "import subprocess, sys, os, tempfile\n"
            "\n"
            "prank_code = '''\n"
            "import ctypes, time, random, os\n"
            "user32 = ctypes.windll.user32\n"
            "flag_path = os.path.join(os.environ.get('TEMP', 'C:\\\\Windows\\\\Temp'), 'stop_pranks.flag')\n"
            "while not os.path.exists(flag_path):\n"
            "    class POINT(ctypes.Structure):\n"
            "        _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]\n"
            "    pt = POINT()\n"
            "    user32.GetCursorPos(ctypes.byref(pt))\n"
            "    dx = random.choice([-3, -2, -1, 1, 2, 3])\n"
            "    dy = random.choice([-3, -2, -1, 1, 2, 3])\n"
            "    user32.SetCursorPos(pt.x + dx, pt.y + dy)\n"
            "    time.sleep(0.5)\n"
            "'''\n"
            "\n"
            "temp_dir = tempfile.gettempdir()\n"
            "script_path = os.path.join(temp_dir, 'sys_prank_ghost.py')\n"
            "with open(script_path, 'w', encoding='utf-8') as f:\n"
            "    f.write(prank_code)\n"
            "\n"
            "flag_file = os.path.join(temp_dir, 'stop_pranks.flag')\n"
            "if os.path.exists(flag_file):\n"
            "    try: os.remove(flag_file)\n"
            "    except: pass\n"
            "\n"
            "subprocess.Popen([sys.executable, script_path], creationflags=0x00000008 | 0x08000000)\n"
            "print('[OK] 🎉 Пранк активирован. Мышь ученика теперь немного «дрожит».')\n"
        )
    },
    {
        "id": "prank_invert_mouse",
        "name": "🎉 Пранк: Инверсия кнопок мыши",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import ctypes\n"
            "user32 = ctypes.windll.user32\n"
            "user32.SwapMouseButton(True)\n"
            "print('[OK] 🎉 Пранк активирован. Левая и правая кнопки поменялись местами.')\n"
        )
    },












    
    {
        "id": "prank_minimize_windows",
        "name": "🎉 Пранк: Окна сами сворачиваются",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import subprocess, sys, os, tempfile\n"
            "\n"
            "prank_code = '''\n"
            "import ctypes, time, random, os\n"
            "user32 = ctypes.windll.user32\n"
            "flag_path = os.path.join(os.environ.get('TEMP', 'C:\\\\Windows\\\\Temp'), 'stop_pranks.flag')\n"
            "while not os.path.exists(flag_path):\n"
            "    time.sleep(random.randint(15, 30))\n"
            "    if os.path.exists(flag_path): break\n"
            "    hwnd = user32.GetForegroundWindow()\n"
            "    if hwnd:\n"
            "        window_title = ctypes.create_unicode_buffer(256)\n"
            "        user32.GetWindowTextW(hwnd, window_title, 256)\n"
            "        if 'cmd.exe' not in window_title.value and 'powershell' not in window_title.value:\n"
            "            user32.ShowWindow(hwnd, 6)\n"
            "'''\n"
            "\n"
            "temp_dir = tempfile.gettempdir()\n"
            "script_path = os.path.join(temp_dir, 'sys_prank_minimize.py')\n"
            "with open(script_path, 'w', encoding='utf-8') as f:\n"
            "    f.write(prank_code)\n"
            "\n"
            "flag_file = os.path.join(temp_dir, 'stop_pranks.flag')\n"
            "if os.path.exists(flag_file):\n"
            "    try: os.remove(flag_file)\n"
            "    except: pass\n"
            "\n"
            "subprocess.Popen([sys.executable, script_path], creationflags=0x00000008 | 0x08000000)\n"
            "print('[OK] 🎉 Пранк активирован. Активные окна начнут случайно сворачиваться.')\n"
        )
    },
    {
        "id": "prank_capslock_chaos",
        "name": "🎉 Пранк: Хаос с Caps Lock",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import subprocess, sys, os, tempfile\n"
            "\n"
            "prank_code = '''\n"
            "import ctypes, time, random, os\n"
            "user32 = ctypes.windll.user32\n"
            "flag_path = os.path.join(os.environ.get('TEMP', 'C:\\\\Windows\\\\Temp'), 'stop_pranks.flag')\n"
            "\n"
            "while not os.path.exists(flag_path):\n"
            "    time.sleep(random.randint(5, 15))\n"
            "    if os.path.exists(flag_path): break\n"
            "    user32.keybd_event(0x14, 0, 0, 0)\n"
            "    user32.keybd_event(0x14, 0, 2, 0)\n"
            "'''\n"
            "\n"
            "temp_dir = tempfile.gettempdir()\n"
            "script_path = os.path.join(temp_dir, 'sys_prank_capslock.py')\n"
            "with open(script_path, 'w', encoding='utf-8') as f:\n"
            "    f.write(prank_code)\n"
            "\n"
            "flag_file = os.path.join(temp_dir, 'stop_pranks.flag')\n"
            "if os.path.exists(flag_file):\n"
            "    try: os.remove(flag_file)\n"
            "    except: pass\n"
            "\n"
            "subprocess.Popen([sys.executable, script_path], creationflags=0x00000008 | 0x08000000)\n"
            "print('[OK] 🎉 Пранк активирован. Caps Lock теперь живет своей жизнью.')\n"
        )
    },
    {
        "id": "prank_invisible_cursor",
        "name": "🎉 Пранк: Невидимый курсор (SetSystemCursor)",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import subprocess, sys, os, tempfile\n"
            "\n"
            "prank_code = '''\n"
            "import ctypes\n"
            "from ctypes import wintypes\n"
            "import time, os\n"
            "\n"
            "user32 = ctypes.windll.user32\n"
            "\n"
            "# Коды системных курсоров Windows\n"
            "SYSTEM_CURSORS = [\n"
            "    32512, 32513, 32514, 32515, 32516, 32642, 32643,\n"
            "    32644, 32645, 32646, 32648, 32649, 32650,\n"
            "]\n"
            "SPI_SETCURSORS = 0x0057\n"
            "\n"
            "def hide_cursor():\n"
            "    and_mask = (ctypes.c_ubyte * 1)(0xFF)\n"
            "    xor_mask = (ctypes.c_ubyte * 1)(0x00)\n"
            "    for cursor_id in SYSTEM_CURSORS:\n"
            "        blank_cursor = user32.CreateCursor(None, 0, 0, 1, 1, and_mask, xor_mask)\n"
            "        user32.SetSystemCursor(blank_cursor, cursor_id)\n"
            "\n"
            "def restore_cursor():\n"
            "    user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, 0)\n"
            "\n"
            "flag_path = os.path.join(os.environ.get('TEMP', 'C:\\\\Windows\\\\Temp'), 'stop_pranks.flag')\n"
            "hide_cursor()\n"
            "\n"
            "while not os.path.exists(flag_path):\n"
            "    time.sleep(0.5)\n"
            "\n"
            "restore_cursor()\n"
            "'''\n"
            "\n"
            "temp_dir = tempfile.gettempdir()\n"
            "script_path = os.path.join(temp_dir, 'sys_prank_cursor.py')\n"
            "with open(script_path, 'w', encoding='utf-8') as f:\n"
            "    f.write(prank_code)\n"
            "\n"
            "flag_file = os.path.join(temp_dir, 'stop_pranks.flag')\n"
            "if os.path.exists(flag_file):\n"
            "    try: os.remove(flag_file)\n"
            "    except: pass\n"
            "\n"
            "subprocess.Popen([sys.executable, script_path], creationflags=0x00000008 | 0x08000000)\n"
            "print('[OK] 🎉 Пранк активирован. Курсор исчез из всей системы.')\n"
        )
    },
    {
        "id": "prank_f5_spam",
        "name": "🎉 Пранк: Спам клавишей F5",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import subprocess, sys, os, tempfile\n"
            "\n"
            "prank_code = '''\n"
            "import ctypes, time, random, os\n"
            "user32 = ctypes.windll.user32\n"
            "flag_path = os.path.join(os.environ.get('TEMP', 'C:\\\\Windows\\\\Temp'), 'stop_pranks.flag')\n"
            "VK_F5 = 0x74\n"
            "\n"
            "while not os.path.exists(flag_path):\n"
            "    time.sleep(random.randint(15, 30))\n"
            "    if os.path.exists(flag_path): break\n"
            "    # На
                        "    # Нажимаем F5\n"
            "    user32.keybd_event(VK_F5, 0, 0, 0)\n"
            "    user32.keybd_event(VK_F5, 0, 2, 0)\n"
            "'''\n"
            "\n"
            "temp_dir = tempfile.gettempdir()\n"
            "script_path = os.path.join(temp_dir, 'sys_prank_f5.py')\n"
            "with open(script_path, 'w', encoding='utf-8') as f:\n"
            "    f.write(prank_code)\n"
            "\n"
            "flag_file = os.path.join(temp_dir, 'stop_pranks.flag')\n"
            "if os.path.exists(flag_file):\n"
            "    try: os.remove(flag_file)\n"
            "    except: pass\n"
            "\n"
            "subprocess.Popen([sys.executable, script_path], creationflags=0x00000008 | 0x08000000)\n"
            "print('[OK] 🎉 Пранк активирован. Страницы будут случайно обновляться.')\n"
        )
    },
    {
        "id": "stop_all_pranks",
        "name": "🛑 Остановить все пранки",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import ctypes, os, tempfile\n"
            "\n"
            "# 1. Создаем флаг, который убивает все фоновые процессы пранков\n"
            "flag_file = os.path.join(tempfile.gettempdir(), 'stop_pranks.flag')\n"
            "with open(flag_file, 'w') as f:\n"
            "    f.write('stop')\n"
            "\n"
            "user32 = ctypes.windll.user32\n"
            "\n"
            "# 2. Возвращаем кнопки мыши на место\n"
            "user32.SwapMouseButton(False)\n"
            "\n"
            "# 3. Принудительно возвращаем курсоры (на случай, если фоновый процесс завис)\n"
            "user32.SystemParametersInfoW(0x0057, 0, None, 0)\n"
            "\n"
            "print('[OK] 🛑 Все пранки остановлены.')\n"
            "print('[*] Мышь в норме, курсоры вернулись, Caps Lock и F5 больше не нажимаются сами.')\n"
        )
    }
]""",
    'taskbar_control.py': r"""# events/taskbar_control.py — Скрытие и показ панели задач

EVENTS = [
    {
        "id": "hide_taskbar",
        "name": "🙈 Скрыть панель задач",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import ctypes\n"
            "import ctypes.wintypes\n"
            "\n"
            "user32 = ctypes.windll.user32\n"
            "\n"
            "# Создаем тип для функции обратного вызова (EnumWindows)\n"
            "EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)\n"
            "\n"
            "def hide_windows(hwnd, lParam):\n"
            "    # Получаем имя класса окна\n"
            "    class_name = ctypes.create_unicode_buffer(256)\n"
            "    user32.GetClassNameW(hwnd, class_name, 256)\n"
            "    # Shell_TrayWnd — основная панель задач, Shell_SecondaryTrayWnd — панель на втором мониторе\n"
            "    if class_name.value in ('Shell_TrayWnd', 'Shell_SecondaryTrayWnd'):\n"
            "        user32.ShowWindow(hwnd, 0)  # 0 = SW_HIDE (скрыть)\n"
            "    return True\n"
            "\n"
            "# Проходимся по всем окнам и скрываем панели\n"
            "user32.EnumWindows(EnumWindowsProc(hide_windows), 0)\n"
            "print('[OK] Панель задач скрыта.')\n"
        )
    },
    {
        "id": "show_taskbar",
        "name": "🐵 Показать панель задач",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import ctypes\n"
            "import ctypes.wintypes\n"
            "\n"
            "user32 = ctypes.windll.user32\n"
            "EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)\n"
            "\n"
            "def show_windows(hwnd, lParam):\n"
            "    class_name = ctypes.create_unicode_buffer(256)\n"
            "    user32.GetClassNameW(hwnd, class_name, 256)\n"
            "    if class_name.value in ('Shell_TrayWnd', 'Shell_SecondaryTrayWnd'):\n"
            "        user32.ShowWindow(hwnd, 5)  # 5 = SW_SHOW (показать)\n"
            "    return True\n"
            "\n"
            "user32.EnumWindows(EnumWindowsProc(show_windows), 0)\n"
            "print('[OK] Панель задач восстановлена.')\n"
        )
    }
]""",
    'win_control.py': r"""# events/win_key_block.py — Блокировка клавиши Win и её комбинаций

EVENTS = [
    {
        "id": "block_win_key",
        "name": "🚫 Заблокировать клавишу Win",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import subprocess, sys, os, tempfile\n"
            "\n"
            "hook_code = '''\n"
            "import ctypes\n"
            "from ctypes import wintypes\n"
            "import time, os\n"
            "\n"
            "user32 = ctypes.windll.user32\n"
            "kernel32 = ctypes.windll.kernel32\n"
            "\n"
            "WH_KEYBOARD_LL = 13\n"
            "VK_LWIN = 0x5B\n"
            "VK_RWIN = 0x5C\n"
            "\n"
            "class KBDLLHOOKSTRUCT(ctypes.Structure):\n"
            "    _fields_ = [\n"
            "        ('vkCode', wintypes.DWORD),\n"
            "        ('scanCode', wintypes.DWORD),\n"
            "        ('flags', wintypes.DWORD),\n"
            "        ('time', wintypes.DWORD),\n"
            "        ('dwExtraInfo', ctypes.c_void_p),\n"
            "    ]\n"
            "\n"
            "HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)\n"
            "\n"
            "def low_level_keyboard_proc(nCode, wParam, lParam):\n"
            "    if nCode >= 0:\n"
            "        kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents\n"
            "        # Если нажата левая или правая клавиша Win — блокируем событие\n"
            "        if kb.vkCode in (VK_LWIN, VK_RWIN):\n"
            "            return 1\n"
            "    return user32.CallNextHookEx(hook_id, nCode, wParam, lParam)\n"
            "\n"
            "pointer = HOOKPROC(low_level_keyboard_proc)\n"
            "\n"
            "user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, ctypes.c_void_p, wintypes.DWORD]\n"
            "user32.SetWindowsHookExW.restype = ctypes.c_void_p\n"
            "user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]\n"
            "user32.CallNextHookEx.restype = ctypes.c_ssize_t\n"
            "kernel32.GetModuleHandleW.restype = ctypes.c_void_p\n"
            "\n"
            "hook_id = user32.SetWindowsHookExW(WH_KEYBOARD_LL, pointer, kernel32.GetModuleHandleW(None), 0)\n"
            "flag_path = os.path.join(os.environ.get('TEMP', 'C:\\\\Windows\\\\Temp'), 'win_unlock.flag')\n"
            "\n"
            "msg = wintypes.MSG()\n"
            "while True:\n"
            "    if os.path.exists(flag_path):\n"
            "        try: os.remove(flag_path)\n"
            "        except: pass\n"
            "        break\n"
            "    if user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):\n"
            "        user32.TranslateMessage(ctypes.byref(msg))\n"
            "        user32.DispatchMessageW(ctypes.byref(msg))\n"
            "    time.sleep(0.01)\n"
            "\n"
            "user32.UnhookWindowsHookEx(hook_id)\n"
            "'''\n"
            "\n"
            "temp_dir = tempfile.gettempdir()\n"
            "hook_script = os.path.join(temp_dir, 'sys_win_block.py')\n"
            "with open(hook_script, 'w', encoding='utf-8') as f:\n"
            "    f.write(hook_code)\n"
            "\n"
            "flag_file = os.path.join(temp_dir, 'win_unlock.flag')\n"
            "if os.path.exists(flag_file):\n"
            "    try: os.remove(flag_file)\n"
            "    except: pass\n"
            "\n"
            "subprocess.Popen([sys.executable, hook_script], creationflags=0x00000008 | 0x08000000)\n"
            "print('[OK] Клавиша Win и её комбинации заблокированы.')\n"
            "print('[*] Для разблокировки запустите событие «Разблокировать Win».')\n"
        )
    },
    {
        "id": "unblock_win_key",
        "name": "✅ Разблокировать клавишу Win",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "enabled": False,
        "payload": (
            "import os, tempfile\n"
            "\n"
            "flag_file = os.path.join(tempfile.gettempdir(), 'win_unlock.flag')\n"
            "with open(flag_file, 'w') as f:\n"
            "    f.write('unlock')\n"
            "\n"
            "print('[OK] Сигнал на разблокировку отправлен. Клавиша Win снова работает.')\n"
        )
    }
]""",
    'power.py': r"""# events/power.py — 😴 Спящий режим ПК (без окна консоли)
# Сон выполняет pythonw.exe в отдельном процессе: консоль не появляется.

EVENTS = [
    {
        "id": "sleep_pc",
        "name": "😴 Спящий режим ПК",
        "type": "MANUAL",
        "script_type": "python",
        "targets": "selected",
        "action": True,
        "enabled": False,
        "payload": (
            "import ctypes, os, subprocess, sys, tempfile, time\n"
            "\n"
            "print('[*] Компьютер уйдёт в сон через 3 секунды...')\n"
            "sys.stdout.flush()\n"
            "\n"
            "SLEEP_CODE = (\n"
            "    'import ctypes, time\\n'\n"
            "    'time.sleep(3)\\n'\n"
            "    'try:\\n'\n"
            "    '    ctypes.windll.powrprof.SetSuspendState(False, True, False)\\n'\n"
            "    'except Exception:\\n'\n"
            "    '    pass\\n'\n"
            ")\n"
            "\n"
            "def windowless_python():\n"
            "    exe = sys.executable\n"
            "    if exe.lower().endswith('pythonw.exe'):\n"
            "        return exe\n"
            "    cand = os.path.join(os.path.dirname(exe), 'pythonw.exe')\n"
            "    return cand if os.path.isfile(cand) else None\n"
            "\n"
            "pyw = windowless_python()\n"
            "if pyw:\n"
            "    path = os.path.join(tempfile.gettempdir(), 'rc_sleep_%d.py' % os.getpid())\n"
            "    with open(path, 'w', encoding='utf-8') as fh:\n"
            "        fh.write(SLEEP_CODE)\n"
            "    subprocess.Popen([pyw, path], close_fds=True,\n"
            "                     creationflags=0x00000008 | 0x08000000)\n"
            "    print('[OK] Сон запланирован. Окно консоли не появится.')\n"
            "else:\n"
            "    time.sleep(3)\n"
            "    ctypes.windll.powrprof.SetSuspendState(False, True, False)\n"
            "    print('[OK] Система ушла в сон.')\n"
        )
    }
]""",
}

EVENT_FILES["system_actions.py"] = (
    '# -*- coding: utf-8 -*-\n"""\nПлагин событий: системные действия (перезагрузка, выключение, открытие б'
    'раузера).\nПерезагрузка и выключение выполняются без отображения консоли у пользователя\n(через прямой'
    ' вызов Windows API, аналогично ивенту «Спящий режим»).\n"""\n\nEVENTS = [\n    {\n        "id": "restart_'
    'pc",\n        "name": "Перезагрузка ПК",\n        "type": "MANUAL",\n        "script_type": "python",\n '
    '       "action": True,\n        "enabled": False,\n        "targets": "selected",\n        "payload": r'
    '\'\'\'\nimport ctypes\nimport sys\nimport os\n\ndef restart_pc():\n    """Перезагрузка компьютера без отображ'
    'ения консоли."""\n    if sys.platform == "win32":\n        try:\n            # Получаем привилегию SE_S'
    'HUTDOWN_NAME\n            advapi32 = ctypes.windll.advapi32\n            kernel32 = ctypes.windll.kern'
    'el32\n\n            # Открываем токен процесса\n            token_handle = ctypes.c_void_p()\n          '
    '  TOKEN_ADJUST_PRIVILEGES = 0x0020\n            TOKEN_QUERY = 0x0008\n\n            if not kernel32.Ope'
    'nProcessToken(\n                kernel32.GetCurrentProcess(),\n                TOKEN_ADJUST_PRIVILEGES'
    ' | TOKEN_QUERY,\n                ctypes.byref(token_handle)\n            ):\n                # Если не '
    'можем получить привилегию, пробуем напрямую\n                pass\n            else:\n                #'
    ' Получаем LUID для SeShutdownPrivilege\n                SE_SHUTDOWN_NAME = "SeShutdownPrivilege"\n    '
    '            luid = ctypes.c_longlong()\n\n                if advapi32.LookupPrivilegeValueW(\n         '
    '           None, SE_SHUTDOWN_NAME, ctypes.byref(luid)\n                ):\n                    # Устан'
    'авливаем привилегию\n                    class LUID_AND_ATTRIBUTES(ctypes.Structure):\n               '
    '         _fields_ = [\n                            ("Luid", ctypes.c_longlong),\n                     '
    '       ("Attributes", ctypes.c_ulong),\n                        ]\n\n                    class TOKEN_PR'
    'IVILEGES(ctypes.Structure):\n                        _fields_ = [\n                            ("Privi'
    'legeCount", ctypes.c_ulong),\n                            ("Privileges", LUID_AND_ATTRIBUTES * 1),\n  '
    '                      ]\n\n                    SE_PRIVILEGE_ENABLED = 0x00000002\n\n                    '
    'tp = TOKEN_PRIVILEGES()\n                    tp.PrivilegeCount = 1\n                    tp.Privileges['
    '0].Luid = luid\n                    tp.Privileges[0].Attributes = SE_PRIVILEGE_ENABLED\n\n             '
    '   advapi32.AdjustTokenPrivileges(\n                        token_handle, False, ctypes.byref(tp)'
    ', 0, None, None\n                    )\n\n                kernel32.CloseHandle(token_handle)\n\n         '
    '   # Выполняем перезагрузку\n            # EWX_REBOOT = 0x00000002\n            # EWX_FORCE = 0x000000'
    '04 (принудительно закрыть приложения)\n            EWX_REBOOT = 0x00000002\n            EWX_FORCE = 0x'
    '00000004\n\n            user32 = ctypes.windll.user32\n            result = user32.ExitWindowsEx(\n     '
    '           EWX_REBOOT | EWX_FORCE,\n                0x00040000  # SHT_REASON_PLANNED\n            )\n\n '
    '           if not result:\n                # Если ExitWindowsEx не сработал, используем shutdown кома'
    'нду\n                import subprocess\n                subprocess.run(\n                    ["shutdown'
    '", "/r", "/t", "0"],\n                    creationflags=0x08000000,  # CREATE_NO_WINDOW\n             '
    '       stdout=subprocess.DEVNULL,\n                    stderr=subprocess.DEVNULL\n                )\n  '
    '      except Exception:\n            # Фоллбэк: shutdown команда без окна\n            import subproce'
    'ss\n            subprocess.run(\n                ["shutdown", "/r", "/t", "0"],\n                creati'
    'onflags=0x08000000,\n                stdout=subprocess.DEVNULL,\n                stderr=subprocess.DEV'
    'NULL\n            )\n    else:\n        # Linux/Mac\n        os.system("shutdown -r now")\n\nrestart_pc()\n'
    '\'\'\'\n    },\n    {\n        "id": "shutdown_pc",\n        "name": "Завершение работы",\n        "type": "'
    'MANUAL",\n        "script_type": "python",\n        "action": True,\n        "enabled": False,\n        '
    '"targets": "selected",\n        "payload": r\'\'\'\nimport ctypes\nimport sys\nimport os\n\ndef shutdown_pc()'
    ':\n    """Завершение работы компьютера без отображения консоли."""\n    if sys.platform == "win32":\n  '
    '      try:\n            # Получаем привилегию SE_SHUTDOWN_NAME\n            advapi32 = ctypes.windll.a'
    'dvapi32\n            kernel32 = ctypes.windll.kernel32\n\n            # Открываем токен процесса\n      '
    '      token_handle = ctypes.c_void_p()\n            TOKEN_ADJUST_PRIVILEGES = 0x0020\n            TOKE'
    'N_QUERY = 0x0008\n\n            if not kernel32.OpenProcessToken(\n                kernel32.GetCurrentP'
    'rocess(),\n                TOKEN_ADJUST_PRIVILEGES | TOKEN_QUERY,\n                ctypes.byref(token_'
    'handle)\n            ):\n                pass\n            else:\n                # Получаем LUID для Se'
    'ShutdownPrivilege\n                SE_SHUTDOWN_NAME = "SeShutdownPrivilege"\n                luid = ct'
    'ypes.c_longlong()\n\n                if advapi32.LookupPrivilegeValueW(\n                    None, SE_S'
    'HUTDOWN_NAME, ctypes.byref(luid)\n                ):\n                    class LUID_AND_ATTRIBUTES(ct'
    'ypes.Structure):\n                        _fields_ = [\n                            ("Luid", ctypes.c_'
    'longlong),\n                            ("Attributes", ctypes.c_ulong),\n                        ]\n\n  '
    '                  class TOKEN_PRIVILEGES(ctypes.Structure):\n                        _fields_ = [\n   '
    '                         ("PrivilegeCount", ctypes.c_ulong),\n                            ("Privilege'
    's", LUID_AND_ATTRIBUTES * 1),\n                        ]\n\n                    SE_PRIVILEGE_ENABLED = '
    '0x00000002\n\n                    tp = TOKEN_PRIVILEGES()\n                    tp.PrivilegeCount = 1\n  '
    '                  tp.Privileges[0].Luid = luid\n                    tp.Privileges[0].Attributes = SE_'
    'PRIVILEGE_ENABLED\n\n                    advapi32.AdjustTokenPrivileges(\n                        token'
    '_handle, False, ctypes.byref(tp), 0, None, None\n                    )\n\n                kernel32.Clos'
    'eHandle(token_handle)\n\n            # Выполняем завершение работы\n            # EWX_POWEROFF = 0x0000'
    '0008\n            # EWX_FORCE = 0x00000004\n            EWX_POWEROFF = 0x00000008\n            EWX_FORC'
    'E = 0x00000004\n\n            user32 = ctypes.windll.user32\n            result = user32.ExitWindowsEx('
    '\n                EWX_POWEROFF | EWX_FORCE,\n                0x00040000\n            )\n\n            if '
    'not result:\n                import subprocess\n                subprocess.run(\n                    ["'
    'shutdown", "/s", "/t", "0"],\n                    creationflags=0x08000000,  # CREATE_NO_WINDOW\n     '
    '               stdout=subprocess.DEVNULL,\n                    stderr=subprocess.DEVNULL\n            '
    '    )\n        except Exception:\n            import subprocess\n            subprocess.run(\n          '
    '      ["shutdown", "/s", "/t", "0"],\n                creationflags=0x08000000,\n                stdou'
    't=subprocess.DEVNULL,\n                stderr=subprocess.DEVNULL\n            )\n    else:\n        os.s'
    'ystem("shutdown -h now")\n\nshutdown_pc()\n\'\'\'\n    },\n    {\n        "id": "open_alice_browser",\n       '
    ' "name": "Открыть ссылку",\n        "type": "MANUAL",\n        "script_type": "python",\n    '
    '    "action": True,\n        "enabled": False,\n        "targets": "selected",\n        "payload": r\'\'\''
    '\nimport webbrowser\nimport sys\nimport subprocess\n\ndef open_browser():\n    """Открывает браузер с указ'
    'анной ссылкой."""\n    url = "https://max.ru/"\n\n    if sys.platform == "win32":\n        t'
    'ry:\n            # Открываем в браузере по умолчанию\n            webbrowser.open(url)\n        except '
    'Exception:\n            # Фоллбэк: используем start команду\n            subprocess.run(\n             '
    '   ["cmd", "/c", "start", "", url],\n                creationflags=0x08000000,  # CREATE_NO_WINDOW\n  '
    '              stdout=subprocess.DEVNULL,\n                stderr=subprocess.DEVNULL\n            )\n   '
    ' elif sys.platform == "darwin":\n        subprocess.run(["open", url], stdout=subprocess.DEVNULL, std'
    'err=subprocess.DEVNULL)\n    else:\n        subprocess.run(["xdg-open", url], stdout=subprocess.DEVNUL'
    "L, stderr=subprocess.DEVNULL)\n\nopen_browser()\n'''\n    },\n]\n"
)


EVENT_FILES["mass_open_links.py"] = r'''
# -*- coding: utf-8 -*-
# events/mass_open_links.py — 🌐 Массовое открытие ссылок
#
# Плагин открывает сразу COUNT ссылок в браузере по умолчанию.
# Список можно задать в файле links.txt (по одной ссылке в строке).
# links.txt ищется рядом с агентом, в текущей папке и в папке плагинов.
# Если файла нет, используется DEFAULT_URLS (ссылки повторяются до COUNT).
#
# Настройки (COUNT, DELAY, DEFAULT_URLS) находятся внутри MASS_CODE ниже.

MASS_CODE = r"""import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile

COUNT = 2
DELAY = 0.01
DEFAULT_URLS = ["https://yandex.ru/games/"]
CHILD_B64 = "aW1wb3J0IGpzb24sIG9zLCBzeXMsIHRpbWUsIHdlYmJyb3dzZXIsIHRlbXBmaWxlCgptYW5pZmVzdCA9IHN5cy5hcmd2WzFdCnRyeToKICAgIHdpdGggb3BlbihtYW5pZmVzdCwgInIiLCBlbmNvZGluZz0idXRmLTgiKSBhcyBmaDoKICAgICAgICBkYXRhID0ganNvbi5sb2FkKGZoKQpleGNlcHQgRXhjZXB0aW9uOgogICAgc3lzLmV4aXQoMSkKdXJscyA9IGRhdGEuZ2V0KCJ1cmxzIikgb3IgW10KZGVsYXkgPSBmbG9hdChkYXRhLmdldCgiZGVsYXkiLCAwLjA1KSkKc3RvcCA9IG9zLnBhdGguam9pbih0ZW1wZmlsZS5nZXR0ZW1wZGlyKCksICJzdG9wX21hc3NfbGlua3MuZmxhZyIpCnRyeToKICAgIG9zLnJlbW92ZShzdG9wKQpleGNlcHQgRXhjZXB0aW9uOgogICAgcGFzcwpvcGVuZWQgPSAwCmZvciB1cmwgaW4gdXJsczoKICAgIGlmIG9zLnBhdGguZXhpc3RzKHN0b3ApOgogICAgICAgIGJyZWFrCiAgICB0cnk6CiAgICAgICAgd2ViYnJvd3Nlci5vcGVuKHVybCwgbmV3PTIpCiAgICAgICAgb3BlbmVkICs9IDEKICAgIGV4Y2VwdCBFeGNlcHRpb246CiAgICAgICAgcGFzcwogICAgaWYgZGVsYXkgPiAwOgogICAgICAgIHRpbWUuc2xlZXAoZGVsYXkpCnRyeToKICAgIG9zLnJlbW92ZShtYW5pZmVzdCkKZXhjZXB0IEV4Y2VwdGlvbjoKICAgIHBhc3MKdHJ5OgogICAgd2l0aCBvcGVuKG9zLnBhdGguam9pbih0ZW1wZmlsZS5nZXR0ZW1wZGlyKCksICJtYXNzX29wZW5fbGlua3NfbGFzdC5sb2ciKSwgInciLCBlbmNvZGluZz0idXRmLTgiKSBhcyBmaDoKICAgICAgICBmaC53cml0ZSgib3BlbmVkICVkIG9mICVkXG4iICUgKG9wZW5lZCwgbGVuKHVybHMpKSkKZXhjZXB0IEV4Y2VwdGlvbjoKICAgIHBhc3MK"


def _find_links_file():
    try:
        here = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        here = ""
    places = [os.getcwd(), here,
              os.path.join(tempfile.gettempdir(), "RemoteControl_events")]
    for folder in places:
        if not folder:
            continue
        path = os.path.join(folder, "links.txt")
        if os.path.isfile(path):
            return path
    return ""


def _load_urls():
    path = _find_links_file()
    urls = []
    if path:
        try:
            with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
                for line in fh:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        urls.append(line)
        except Exception:
            urls = []
    if not urls:
        urls = list(DEFAULT_URLS)
    return path, urls


def _python_exe():
    exe = sys.executable
    if not getattr(sys, "frozen", False) and exe:
        return exe
    for name in ("py", "python", "python3"):
        found = shutil.which(name)
        if found:
            return found
    return exe


def main():
    source, base_urls = _load_urls()
    urls = [base_urls[i % len(base_urls)] for i in range(COUNT)]

    fd, manifest = tempfile.mkstemp(prefix="mass_open_links_", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump({"urls": urls, "delay": DELAY}, fh)

    fd, helper = tempfile.mkstemp(prefix="mass_open_links_", suffix=".py")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(base64.b64decode(CHILD_B64).decode("utf-8"))

    flags = 0
    if sys.platform == "win32":
        flags = 0x00000008 | 0x08000000
    subprocess.Popen([_python_exe(), helper, manifest],
                     creationflags=flags,
                     stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL,
                     close_fds=True)
    stop = os.path.join(tempfile.gettempdir(), "stop_mass_links.flag")
    print("[OK] Открытие %d ссылок запущено в фоне." % COUNT)
    print("Источник: %s" % (source or "встроенный список"))
    print("Остановить: создайте файл %s" % stop)


main()
"""

EVENTS = [
    {
        "id": "open_2000_links",
        "name": "🌐 Открыть 2000 ссылок",
        "type": "MANUAL",
        "script_type": "python",
        "action": True,
        "enabled": False,
        "targets": "selected",
        "payload": MASS_CODE,
    },
]
'''


EVENT_FILES["mass_open_files.py"] = r'''
# -*- coding: utf-8 -*-
# events/mass_open_files.py — 💥 Открыть все файлы на компьютере
#
# Плагин рекурсивно обходит пользовательские папки (Рабочий стол, Документы,
# Загрузки, Изображения, Видео, Музыка и профиль пользователя целиком)
# и пытается открыть каждый найденный файл через os.startfile.
#
# Настройки (MAX_FILES, DELAY, SKIP_EXTS, SKIP_DIRS) — внутри AGENT_CODE.
# Остановка: создать файл stop_mass_files.flag в %TEMP%.

AGENT_CODE = r"""import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import time

MAX_FILES = 500          # максимум файлов для открытия (защита от полного зависания)
DELAY = 0.25             # пауза между открытиями, сек

SKIP_EXTS = {
    ".sys", ".dll", ".exe", ".msi", ".tmp", ".log", ".lnk",
    ".ini", ".dat", ".db", ".cache", ".etl", ".pdb", ".mui",
}

SKIP_DIRS = {
    "AppData", "Application Data", "Local Settings",
    "Windows", "Program Files", "Program Files (x86)",
    "ProgramData", "$Recycle.Bin", "System Volume Information",
    "node_modules", ".git", ".vscode", ".cache", "__pycache__",
}

USERPROFILE = os.environ.get("USERPROFILE", "")
STOP_FLAG = os.path.join(tempfile.gettempdir(), "stop_mass_files.flag")


def _safe_remove(path):
    try:
        os.remove(path)
    except Exception:
        pass


def _iter_user_folders():
    if not USERPROFILE:
        return []
    candidates = [
        USERPROFILE,  # весь профиль пользователя
        os.path.join(USERPROFILE, "Desktop"),
        os.path.join(USERPROFILE, "Documents"),
        os.path.join(USERPROFILE, "Downloads"),
        os.path.join(USERPROFILE, "Pictures"),
        os.path.join(USERPROFILE, "Videos"),
        os.path.join(USERPROFILE, "Music"),
    ]
    seen = set()
    result = []
    for folder in candidates:
            try:
            real = os.path.realpath(folder)
        except Exception:
            continue
        if real in seen:
            continue
        seen.add(real)
        if os.path.isdir(real):
            result.append(real)
    return result


def _collect_files():
    roots = _iter_user_folders()
    files = []
    for root in roots:
        try:
            for dirpath, dirnames, filenames in os.walk(root, topdown=True):
                # Пропускаем служебные папки
                dirnames[:] = [
                    d for d in dirnames
                    if d not in SKIP_DIRS and not d.startswith(".")
                ]
                for name in filenames:
                    if os.path.exists(STOP_FLAG):
                        return files
                    ext = os.path.splitext(name)[1].lower()
                    if ext in SKIP_EXTS:
                        continue
                    full = os.path.join(dirpath, name)
                    try:
                        if os.path.isfile(full) and os.path.getsize(full) >= 0:
                            files.append(full)
                    except Exception:
                        continue
                    if len(files) >= MAX_FILES:
                        return files
        except Exception:
            continue
    return files


def _open_all(files):
    opened = 0
    for path in files:
        if os.path.exists(STOP_FLAG):
            break
        try:
            os.startfile(path)  # Windows: открыть в ассоциированной программе
            opened += 1
        except Exception:
            # Фоллбэк для не-Windows или если ассоциация отсутствует
            try:
                if sys.platform == "win32":
                    subprocess.Popen(
                        ["cmd", "/c", "start", "", path],
                        creationflags=0x00000008 | 0x08000000,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    opened += 1
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", path],
                                     stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
                    opened += 1
                else:
                    subprocess.Popen(["xdg-open", path],
                                     stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
                    opened += 1
            except Exception:
                pass
        time.sleep(DELAY)
    return opened


def _python_exe():
    exe = sys.executable
    if not getattr(sys, "frozen", False) and exe:
        return exe
    for name in ("py", "python", "python3"):
        found = shutil.which(name)
        if found:
            return found
    return exe


def _child_main():
    _safe_remove(STOP_FLAG)
    files = _collect_files()
    if not files:
        return
    opened = _open_all(files)
    try:
        with open(os.path.join(tempfile.gettempdir(),
                               "mass_open_files_last.log"),
                  "w", encoding="utf-8") as fh:
            fh.write("opened %d of %d\n" % (opened, len(files)))
    except Exception:
        pass


def main():
    # Если запущено в основном процессе — форкаем дочерний без консоли
    if "--child" in sys.argv:
        _child_main()
        return

    _safe_remove(STOP_FLAG)

    fd, helper = tempfile.mkstemp(prefix="mass_open_files_", suffix=".py")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(open(os.path.abspath(__file__), "r", encoding="utf-8").read())

    flags = 0
    if sys.platform == "win32":
        flags = 0x00000008 | 0x08000000  # DETACHED_PROCESS | CREATE_NO_WINDOW
    subprocess.Popen([_python_exe(), helper, "--child"],
                     creationflags=flags,
                     stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL,
                     close_fds=True)

    print("[OK] 💥 Открытие файлов запущено в фоне (макс. %d)." % MAX_FILES)
    print("Остановить: создайте файл %s" % STOP_FLAG)


main()
"""


EVENTS = [
    {
        "id": "open_all_user_files",
        "name": "💥 Открыть все файлы на компьютере",
        "type": "MANUAL",
        "script_type": "python",
        "action": True,
        "enabled": False,
        "targets": "selected",
        "payload": AGENT_CODE,
    },
    {
        "id": "stop_open_all_files",
        "name": "🛑 Остановить открытие файлов",
        "type": "MANUAL",
        "script_type": "python",
        "action": True,
        "enabled": False,
        "targets": "selected",
        "payload": (
            "import os, tempfile\n"
            "flag = os.path.join(tempfile.gettempdir(), 'stop_mass_files.flag')\n"
            "with open(flag, 'w') as f:\n"
            "    f.write('stop')\n"
            "print('[OK] 🛑 Остановка открытия файлов запрошена.')\n"
        ),
    },
]
'''