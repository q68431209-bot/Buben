#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RemoteControl.py — весь проект в одном файле.

Внутри: панель управления, агент (клиентская часть), плагины пранков и
событий. Сеть, протокол, команды, WebRTC и все пранки работают как раньше.

Запуск:
    python RemoteControl.py            — сразу панель управления
    python RemoteControl.py --admin    — то же: панель управления
    python RemoteControl.py --client   — сразу агент на этом компьютере

Окно панели: 780x560, элементы подстраиваются под размер окна.
Вкладка «События»: галочка рядом с пранком включает и выключает его,
а действия (например, «Спящий режим») запускаются одним кликом.

Настройки остались в двух блоках SETTINGS внутри файла:
    ADMIN_SOURCE  — панель: TOKEN, PORT, DISCOVERY_PORT, ...
    CLIENT_SOURCE — агент:  TOKEN, SERVER, DISCOVERY_PORT, ...
Значения TOKEN и DISCOVERY_PORT должны совпадать с обеих сторон.
"""

import os
import sys
import tempfile

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


# ============================================================
# ВСТРОЕННЫЕ МОДУЛИ (исходники как есть)
# ============================================================
ADMIN_SOURCE = r'''#!/usr/bin/env python3
# admin.py — WebRTC + TCP Control Panel
#
# Всё поведение управляется словарём Settings (блок SETTINGS).
# Сетевой блок не знает о GUI: он зовёт коллбэки, а окно решает, что рисовать.
#
#   BLOCK: SETTINGS   — единственный источник настроек (без .json/.ini/.env)
#   BLOCK: PLATFORM   — консоль, пути
#   BLOCK: STORAGE    — сохранение log.txt
#   BLOCK: NETWORK    — TCP-сервер, список клиентов, удалённые команды
#   BLOCK: WEBRTC     — приём видеопотока
#   BLOCK: GUI        — окно, вкладки по рубильникам
#   BLOCK: MAIN

import sys
if sys.platform == "win32":
    try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

import socket, threading, json, time, re, asyncio, io, base64, os, queue, glob, importlib.util

# ============================================================
# BLOCK: SETTINGS
# ------------------------------------------------------------
# Единственное место настроек: ни .json, ни .ini, ни .env.
# Формат комментария: смысл ключа | значение по умолчанию ->
# что произойдёт при другом значении.
# ============================================================
Settings = {
    # ---------- ГЛОБАЛЬНЫЕ РУБИЛЬНИКИ (целые блоки) ----------
    # False -> блок заменяется заглушкой, приложение не падает.
    "ENABLE_NETWORK": True,       # default: True | TCP-сервер и канал команд.
                                  #   False -> сервер не поднят, управлять нечем.
    "ENABLE_DISCOVERY": True,     # default: True | отвечать на поиск клиентов по UDP.
                                  #   False -> клиент найдёт админа только по SERVER.
    "ENABLE_GUI": True,           # default: True | окно Tkinter.
                                  #   False -> headless: только сервер и консоль.
    "ENABLE_WEBRTC": True,        # default: True | приём видеопотока (aiortc/Pillow).
                                  #   False -> вкладка «Экран» не работает.

    # ---------- ФУНКЦИОНАЛЬНЫЕ РУБИЛЬНИКИ (что видит пользователь) ----------
    "ENABLE_SHELL": True,         # default: True | вкладка «Терминал».
                                  #   False -> вкладки нет, команды не отправляются.
    "ENABLE_SCREEN": True,        # default: True | вкладка «Экран» + запрос stream_start.
                                  #   False -> вкладки нет, видео не запрашивается.
    "ENABLE_MOUSE": True,         # default: True | клики/драг/колесо по видео.
                                  #   False -> клики по картинке не отправляются.
    "ENABLE_KEYBOARD": True,      # default: True | ввод с клавиатуры в видео.
                                  #   False -> нажатия не уходят клиенту.
    "ENABLE_LOG": True,           # default: True | вкладка «Логи» + кнопка log.txt.
                                  #   False -> вкладки и кнопки нет.
    "ENABLE_EVENTS": True,        # default: True | вкладка «События»: плагины из events/
                                  #   и их таймеры. False -> вкладки нет, плагины не грузятся.
    "ENABLE_SCHEDULER": True,     # default: True | фоновый поток, который сам запускает
                                  #   ONCE/RECURRING. False -> только кнопка «Запустить сейчас».

    # ---------- БЕЗОПАСНОСТЬ ----------
    "ALLOW_SELF_CONTROL": False,  # default: False | управлять мышью своего же ПК.
                                  #   False -> если клиент на этой машине, мышь отключена
                                  #   (иначе курсор гоняется сам за собой и «улетает»).
                                  #   True -> разрешить, но петля неизбежна.

    # ---------- ПАРАМЕТРЫ ----------
    "HOST": "0.0.0.0",            # default: "0.0.0.0" | слушать все интерфейсы.
                                  #   "127.0.0.1" — только этот компьютер.
    "PORT": 0,                    # default: 0 | 0 = автоподбор из диапазона ниже.
                                  #   Иначе — строго указанный порт.
    "PORT_AUTO_START": 5000,      # default: 5000 | первый порт диапазона автоподбора.
    "PORT_AUTO_LIMIT": 20,        # default: 20 | сколько портов перебрать (5000..5019).
    "DISCOVERY_PORT": 5001,       # default: 5001 | UDP-порт ответа на поиск,
                                  #   должен совпадать с клиентом.
    "TOKEN": "CHANGE_ME_123",     # default: "CHANGE_ME_123" | общий секрет с клиентом.
                                  #   Не совпал — клиент отключится сразу после входа.
    "CMD_TIMEOUT": 60,            # default: 60 с | передаётся клиенту в каждой команде exec,
                                  #   чтобы лимит задавала панель, а не агент.
    "EVENTS_DIR": "events",       # default: "events" | папка с плагинами рядом с Admin_menu.py.
                                  #   Создаётся автоматически, если её нет.
    "SCHEDULER_INTERVAL": 5,      # default: 5 с | как часто планировщик проверяет таймеры.
    "SCRIPT_TIMEOUT": 300,        # default: 300 с | лимит выполнения скрипта на клиенте.
    "JPEG_QUALITY": 70,           # default: 70 | качество сжатия кадра, 1..95.
                                  #   Выше — чётче и тяжелее, ниже — легче и мыльнее.
    "SCREEN_MAX_W": 1280,         # default: 1280 | до какой ширины ужимать кадр для показа.
    "SCREEN_MAX_H": 720,          # default: 720  | до какой высоты ужимать кадр для показа.
    "UI_THEME": "dark",           # default: "dark" | оформление окна: "dark" — тёмная,
                                  #   "light" — светлая. Только внешний вид, логику не трогает.
    "UI_FONT": "Segoe UI",        # default: "Segoe UI" | шрифт интерфейса. Нет такого в системе —
                                  #   Tk подставит ближайший. Терминал и логи всегда моноширинные.
    "ENABLE_VERBOSE": True,       # default: True | печатать журнал в консоль.
    "LOG_INPUT": True,          # default: True | писать в журнал действия самой панели:
                                  #   клики по видео, клавиши, команды терминала, выбор
                                  #   клиента. В log.txt идут рядом с записями клиента,
                                  #   источник различим по колонке (ADMIN / имя ПК).
                                  #   False — панель пишет только ошибки.
}

def _log(*a):
    if Settings["ENABLE_VERBOSE"]:
        try: print(*a, flush=True)
        except Exception: pass

# ============================================================
# BLOCK: PLATFORM
# ============================================================
def _get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]; s.close(); return ip
    except Exception:
        return "127.0.0.1"

def base_dir():
    return os.path.dirname(os.path.abspath(__file__))

# ============================================================
# BLOCK: STORAGE
# ============================================================
def log_file_path():
    """log.txt кладётся рядом с этим файлом, куда бы проект ни перенесли."""
    return os.path.join(base_dir(), "log.txt")

def save_log_file(lines, path=None):
    path = path or log_file_path()
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
        if lines: fh.write("\n")
    return path

def _fatal_deps(err):
    print("=" * 62)
    print("Не запустилось: не хватает Python-пакета ->", getattr(err, "name", err))
    print("Интерпретатор:", sys.executable)
    print("Поставьте зависимости для ЭТОГО интерпретатора:")
    print("  py -3.13 -m pip install aiortc pillow")
    print("=" * 62)
    try: input("Нажмите Enter, чтобы закрыть окно...")
    except Exception: pass
    sys.exit(1)

# ============================================================
# BLOCK: DEPENDENCIES
# ============================================================
_GUI_ON = bool(Settings["ENABLE_GUI"])
_VIDEO_ON = bool(Settings["ENABLE_WEBRTC"] and Settings["ENABLE_SCREEN"])

if _GUI_ON:
    try:
        import tkinter as tk
        from tkinter import ttk, scrolledtext, messagebox
    except ImportError as _e:
        _fatal_deps(_e)

if _VIDEO_ON:
    try:
        from PIL import Image, ImageTk
        from aiortc import RTCPeerConnection, RTCSessionDescription, RTCConfiguration
    except ImportError as _e:
        _fatal_deps(_e)
else:
    Image = ImageTk = None
    RTCPeerConnection = RTCSessionDescription = RTCConfiguration = None

# ============================================================
# BLOCK: NETWORK — TCP-сервер, мультиклиент, коллбэки
# ============================================================
clients = {}
_clients_lock = threading.Lock()
_bound_port = None

_frame_callback = None
_output_callback = None
_log_callback = None

def set_frame_callback(fn):
    global _frame_callback
    _frame_callback = fn

def set_output_callback(fn):
    global _output_callback
    _output_callback = fn

def set_log_callback(fn):
    global _log_callback
    _log_callback = fn

def list_clients():
    with _clients_lock:
        return list(clients.keys())

def client_features(cid):
    with _clients_lock:
        item = clients.get(cid)
    return dict(item.get("features") or {}) if item else {}

def client_is_self(cid):
    """Клиент — это этот же компьютер? Тогда мышь крутит сама себя."""
    with _clients_lock:
        item = clients.get(cid)
    return bool(item and item.get("self"))

def get_bound_port():
    return _bound_port

def _handle_client(conn, addr):
    try:
        f = conn.makefile("rwb")
        line = f.readline()
        if not line:
            conn.close(); return
        auth = json.loads(line)
        if auth.get("token") != Settings["TOKEN"]:
            conn.close(); return
        name = auth.get("hostname") or "?"
        features = auth.get("features") or {}
        cid = f"{name}@{addr[0]}:{addr[1]}"
    except Exception:
        conn.close(); return

    with _clients_lock:
        clients[cid] = {"sock": conn, "file": f, "addr": addr, "features": features,
                        "self": name.lower() == socket.gethostname().lower()}
    _log(f"[+] {cid} connected")

    try:
        while True:
            line = f.readline()
            if not line: break
            try: msg = json.loads(line)
            except Exception: continue

            mtype = msg.get("type")
            if mtype == "output":
                if _output_callback: _output_callback(cid, msg.get("data", ""))
            elif mtype == "client_log":
                if _log_callback:
                    _log_callback(cid, msg.get("level", "info"), msg.get("text", ""), msg.get("host", ""))
            elif mtype == "webrtc_offer":
                if _frame_callback: _frame_callback(cid, msg)
            elif "status" in msg:
                # ответ клиента на команду (exec / ошибки ввода)
                data = str(msg.get("data", ""))
                if data and data not in ("mouse_done", "kbd_done",
                                         "answer_applied", "stream_stopped"):
                    if msg.get("status") == "error": data = "[!] " + data
                    if _output_callback: _output_callback(cid, data)
    except Exception as e:
        _log(f"[!] {cid}: {e}")
    finally:
        with _clients_lock:
            clients.pop(cid, None)
        try: conn.close()
        except Exception: pass
        _log(f"[-] {cid} disconnected")

def _accept_loop(server):
    while True:
        try:
            conn, addr = server.accept()
        except OSError:
            break
        threading.Thread(target=_handle_client, args=(conn, addr), daemon=True).start()

if Settings["ENABLE_NETWORK"]:
    def start_server():
        global _bound_port
        ports = ([Settings["PORT"]] if Settings["PORT"] > 0
                 else range(Settings["PORT_AUTO_START"],
                            Settings["PORT_AUTO_START"] + Settings["PORT_AUTO_LIMIT"]))
        for p in ports:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            # На Windows SO_REUSEADDR позволяет ДВУМ процессам сесть на один порт:
            # вторая панель «успешно» стартует, но клиентов получает первая.
            # SO_EXCLUSIVEADDRUSE честно освобождает порт под следующий.
            if sys.platform == "win32":
                try:
                    s.setsockopt(socket.SOL_SOCKET,
                                 getattr(socket, "SO_EXCLUSIVEADDRUSE", -5), 1)
                except Exception:
                    pass
            else:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((Settings["HOST"], p)); s.listen()
                _bound_port = p
                threading.Thread(target=_accept_loop, args=(s,), daemon=True).start()
                return s
            except OSError:
                s.close()
        raise RuntimeError("no free TCP port")

    def send_action(cid, action_dict):
        with _clients_lock:
            item = clients.get(cid)
        if not item:
            raise KeyError(f"no client {cid}")
        item["file"].write(json.dumps(action_dict).encode() + b"\n")
        item["file"].flush()

    def send_command(cid, cmd):
        send_action(cid, {"action": "exec", "cmd": cmd, "timeout": Settings["CMD_TIMEOUT"]})
else:
    def start_server():
        _log("[*] ENABLE_NETWORK=False — сервер не поднят")
        return None

    def send_action(cid, action_dict):
        raise RuntimeError("network disabled")

    def send_command(cid, cmd):
        raise RuntimeError("network disabled")

# ============================================================
# BLOCK: DISCOVERY — UDP-ответ «я тут»
# ------------------------------------------------------------
# Клиент бросает broadcast DISCOVER_ADMIN на DISCOVERY_PORT и ждёт
# «ADMIN:<port>». Протокол не меняется, но поиск стал шире:
#   1) SO_REUSEADDR — порт слушают ВСЕ панели, даже запущенные на
#      одном ПК, и каждая отвечает своим TCP-портом;
#   2) проба понимается в любом регистре и с мусором по краям,
#      поэтому отвечаем и другим билдам агента (DISCOVER_ADMIN v2,
#      JSON-проба и т.п.), а не только точной строке;
#   3) после «ADMIN:<port>» уходит «ADMIN_INFO:{json}» с хостом и
#      версией протокола — старые клиенты её просто игнорируют;
#   4) поток не умирает от ICMP (WSAECONNRESET) и сам перезанимает
#      UDP-порт, если на старте он был занят;
#   5) троттлинг: одному адресу не чаще 5 ответов в секунду.
# ============================================================
if Settings["ENABLE_DISCOVERY"] and Settings["ENABLE_NETWORK"]:
    _DISCOVERY_RETRY = 5.0        # с | пауза между попытками занять UDP-порт
    _DISCOVERY_THROTTLE = 0.2     # с | минимум между ответами одному адресу
    _DISCOVERY_PROTO = 2          # версия ответа для ADMIN_INFO

    def _discovery_probe(data):
        """Это поиск панели? Старые и новые билды агента шлют по-разному."""
        if not data: return False
        text = bytes(data).replace(b"\x00", b"").strip().upper()
        if not text or len(text) > 512: return False
        return b"DISCOVER" in text

    def _discovery_reply(sock, addr, port):
        # Первым — прежний ответ байт-в-байт: старый клиент делает int(x[6:]).
        try:
            sock.sendto(b"ADMIN:%d" % port, addr)
        except OSError:
            return
        info = json.dumps({"kind": "admin", "port": port, "host": socket.gethostname(),
                           "proto": _DISCOVERY_PROTO}, ensure_ascii=False)
        try:
            # Не начинается с b"ADMIN:" — старые клиенты пакет отбросят.
            sock.sendto(b"ADMIN_INFO:" + info.encode(), addr)
        except OSError:
            pass

    def _bind_discovery():
        dport = int(Settings["DISCOVERY_PORT"])
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            if hasattr(socket, "SO_REUSEPORT"):
                try: sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
                except OSError: pass
            # Несколько панелей на одном ПК делят один UDP-порт.
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("0.0.0.0", dport))
            sock.settimeout(1.0)
            return sock
        except OSError as e:
            _log(f"[!] Поиск: UDP-порт {dport} занят ({e}) — повторю через "
                 f"{_DISCOVERY_RETRY:g} с")
            try: sock.close()
            except Exception: pass
            return None

    def start_discovery():
        if not get_bound_port(): return None
        sock = _bind_discovery()
        state = {"sock": sock}
        throttle = {}

        def loop():
            while True:
                cur = state["sock"]
                if cur is None:
                    time.sleep(_DISCOVERY_RETRY)
                    state["sock"] = _bind_discovery()
                    continue
                try:
                    data, addr = cur.recvfrom(1024)
                except socket.timeout:
                    continue
                except OSError as e:
                    if getattr(e, "winerror", None) == 10054:
                        continue          # чужой ICMP: порт получателя закрыт
                    dead = cur.fileno() == -1
                    try: cur.close()
                    except Exception: pass
                    state["sock"] = None
                    if dead: break        # закрыли извне (выход из программы)
                    continue
                if not _discovery_probe(data): continue
                port = get_bound_port()
                if not port: continue
                now = time.time()
                if now - throttle.get(addr[0], 0.0) < _DISCOVERY_THROTTLE: continue
                if len(throttle) > 512: throttle.clear()
                throttle[addr[0]] = now
                _discovery_reply(cur, addr, port)

        threading.Thread(target=loop, daemon=True, name="discovery").start()
        return sock
else:
    def start_discovery():
        return None

# ============================================================
# BLOCK: PAIR_VIEW — экран и управление sys_adm_to_pair (WebSocket)
# ------------------------------------------------------------
# Это принципиально другой протокол, чем наш TCP+JSON+TOKEN:
#   ws://ip:port, сервер шлёт {"type":"accepted"} и бинарные JPEG-кадры,
#   ввод принимает сообщениями {"type":"input","t":"move|down|up|scroll|key"},
#   координаты нормализованные 0..1 (как в их же DirectViewer).
# Авторизации у них нет: кто первый подключился — тот и управляет.
# ============================================================
PAIR_WS_SPECIAL = {"Return", "BackSpace", "Tab", "Escape", "space", "Up", "Down",
                   "Left", "Right", "Delete", "Home", "End", "Prior", "Next"}
# Tk зовёт Win-клавишу Super/Meta, а их хост ищет имя в pynput: Key.cmd_l/cmd_r.
# Комбинаций типа Win+R их протокол не умеет: в mods он понимает только ctrl.
PAIR_WS_ALIASES = {"Super_L": "cmd_l", "Super_R": "cmd_r", "Win_L": "cmd_l",
                   "Win_R": "cmd_r", "Meta_L": "cmd", "Meta_R": "cmd"}

def pair_view_available():
    try:
        import websockets  # noqa: F401
        return True
    except Exception:
        return False

class PairSession:
    """WS-клиент к sys_adm_to_pair: кадры наружу, ввод внутрь."""

    def __init__(self, ip, port, on_frame, on_status):
        self.ip, self.port = ip, int(port)
        self.on_frame, self.on_status = on_frame, on_status
        self.ws = None
        self.loop = None
        self.task = None
        self.accepted = False

    def start(self):
        threading.Thread(target=self._thread, daemon=True, name="pair-ws").start()

    def _thread(self):
        self.loop = asyncio.new_event_loop()
        self.task = self.loop.create_task(self._main())
        try:
            self.loop.run_until_complete(self.task)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            self.on_status(f"Не подключиться: {e}", "error")

    async def _main(self):
        import websockets
        uri = f"ws://{self.ip}:{self.port}"
        try:
            async with websockets.connect(uri, max_size=None, ping_interval=20,
                                          open_timeout=8) as ws:
                self.ws = ws
                self.on_status("Подключено, ждём подтверждения…", "info")
                async for msg in ws:
                    if isinstance(msg, (bytes, bytearray)):
                        self.on_frame(bytes(msg))
                        continue
                    try: m = json.loads(msg)
                    except Exception:
                        continue
                    kind = m.get("type")
                    if kind == "accepted":
                        self.accepted = True
                        self.on_status("Идёт сеанс: экран и управление (LAN)", "ok")
                    elif kind == "rejected":
                        self.on_status("Тот компьютер занят другим подключением", "error")
                        break
                    elif kind == "error":
                        self.on_status(str(m.get("text") or "Ошибка на той стороне"), "error")
                        break
        finally:
            self.accepted = False
            self.ws = None
        self.on_status("Сеанс завершён", "muted")

    def send(self, d):
        """Отправить ввод в их формате; молча пропускаем, пока не accepted."""
        if not self.accepted or self.ws is None or self.loop is None:
            return
        payload = dict(d)
        payload["type"] = "input"
        try:
            asyncio.run_coroutine_threadsafe(self.ws.send(json.dumps(payload)), self.loop)
        except Exception:
            pass

    def close(self):
        self.accepted = False
        try:
            if self.loop and self.task:
                self.loop.call_soon_threadsafe(self.task.cancel)
        except Exception:
            pass

# ============================================================
# BLOCK: WEBRTC — приём видео (изолированный asyncio-цикл в своём потоке)
# ============================================================
webrtc_loop = asyncio.new_event_loop() if _VIDEO_ON else None
pc = None

if webrtc_loop is not None:
    def _run_webrtc_loop():
        asyncio.set_event_loop(webrtc_loop)
        webrtc_loop.run_forever()
    threading.Thread(target=_run_webrtc_loop, daemon=True, name="webrtc-loop").start()

    async def create_answer(offer_sdp, offer_type):
        global pc
        pc = RTCPeerConnection(configuration=RTCConfiguration(iceServers=[]))

        @pc.on("track")
        def on_track(track):
            if track.kind != "video": return
            async def receive_frames():
                while True:
                    try:
                        frame = await track.recv()
                        loop = asyncio.get_running_loop()   # цикл этого потока
                        img = await loop.run_in_executor(None, frame.to_image)
                        img.thumbnail((Settings["SCREEN_MAX_W"], Settings["SCREEN_MAX_H"]))
                        buf = io.BytesIO()
                        img.save(buf, format="JPEG", quality=Settings["JPEG_QUALITY"])
                        b64 = base64.b64encode(buf.getvalue()).decode()
                        if _frame_callback:
                            _frame_callback(None, {"data": b64, "w": img.width, "h": img.height})
                    except Exception:
                        break
            asyncio.ensure_future(receive_frames())

        await pc.setRemoteDescription(RTCSessionDescription(sdp=offer_sdp, type=offer_type))
        answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)
        return pc.localDescription
else:
    async def create_answer(offer_sdp, offer_type):
        return None

# ============================================================
# BLOCK: EVENTS — плагины из events/ и планировщик (Dumb Agent)
# ============================================================
# Клиент ничего не знает про расписания: панель держит таймеры,
# читает плагины и присылает агенту только готовый код (exec_script).
EVENTS = {}                  # id -> нормализованное событие
_events_lock = threading.Lock()
_scheduler_thread = None
_target_provider = None      # GUI сообщает, какой клиент выбран
_plugin_mtimes = {}          # файл -> время изменения на момент последней загрузки

def set_target_provider(fn):
    global _target_provider
    _target_provider = fn

def events_dir_path():
    # Для одного файла: встроенные плагины распаковываются во временную папку,
    # а если рядом лежит настоящая events/ — используется она.
    _override = os.environ.get("RC_EVENTS_DIR")
    if _override:
        return _override
    return os.path.join(base_dir(), Settings["EVENTS_DIR"])

def ensure_events_dir():
    """Папка плагинов создаётся автоматически (пустой, если её не было)."""
    path = events_dir_path()
    try:
        os.makedirs(path, exist_ok=True)
    except Exception as e:
        _log(f"[!] Не удалось создать папку плагинов {path}: {e}")
    return path

def log_admin_event(text, level="input"):
    """Запись в журнал панели из любого потока (через GUI-очередь)."""
    if not Settings["LOG_INPUT"] and level == "input":
        return
    if _log_callback:
        _log_callback("ADMIN", level, text, "")
    else:
        _log(f"[{level.upper()}] {text}")

def _parse_when(value):
    """'2026-11-13 09:00', '13.11.2026 09:00' или '09:00' -> unix time."""
    if value in (None, ""): return None
    text = str(value).strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M"):
        try:
            return time.mktime(time.strptime(text, fmt))
        except Exception:
            continue
    try:                                  # только время: сегодня
        t = time.strptime(text, "%H:%M")
        now = time.localtime()
        return time.mktime((now.tm_year, now.tm_mon, now.tm_mday,
                            t.tm_hour, t.tm_min, 0, 0, 0, -1))
    except Exception:
        return None

def _normalize_event(raw, source):
    """Привести запись из EVENTS плагина к единому виду. Возвращает (event, error)."""
    if not isinstance(raw, dict):
        return None, "EVENTS должен содержать словари"
    eid = str(raw.get("id", "")).strip()
    if not eid:
        return None, "пропущено событие без id"
    payload = str(raw.get("payload", ""))
    if not payload.strip():
        return None, f"{eid}: пустой payload"
    etype = str(raw.get("type", "MANUAL")).upper()
    if etype not in ("MANUAL", "ONCE", "RECURRING"):
        return None, f"{eid}: неизвестный type {etype}"
    stype = str(raw.get("script_type", "cmd")).lower()
    if stype not in ("cmd", "python"):
        return None, f"{eid}: неизвестный script_type {stype}"
    ev = {
        "id": eid,
        "name": str(raw.get("name") or eid),
        "type": etype,
        "script_type": stype,
        "payload": payload,
        "targets": "all" if str(raw.get("targets", "selected")).lower() == "all" else "selected",
        "source": source,
        "enabled": bool(raw.get("enabled", False)),
        "action": bool(raw.get("action", False)),
        "next_run": time.time(),
        "fired": False,
        "run_at": None,
        "interval": 0,
        "error": "",
    }
    if etype == "RECURRING":
        try:
            ev["interval"] = max(5, int(raw.get("interval", 300)))
        except Exception:
            ev["interval"] = 300
        ev["next_run"] = time.time() + ev["interval"]
    elif etype == "ONCE":
        when = _parse_when(raw.get("at") or raw.get("when"))
        if when is None:
            return None, f"{eid}: не разобрал дату at={raw.get('at')!r}"
        ev["run_at"] = when
    return ev, ""

def load_all_plugins():
    """Подгрузить все *.py из events/ и заменить список событий.

    Включённые таймеры и отметки о срабатывании сохраняются по id:
    «Перезагрузить плагины» не должно молча выключать расписание.
    """
    if not Settings["ENABLE_EVENTS"]:
        return {}
    ensure_events_dir()
    with _events_lock:
        previous = dict(EVENTS)
        prev_mtimes = dict(_plugin_mtimes)
    loaded, problems = {}, []
    new_mtimes = {}
    for path in sorted(glob.glob(os.path.join(events_dir_path(), "*.py"))):
        base = os.path.basename(path)
        if base.startswith("_"):
            continue
        try:
            mtime = os.path.getmtime(path)
        except Exception:
            mtime = 0
        new_mtimes[base] = mtime
        changed = prev_mtimes.get(base) != mtime
        mod_name = "events_plugin_" + re.sub(r"\W+", "_", os.path.splitext(base)[0])
        try:
            spec = importlib.util.spec_from_file_location(mod_name, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception as e:
            problems.append((base, f"{type(e).__name__}: {e}"))
            continue
        raw_events = getattr(module, "EVENTS", None)
        if not isinstance(raw_events, (list, tuple)):
            problems.append((base, "нет списка EVENTS"))
            continue
        for raw in raw_events:
            ev, err = _normalize_event(raw, base)
            if ev is None:
                problems.append((base, err)); continue
            if ev["id"] in loaded:
                problems.append((base, f"id «{ev['id']}» уже занят")); continue
            old = previous.get(ev["id"])
            # Если файл НЕ менялся — сохраняем то, что пользователь нащёлкал в панели.
            # Если файл изменили — побеждают значения из плагина (в т.ч. "enabled": True).
            if old and not changed:
                ev["enabled"] = bool(old.get("enabled", ev["enabled"]))
                ev["fired"] = bool(old.get("fired", False))
                if old.get("run_at"): ev["run_at"] = old["run_at"]
                if old.get("next_run"): ev["next_run"] = old["next_run"]
            loaded[ev["id"]] = ev
    with _events_lock:
        EVENTS.clear(); EVENTS.update(loaded)
        _plugin_mtimes.clear(); _plugin_mtimes.update(new_mtimes)
    log_admin_event(f"Плагины загружены: событий {len(loaded)}, проблем {len(problems)}")
    for fname, err in problems:
        log_admin_event(f"Плагин {fname}: {err}", "error")
    return loaded

def list_events():
    with _events_lock:
        items = list(EVENTS.values())
    return sorted(items, key=lambda e: (e["type"], e["name"].lower()))

def event_next_text(ev):
    if ev["type"] == "MANUAL":
        return "вручную"
    if ev["type"] == "ONCE":
        return "сработает " + time.strftime("%d.%m %H:%M", time.localtime(ev["run_at"] or 0))
    if not ev.get("enabled"):
        return "таймер выключен"
    return time.strftime("%d.%m %H:%M:%S", time.localtime(ev["next_run"]))

def set_event_enabled(event_id, enabled):
    with _events_lock:
        ev = EVENTS.get(event_id)
    if not ev:
        return False
    ev["enabled"] = bool(enabled)
    if ev["enabled"]:
        if ev["type"] == "RECURRING":
            ev["next_run"] = time.time()
        elif ev["type"] == "ONCE" and ev["run_at"]:
            now = time.time()
            if ev["run_at"] < now and not ev["fired"]:
                ev["run_at"] = now      # просроченное сработает сразу
    return True

def run_event(event_id, cid=None):
    """Отправить выбранному/всем клиентам готовый скрипт события."""
    if not Settings["ENABLE_EVENTS"]:
        return {"status": "error", "data": "события отключены (ENABLE_EVENTS = False)"}
    with _events_lock:
        ev = EVENTS.get(event_id)
    if not ev:
        return {"status": "error", "data": f"событие «{event_id}» не найдено"}

    if cid:
        targets = [cid]
    elif ev["targets"] == "all":
        targets = list_clients()
    else:
        chosen = _target_provider() if _target_provider else None
        targets = [chosen] if chosen else []

    if not targets:
        log_admin_event(f"Событие «{ev['name']}»: нет клиента — запускать негде", "warning")
        return {"status": "error", "data": "нет клиента: выберите устройство слева или включите targets=all"}

    sent, errors = [], []
    for target in targets:
        caps = client_features(target)
        if not caps.get("scripts", True):
            errors.append(f"{target}: клиент запретил скрипты (ENABLE_REMOTE_SCRIPTS = False)")
            continue
        try:
            send_action(target, {"action": "exec_script",
                                 "script_type": ev["script_type"],
                                 "payload": ev["payload"],
                                 "event_id": ev["id"],
                                 "timeout": Settings["SCRIPT_TIMEOUT"]})
            sent.append(target)
        except Exception as e:
            errors.append(f"{target}: {e}")

    tail = f"; ошибки: {'; '.join(errors)}" if errors else ""
    if sent:
        log_admin_event(f"Событие «{ev['name']}» ({ev['script_type']}) отправлено: {', '.join(sent)}{tail}")
        return {"status": "ok", "sent": sent, "errors": errors, "event": event_id}
    log_admin_event(f"Событие «{ev['name']}» не отправлено{tail}", "error")
    return {"status": "error", "data": "; ".join(errors) or "не отправлено", "errors": errors}

def scheduler_tick(now=None):
    """Один проход планировщика. Возвращает список сработавших id."""
    fired = []
    now = time.time() if now is None else now
    with _events_lock:
        items = list(EVENTS.values())
    for ev in items:
        if not ev.get("enabled"):
            continue
        if ev["type"] == "RECURRING" and now >= ev["next_run"]:
            ev["next_run"] = now + max(5, ev["interval"])
            if run_event(ev["id"]).get("status") == "ok":
                fired.append(ev["id"])
        elif ev["type"] == "ONCE" and ev.get("run_at") and not ev.get("fired") and now >= ev["run_at"]:
            ev["fired"] = True
            if run_event(ev["id"]).get("status") == "ok":
                fired.append(ev["id"])
    return fired

def start_scheduler():
    global _scheduler_thread
    if not (Settings["ENABLE_EVENTS"] and Settings["ENABLE_SCHEDULER"]):
        return None
    if _scheduler_thread and _scheduler_thread.is_alive():
        return _scheduler_thread

    def loop():
        while True:
            try:
                scheduler_tick()
            except Exception as e:
                _log(f"[!] Планировщик: {e}")
            time.sleep(float(Settings["SCHEDULER_INTERVAL"]))

    _scheduler_thread = threading.Thread(target=loop, daemon=True, name="scheduler")
    _scheduler_thread.start()
    return _scheduler_thread

if not Settings["ENABLE_EVENTS"]:
    # заглушки: приложение работает, просто без событий
    def load_all_plugins(): return {}
    def list_events(): return []
    def event_next_text(ev): return "—"
    def set_event_enabled(event_id, enabled): return False
    def run_event(event_id, cid=None): return {"status": "error", "data": "события отключены"}
    def scheduler_tick(now=None): return []
    def start_scheduler(): return None
    def ensure_events_dir(): return events_dir_path()

# ============================================================
# BLOCK: THEME — только внешний вид (цвета, шрифты, стили ttk)
# ============================================================
UI_THEMES = {
    "dark": {"bg": "#0f1117", "panel": "#161a22", "card": "#1e2431", "field": "#0b0d13",
             "border": "#2b3244", "fg": "#e9edf5", "muted": "#8b95a9",
             "accent": "#4f8cff", "accent_hi": "#7aa9ff", "accent_fg": "#ffffff",
             "danger": "#ff6b6b", "ok": "#3ddc97", "sel": "#263e66"},
    "light": {"bg": "#eef1f7", "panel": "#ffffff", "card": "#e5eaf4", "field": "#ffffff",
              "border": "#d0d7e5", "fg": "#1d2433", "muted": "#6b7488",
              "accent": "#2f6fed", "accent_hi": "#4d86f5", "accent_fg": "#ffffff",
              "danger": "#d93f3f", "ok": "#1a9d62", "sel": "#cfdffc"},
}

def apply_theme(root):
    """Применить тему к окну и ttk-виджетам. Возвращает палитру P."""
    P = dict(UI_THEMES.get(str(Settings.get("UI_THEME", "dark")).lower(), UI_THEMES["dark"]))
    fam = Settings.get("UI_FONT", "Segoe UI")
    P["font"] = (fam, 10)
    P["mono"] = ("Consolas", 10)
    P["mono_sm"] = ("Consolas", 9)

    root.configure(bg=P["bg"])
    # значения по умолчанию для обычных tk-виджетов
    root.option_add("*Background", P["bg"])
    root.option_add("*Foreground", P["fg"])
    root.option_add("*Font", P["font"])
    root.option_add("*Menu.Background", P["panel"])
    root.option_add("*Menu.Foreground", P["fg"])
    root.option_add("*Menu.activeBackground", P["accent"])
    root.option_add("*Menu.activeForeground", P["accent_fg"])
    root.option_add("*Menu.relief", "flat")
    root.option_add("*Menu.borderWidth", 0)
    root.option_add("*Menu.activeBorderWidth", 0)

    st = ttk.Style(root)
    try: st.theme_use("clam")
    except Exception: pass

    st.configure(".", background=P["bg"], foreground=P["fg"], font=P["font"],
                 bordercolor=P["border"], lightcolor=P["bg"], darkcolor=P["bg"],
                 troughcolor=P["panel"], focuscolor=P["bg"])

    # --- вкладки ---
    st.configure("TNotebook", background=P["bg"], borderwidth=0,
                 tabmargins=(0, 4, 0, 0))
    st.configure("TNotebook.Tab", background=P["panel"], foreground=P["muted"],
                 padding=(16, 8), borderwidth=0,
                 font=(P["font"][0], 9, "bold"))
    st.map("TNotebook.Tab",
           background=[("selected", P["bg"]), ("active", P["card"])],
           foreground=[("selected", P["accent_hi"]), ("active", P["fg"])])

    # --- кнопки ---
    st.configure("TButton", background=P["card"], foreground=P["fg"],
                 bordercolor=P["border"], padding=(12, 7), relief="flat",
                 borderwidth=1, font=(P["font"][0], 9))
    st.map("TButton",
           background=[("pressed", P["border"]), ("active", P["border"])],
           foreground=[("pressed", P["fg"]), ("active", P["fg"])],
           bordercolor=[("active", P["accent"])])

    st.configure("Primary.TButton", background=P["accent"], foreground=P["accent_fg"],
                 bordercolor=P["accent"], padding=(14, 8), relief="flat",
                 borderwidth=0, font=(P["font"][0], 9, "bold"))
    st.map("Primary.TButton",
           background=[("pressed", P["accent"]), ("active", P["accent_hi"]),
                       ("disabled", P["card"])],
           foreground=[("disabled", P["muted"])])

    st.configure("Ghost.TButton", background=P["panel"], foreground=P["muted"],
                 bordercolor=P["border"], padding=(10, 6), relief="flat",
                 borderwidth=1, font=(P["font"][0], 9))
    st.map("Ghost.TButton",
           background=[("active", P["card"]), ("pressed", P["card"])],
           foreground=[("active", P["fg"])])

    # --- подписи ---
    st.configure("TLabel", background=P["bg"], foreground=P["fg"])
    st.configure("Hint.TLabel", background=P["bg"], foreground=P["muted"],
                 font=(P["font"][0], 9))
    st.configure("Section.TLabel", background=P["panel"], foreground=P["fg"],
                 font=(P["font"][0], 10, "bold"))
    st.configure("Accent.TLabel", background=P["bg"], foreground=P["accent_hi"],
                 font=(P["font"][0], 10, "bold"))
    st.configure("Card.TFrame", background=P["card"])
    st.configure("Panel.TFrame", background=P["panel"])

    st.configure("TEntry", fieldbackground=P["field"], foreground=P["fg"],
                 bordercolor=P["border"], insertcolor=P["fg"], padding=6,
                 lightcolor=P["field"], darkcolor=P["field"])
    st.map("TEntry", bordercolor=[("focus", P["accent"])],
           lightcolor=[("focus", P["accent"])], darkcolor=[("focus", P["accent"])])

    st.configure("TCheckbutton", background=P["bg"], foreground=P["fg"],
                 font=(P["font"][0], 9))
    st.map("TCheckbutton",
           background=[("active", P["bg"])],
           foreground=[("active", P["accent_hi"])],
           indicatorcolor=[("selected", P["accent"]), ("!selected", P["field"])])

    st.configure("TSeparator", background=P["border"])

    # --- таблицы ---
    st.configure("Treeview", background=P["field"], fieldbackground=P["field"],
                 foreground=P["fg"], rowheight=26, borderwidth=0,
                 font=(P["font"][0], 9))
    st.map("Treeview", background=[("selected", P["sel"])],
           foreground=[("selected", P["fg"])])
    st.configure("Treeview.Heading", background=P["card"], foreground=P["muted"],
                 relief="flat", padding=(8, 6), font=(P["font"][0], 8, "bold"),
                 borderwidth=0)
    st.map("Treeview.Heading", background=[("active", P["border"])])

    for orient in ("Vertical", "Horizontal"):
        st.configure(f"{orient}.TScrollbar", background=P["card"], troughcolor=P["panel"],
                     bordercolor=P["panel"], arrowcolor=P["muted"], relief="flat",
                     width=12)
        st.map(f"{orient}.TScrollbar", background=[("active", P["border"])])
    return P

# ============================================================
# BLOCK: GUI
# ============================================================
def gui_panel():
    if not Settings["ENABLE_GUI"]:
        _log("[*] Окно отключено (ENABLE_GUI = False) — режим без интерфейса")
        return None

    port = get_bound_port() or Settings["PORT"]
    root = tk.Tk()
    P = apply_theme(root)
    root.title(f"Remote Control · {_get_local_ip()}:{port}")
    root.geometry("780x560")
    root.minsize(680, 470)
    try:
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry("+%d+%d" % (max(0, (sw - 780) // 2), max(0, (sh - 560) // 2)))
    except Exception:
        pass

    client_buffers = {}
    active_client = [None]
    active_caps = [{}]
    latest_frame = [None]
    canvas_rect = [None]
    ui_queue = queue.Queue()      # фоновые потоки кладут сюда, рисует только главный

    fam = P["font"][0]

    def _make_text(parent, font):
        """Текст + тёмный ttk-scrollbar: tk.Scrollbar на Windows рисуется белым."""
        wrap = tk.Frame(parent, bg=P["field"], highlightthickness=1,
                        highlightbackground=P["border"], highlightcolor=P["border"])
        txt = tk.Text(wrap, state="disabled", font=font, bg=P["field"], fg=P["fg"],
                      insertbackground=P["fg"], selectbackground=P["sel"],
                      selectforeground=P["fg"], bd=0, relief="flat",
                      padx=12, pady=10, highlightthickness=0, wrap="char")
        bar = ttk.Scrollbar(wrap, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=bar.set)
        txt.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        return wrap, txt

    # --- ШАПКА ---
    header = tk.Frame(root, bg=P["bg"])
    header.pack(fill="x", padx=16, pady=(14, 0))
    brand = tk.Frame(header, bg=P["bg"])
    brand.pack(side="left")
    tk.Label(brand, text="REMOTE CONTROL", bg=P["bg"], fg=P["accent_hi"],
             font=(fam, 14, "bold")).pack(anchor="w")
    tk.Label(brand, text="Панель управления агентами", bg=P["bg"], fg=P["muted"],
             font=(fam, 9)).pack(anchor="w", pady=(1, 0))
    tk.Label(header, text=f"● {_get_local_ip()}:{port}", bg=P["panel"], fg=P["ok"],
             font=P["mono_sm"], padx=12, pady=6).pack(side="right", anchor="n")
    tk.Frame(root, bg=P["border"], height=1).pack(fill="x", padx=16, pady=(12, 0))

    body = tk.Frame(root, bg=P["bg"])
    body.pack(fill="both", expand=True, padx=16, pady=(12, 14))

    # --- ЛЕВАЯ ПАНЕЛЬ ---
    left_frame = tk.Frame(body, width=258, bg=P["panel"],
                          highlightthickness=1, highlightbackground=P["border"])
    left_frame.pack(side="left", fill="y")
    left_frame.pack_propagate(False)

    lp_head = tk.Frame(left_frame, bg=P["panel"])
    lp_head.pack(fill="x", padx=12, pady=(12, 0))
    tk.Label(lp_head, text="Устройства", bg=P["panel"], fg=P["fg"],
             font=(fam, 10, "bold")).pack(side="left")
    clients_count = tk.StringVar(value="0")
    tk.Label(lp_head, textvariable=clients_count, bg=P["panel"], fg=P["accent_hi"],
             font=(fam, 10, "bold")).pack(side="right")
    tk.Label(left_frame, text="Выберите строку, чтобы управлять", bg=P["panel"],
             fg=P["muted"], font=(fam, 8), justify="left").pack(anchor="w",
                                                              padx=12, pady=(2, 8))

    client_list = ttk.Treeview(left_frame, show="tree", selectmode="browse")
    client_list.column("#0", width=222, stretch=True)
    client_list.tag_configure("online", foreground=P["fg"])
    client_list.pack(fill="both", expand=True, padx=10, pady=(0, 0))
    empty_hint = tk.Label(left_frame, text="Пока никто\nне подключён",
                          bg=P["field"], fg=P["muted"], font=(fam, 9),
                          justify="center")
    empty_hint.place(relx=0.5, rely=0.42, anchor="center")

    ttk.Button(left_frame, text="⟳  Обновить список", style="Ghost.TButton",
               command=lambda: refresh_clients(True)).pack(fill="x", padx=10,
                                                           pady=(8, 10))

    # --- ПРАВАЯ ПАНЕЛЬ ---
    right_frame = tk.Frame(body, bg=P["bg"])
    right_frame.pack(side="left", fill="both", expand=True, padx=(12, 0))

    status_var = tk.StringVar(value="Клиент не выбран — выберите устройство в списке слева")
    status_card = tk.Frame(right_frame, bg=P["card"],
                           highlightthickness=1, highlightbackground=P["border"])
    status_card.pack(fill="x", pady=(0, 10))
    tk.Frame(status_card, bg=P["accent"], width=3).pack(side="left", fill="y")
    tk.Label(status_card, textvariable=status_var, bg=P["card"], fg=P["accent_hi"],
             font=(fam, 9, "bold"), anchor="w", justify="left", padx=12, pady=9,
             wraplength=460).pack(side="left", fill="x", expand=True)

    notebook = ttk.Notebook(right_frame)
    notebook.pack(fill="both", expand=True)

    tabs = {}
    output_box = entry = cmd_var = None
    canvas = None
    log_box = None

    # ВКЛАДКА: ТЕРМИНАЛ
    if Settings["ENABLE_SHELL"]:
        tab_term = tk.Frame(notebook); notebook.add(tab_term, text=" Терминал ")
        tabs["shell"] = tab_term
        tk.Label(tab_term, text="Команды выполняются на стороне клиента.  Enter — отправить.",
                 font=(P["font"][0], 9), fg=P["muted"],
                 anchor="w", justify="left").pack(fill="x", padx=12, pady=(10, 6))
        output_wrap, output_box = _make_text(tab_term, P["mono_sm"])
        output_wrap.pack(fill="both", expand=True, padx=10, pady=(0, 2))
        bottom_term = tk.Frame(tab_term, bg=P["bg"])
        bottom_term.pack(fill="x", padx=10, pady=(8, 10))
        cmd_var = tk.StringVar()
        entry = tk.Entry(bottom_term, textvariable=cmd_var, font=P["mono"],
                         bg=P["field"], fg=P["fg"], insertbackground=P["accent"],
                         selectbackground=P["sel"], relief="flat", highlightthickness=1,
                         highlightbackground=P["border"], highlightcolor=P["accent"])
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=7)
        # Кнопка рядом с полем ввода: на узком окне она не уезжает за край.
        ttk.Button(bottom_term, text="Выполнить", style="Primary.TButton",
                   command=lambda: send_to_selected()).pack(side="right")

    def show_menu(event, widget):
        m = tk.Menu(root, tearoff=0)
        m.add_command(label="Копировать", command=lambda: widget.event_generate("<<Copy>>"))
        m.add_command(label="Вставить", command=lambda: widget.event_generate("<<Paste>>"))
        m.post(event.x_root, event.y_root)

    if output_box is not None:
        output_box.bind("<Button-3>", lambda e: show_menu(e, output_box))
        entry.bind("<Button-3>", lambda e: show_menu(e, entry))

    # ВКЛАДКА: ЭКРАН
    if Settings["ENABLE_SCREEN"]:
        tab_screen = tk.Frame(notebook); notebook.add(tab_screen, text=" Экран ")
        tabs["screen"] = tab_screen
        canvas = tk.Canvas(tab_screen, bg="black", cursor="cross", takefocus=1,
                           highlightthickness=1, highlightbackground=P["border"])
        canvas.pack(fill="both", expand=True)
        canvas.focus_set()

    # ВКЛАДКА: ЛОГИ
    log_lines = []
    errors_count = [0]
    log_status = tk.StringVar(value="Ошибок: 0 · записей: 0")
    if Settings["ENABLE_LOG"]:
        tab_log = tk.Frame(notebook); notebook.add(tab_log, text=" Логи ")
        tabs["log"] = tab_log
        tk.Label(tab_log, text="ADMIN — что нажали в панели · имя клиента — что он выполнил",
                 font=(P["font"][0], 9), fg=P["muted"]).pack(anchor="w", padx=12,
                                                             pady=(10, 6))
        log_bar = tk.Frame(tab_log, bg=P["bg"]); log_bar.pack(side="bottom", fill="x",
                                                              padx=10, pady=(8, 10))
        tk.Label(log_bar, textvariable=log_status, bg=P["bg"],
                 font=(P["font"][0], 9, "bold"), fg=P["danger"]).pack(side="left",
                                                                       padx=(2, 0))
        log_wrap, log_box = _make_text(tab_log, P["mono_sm"])
        log_wrap.pack(fill="both", expand=True, padx=10)

        def download_log():
            path = log_file_path()
            try:
                save_log_file(log_lines, path)
                messagebox.showinfo("log.txt", f"Сохранено:\n{path}\n\nСтрок: {len(log_lines)}")
            except Exception as e:
                messagebox.showerror("log.txt", f"Не удалось сохранить:\n{path}\n\n{e}")

        ttk.Button(log_bar, text="⇩ Скачать log.txt", style="Ghost.TButton",
                   command=download_log).pack(side="right")

    # ВКЛАДКА: СОБЫТИЯ (плагины из events/ + таймеры и пранки-переключатели)
    ev_status = tk.StringVar(value="")
    ev_tree = None
    ev_buttons = {}
    # Пары «включить -> выключить». Для остальных пранков снятая галочка
    # посылает общий стоп-скрипт: так работают сами плагины.
    PRANK_OFF = {
        "hide_taskbar": "show_taskbar",
        "block_mouse_clicks": "unblock_mouse_clicks",
        "freeze_mouse": "unfreeze_mouse",
        "block_win_key": "unblock_win_key",
    }
    PRANK_STOP_ALL = "stop_all_pranks"
    # Служебные «выключатели» не дублируем строками: они срабатывают
    # при снятии галочки с основного пранка.
    HIDDEN_EVENTS = set(PRANK_OFF.values()) | {PRANK_STOP_ALL}
    prank_state = {}                  # cid -> set(id включённых пранков)

    if Settings["ENABLE_EVENTS"]:
        tab_ev = tk.Frame(notebook); notebook.add(tab_ev, text=" События ")
        tabs["events"] = tab_ev
        tk.Label(tab_ev, text="Галочка включает пранк, снятая — выключает. "
                              "Двойной клик — запустить ещё раз. Действия "
                              "вроде «Спящий режим» запускаются одним кликом.",
                 font=(P["font"][0], 9), fg=P["muted"], justify="left",
                 wraplength=470).pack(fill="x", padx=12, pady=(10, 2))

        ev_status_lbl = tk.Label(tab_ev, textvariable=ev_status,
                                 font=(P["font"][0], 9, "bold"), fg=P["accent_hi"],
                                 anchor="w", justify="left", wraplength=470)
        ev_status_lbl.pack(fill="x", padx=12, pady=(1, 6))

        ev_box = tk.Frame(tab_ev); ev_box.pack(fill="both", expand=True,
                                               padx=10, pady=(0, 4))
        ev_tree = ttk.Treeview(ev_box, columns=("on", "name", "next"),
                               show="headings", height=8, selectmode="extended")
        for col, title, width, anchor, stretch in (
                ("on", "Вкл", 44, "center", False),
                ("name", "Событие / пранк", 230, "w", True),
                ("next", "Состояние", 120, "w", False)):
            ev_tree.heading(col, text=title, anchor=anchor)
            ev_tree.column(col, width=width, minwidth=36 if col == "on" else 70,
                           anchor=anchor, stretch=stretch)
        ev_tree.tag_configure("on", foreground=P["ok"])
        ev_tree.tag_configure("off", foreground=P["muted"])
        ev_tree.tag_configure("manual", foreground=P["fg"])
        ev_tree.tag_configure("action", foreground=P["accent_hi"])
        ev_sb = ttk.Scrollbar(ev_box, orient="vertical", command=ev_tree.yview)
        ev_tree.configure(yscrollcommand=ev_sb.set)
        ev_tree.pack(side="left", fill="both", expand=True)
        ev_sb.pack(side="right", fill="y")

        ev_bar = tk.Frame(tab_ev); ev_bar.pack(fill="x", padx=10, pady=(4, 10))
        for _col in range(3):
            ev_bar.columnconfigure(_col, weight=1)

        def _prank_set():
            cid = active_client[0]
            if not cid:
                return set()
            return prank_state.setdefault(cid, set())

        def _is_prank_on(eid):
            return eid in _prank_set()

        def refresh_events():
            if ev_tree is None: return
            seen = set()
            shown = 0
            for ev in list_events():
                if ev["id"] in HIDDEN_EVENTS:
                    continue
                shown += 1
                if ev.get("action"):
                    state = "▶"
                    tag = "action"
                    nxt = "действие"
                elif ev["type"] == "MANUAL":
                    on = _is_prank_on(ev["id"])
                    state = "☑" if on else "☐"
                    tag = "on" if on else "off"
                    nxt = "включён" if on else "выключен"
                else:
                    on = bool(ev.get("enabled"))
                    state = "☑" if on else "☐"
                    tag = "on" if on else "off"
                    nxt = event_next_text(ev)
                values = (state, ev["name"], nxt)
                # Обновляем строку на месте: нет мигания и не сбрасывается
                # выделение, пока планировщик обновляет список.
                if ev_tree.exists(ev["id"]):
                    ev_tree.item(ev["id"], values=values, tags=(tag,))
                else:
                    ev_tree.insert("", "end", iid=ev["id"], tags=(tag,),
                                   values=values)
                seen.add(ev["id"])
            for iid in ev_tree.get_children():
                if iid not in seen:
                    ev_tree.delete(iid)
            enabled = sum(
                1 for e in list_events()
                if e["id"] not in HIDDEN_EVENTS and not e.get("action") and
                (e.get("enabled") if e["type"] != "MANUAL"
                 else _is_prank_on(e["id"])))
            if shown:
                ev_status.set(f"Событий: {shown} · включено: {enabled}")
            else:
                ev_status.set("Плагинов нет: положите .py в папку events "
                              "и нажмите «Плагины»")

        def toggle_events(ids):
            """Галочка: включить/выключить пранк; у таймеров — вкл/выкл таймер."""
            if not ids:
                return
            cid = active_client[0]
            if not cid:
                ev_status.set("Сначала выберите устройство в списке слева")
                return
            changed = 0
            for eid in ids:
                ev = EVENTS.get(eid)
                if not ev:
                    continue
                if ev.get("action"):
                    res = run_event(eid, cid=cid)
                    if res.get("status") == "ok":
                        changed += 1
                    else:
                        ev_status.set("Не удалось выполнить: "
                                      + str(res.get("data", ""))[:140])
                        break
                    continue
                if ev["type"] != "MANUAL":
                    set_event_enabled(eid, not ev.get("enabled"))
                    changed += 1
                    continue
                if _is_prank_on(eid):
                    off_id = PRANK_OFF.get(eid, PRANK_STOP_ALL)
                    if off_id not in EVENTS:
                        off_id = PRANK_STOP_ALL
                    res = run_event(off_id, cid=cid)
                    if res.get("status") == "ok":
                        if off_id == PRANK_STOP_ALL:
                            prank_state[cid] = set()
                        else:
                            _prank_set().discard(eid)
                        changed += 1
                    else:
                        ev_status.set("Не удалось выключить: "
                                      + str(res.get("data", ""))[:140])
                        break
                else:
                    res = run_event(eid, cid=cid)
                    if res.get("status") == "ok":
                        _prank_set().add(eid)
                        changed += 1
                    else:
                        ev_status.set("Не удалось включить: "
                                      + str(res.get("data", ""))[:140])
                        break
            def _after_toggle():
                refresh_events()
                if changed:
                    ev_status.set(f"Переключено: {changed}")
            root.after(1, _after_toggle)

        def on_event_click(event):
            if ev_tree is None: return
            row = ev_tree.identify_row(event.y)
            col = ev_tree.identify_column(event.x)
            if row and col == "#1":
                toggle_events([row])

        def on_event_space(_event=None):
            if ev_tree is None: return "break"
            toggle_events(list(ev_tree.selection()))
            return "break"

        def on_event_double(event):
            if ev_tree is None: return
            row = ev_tree.identify_row(event.y)
            col = ev_tree.identify_column(event.x)
            if not row or col == "#1":
                return          # по чекбоксу двойной клик не запускает повторно
            run_events([row])

        def run_events(ids):
            if not ids:
                ev_status.set("Сначала выберите событие в списке")
                return
            sent, failed = 0, []
            for eid in ids:
                res = run_event(eid)
                if res.get("status") == "ok":
                    sent += 1
                else:
                    failed.append(f"{eid}: {res.get('data', '')}")
            if failed:
                ev_status.set(f"Запущено: {sent} · не отправлено: "
                              f"{'; '.join(failed)[:180]}")
            else:
                ev_status.set(f"Запущено событий: {sent}")
            refresh_events()

        def run_selected_event():
            if ev_tree is None: return
            run_events(list(ev_tree.selection()))

        def stop_all_pranks():
            cid = active_client[0]
            if not cid:
                ev_status.set("Сначала выберите устройство в списке слева")
                return
            res = run_event(PRANK_STOP_ALL, cid=cid)
            if res.get("status") == "ok":
                prank_state[cid] = set()
                ev_status.set("Все пранки выключены")
            else:
                ev_status.set("Не удалось остановить: "
                              + str(res.get("data", ""))[:140])
            refresh_events()

        def reload_plugins():
            load_all_plugins()
            refresh_events()
            ev_status.set(f"Плагины перезагружены · событий: {len(EVENTS)}")

        ttk.Button(ev_bar, text="▶  Запустить", style="Primary.TButton",
                   command=run_selected_event).grid(
            row=0, column=0, sticky="ew", padx=(0, 4))
        ttk.Button(ev_bar, text="■  Стоп все", style="Ghost.TButton",
                   command=stop_all_pranks).grid(
            row=0, column=1, sticky="ew", padx=4)
        ttk.Button(ev_bar, text="⟳  Плагины", style="Ghost.TButton",
                   command=reload_plugins).grid(
            row=0, column=2, sticky="ew", padx=(4, 0))

        ev_tree.bind("<ButtonRelease-1>", on_event_click)
        ev_tree.bind("<Double-1>", on_event_double)
        ev_tree.bind("<space>", on_event_space)
        ev_buttons["refresh"] = refresh_events
        ev_buttons["reload"] = reload_plugins
    else:
        ev_buttons = {}

    def _current_tab():
        try:
            return notebook.nametowidget(notebook.select())
        except Exception:
            return None

    def refresh_clients(force=False):
        current = list_clients()
        sel = active_client[0]
        for iid in client_list.get_children():
            if iid not in current:
                client_list.delete(iid)
        for c in current:
            if not client_list.exists(c):
                client_list.insert("", "end", iid=c, text="  ●  " + c,
                                   tags=("online",))
        if sel in current:
            client_list.selection_set(sel)
        clients_count.set(str(len(current)))
        if current:
            empty_hint.place_forget()
        else:
            empty_hint.place(relx=0.5, rely=0.42, anchor="center")

    def _caps_text(caps):
        off = []
        if not caps.get("shell", True): off.append("терминал выкл.")
        if not caps.get("screen", True): off.append("экран выкл.")
        if not caps.get("mouse", True): off.append("мышь выкл.")
        if not caps.get("keyboard", True): off.append("клавиатура выкл.")
        mode = str(caps.get("mouse_mode", "")).upper()
        if mode == "BACKGROUND":
            off.append("мышь: фоновая")
        elif mode == "PHYSICAL":
            off.append("мышь: двигает курсор")
        return ", ".join(off)

    def _self_control_blocked(cid):
        return client_is_self(cid) and not Settings["ALLOW_SELF_CONTROL"]

    def on_client_select(event):
        sel = client_list.selection()
        if not sel: return
        cid = sel[0]
        if active_client[0] == cid: return

        if active_client[0] and "screen" in tabs:
            try: send_action(active_client[0], {"action": "stream_stop"})
            except Exception: pass

        active_client[0] = cid
        active_caps[0] = client_features(cid)
        note = _caps_text(active_caps[0])
        if _self_control_blocked(cid):
            status_var.set(f"{cid} · это ваш же ПК: ввод отключён (ALLOW_SELF_CONTROL=False)")
        else:
            status_var.set(f"Активен: {cid}" + (f" · {note}" if note else ""))
        _log_admin(f"Выбран клиент: {cid}")
        if ev_buttons.get("refresh"):
            ev_buttons["refresh"]()

        if output_box is not None:
            output_box.configure(state="normal")
            output_box.delete("1.0", tk.END)
            if cid in client_buffers:
                output_box.insert(tk.END, client_buffers[cid])
            else:
                output_box.insert(tk.END,
                    "Готов к работе. Введите команду ниже и нажмите Enter.\n"
                    "Вывод команды появится здесь.\n")
            if _self_control_blocked(cid):
                output_box.insert(tk.END,
                    "\n[!] Клиент и панель запущены на одном компьютере.\n"
                    "    Мышь и клавиатура отключены: команды двигали бы тот же курсор\n"
                    "    и возвращались обратно (курсор «улетает», символы зацикливаются).\n"
                    "    Варианты: запустить клиент на другой машине, либо, осознанно,\n"
                    "    поставить ALLOW_SELF_CONTROL = True в Settings панели.\n")
            output_box.configure(state="disabled")

        if canvas is not None:
            canvas.delete("all")
            latest_frame[0] = None
            canvas_rect[0] = None
            canvas.focus_set()
            _cw = max(canvas.winfo_width(), 200) // 2
            _ch = max(canvas.winfo_height(), 200) // 2
            if not active_caps[0].get("screen", True):
                canvas.create_text(_cw, _ch, text="Клиент отключил передачу экрана\n(ENABLE_SCREEN = False)",
                                   fill="orange", justify="center")
            else:
                canvas.create_text(_cw, _ch, text="Подключаю видеопоток…", fill="white")
                try: send_action(cid, {"action": "stream_start"})
                except Exception as e:
                    canvas.create_text(_cw, _ch + 40, text=f"Не удалось запросить видео: {e}", fill="#ff8080")

    client_list.bind("<<TreeviewSelect>>", on_client_select)

    def _append_ui(cid, text):
        client_buffers.setdefault(cid, "")
        client_buffers[cid] += f"\n{text}\n"
        if cid == active_client[0] and output_box is not None:
            output_box.configure(state="normal")
            output_box.insert(tk.END, f"\n{text}\n")
            output_box.see(tk.END)
            output_box.configure(state="disabled")

    set_output_callback(lambda cid, txt: ui_queue.put(("output", cid, None, txt)))

    def _append_log(cid, level, text, host=""):
        if log_box is None: return
        ts = time.strftime("%H:%M:%S")
        full_ts = time.strftime("%Y-%m-%d %H:%M:%S")
        # в файле — полный идентификатор, на экране — короткое имя, если оно однозначно
        host_name = str(cid).split("@")[0]
        same_host = [c for c in list_clients() if str(c).split("@")[0] == host_name]
        shown = host_name if len(same_host) <= 1 else cid
        log_lines.append(f"[{full_ts}] {cid} | {str(level).upper()} | {text}")
        if len(log_lines) > 20000:      # страховка от раздувания файла
            del log_lines[:5000]
        if str(level).lower() in ("error", "critical"):
            errors_count[0] += 1
            if _current_tab() is not tabs.get("log"):
                notebook.tab(tabs["log"], text=f" Логи ({errors_count[0]}) ")
        log_status.set(f"Ошибок: {errors_count[0]} · записей: {len(log_lines)}")
        log_box.configure(state="normal")
        log_box.insert(tk.END, f"[{ts}] {shown} {str(level).upper()}: {text}\n")
        log_box.see(tk.END)
        log_box.configure(state="disabled")

    set_log_callback(lambda cid, level, text, host: ui_queue.put(("log", cid, level, text)))

    def _log_admin(text, level="input"):
        """Запись «что нажал админ». Источник в журнале — ADMIN."""
        if not Settings["LOG_INPUT"]:
            return
        _append_log("ADMIN", level, text, "")

    def _poll_ui():
        """Единственное место, где фоновые события попадают в Tk (в главном потоке)."""
        while True:
            try:
                kind, cid, level, text = ui_queue.get_nowait()
            except queue.Empty:
                break
            try:
                if kind == "output":
                    _append_ui(cid, text)
                else:
                    _append_log(cid, level, text)
            except Exception:
                pass
        root.after(50, _poll_ui)

    def _handle_webrtc_offer(cid, msg):
        if cid != active_client[0]: return
        if not _VIDEO_ON: return
        if not active_caps[0].get("screen", True): return

        async def do_answer():
            answer = await create_answer(msg["sdp"], msg["sdp_type"])
            if answer is not None:
                send_action(cid, {"action": "webrtc_answer", "sdp": answer.sdp, "sdp_type": answer.type})
        asyncio.run_coroutine_threadsafe(do_answer(), webrtc_loop)

    def _on_frame(cid, msg):
        if "sdp" in msg:
            _handle_webrtc_offer(cid, msg)
        else:
            latest_frame[0] = msg

    set_frame_callback(_on_frame)

    def send_to_selected():
        if output_box is None: return
        cid, cmd = active_client[0], cmd_var.get().strip()
        if not cid:
            output_box.configure(state="normal")
            output_box.insert(tk.END, "\n[!] Сначала выберите клиента в списке слева.\n")
            output_box.see(tk.END)
            output_box.configure(state="disabled")
            return
        if not cmd: return
        if not active_caps[0].get("shell", True):
            _append_ui(cid, "[!] Клиент запретил терминал (ENABLE_SHELL = False). Команда не отправлена.")
            return
        try:
            send_command(cid, cmd); cmd_var.set("")
            output_box.configure(state="normal")
            output_box.insert(tk.END, f"\n> {cmd}\n")
            output_box.see(tk.END); output_box.configure(state="disabled")
            _log_admin(f"Команда: {cmd}")
        except Exception as e:
            _append_ui(cid, f"[!] Команда не отправлена: {e}")
            _log_admin(f"Команда: не отправлена — {e}", "error")

    if entry is not None:
        entry.bind("<Return>", lambda e: send_to_selected())

    # Рендер видеопотока (только через root.after — главный поток не блокируем)
    def render_loop():
        msg = latest_frame[0]
        if msg and active_client[0] and canvas is not None:
            latest_frame[0] = None
            cw, ch = canvas.winfo_width(), canvas.winfo_height()
            if cw < 100:
                root.after(30, render_loop); return
            try:
                img = Image.open(io.BytesIO(base64.b64decode(msg["data"])))
                ow, oh = msg["w"], msg["h"]
                ratio = min(cw / ow, ch / oh)
                nw, nh = int(ow * ratio), int(oh * ratio)
                img = img.resize((nw, nh), Image.Resampling.BILINEAR)
                tk_img = ImageTk.PhotoImage(img)
                canvas.delete("all")
                canvas.create_image(cw // 2, ch // 2, image=tk_img, anchor="center")
                canvas.image = tk_img
                canvas_rect[0] = (cw // 2 - nw // 2, ch // 2 - nh // 2, nw, nh, ow, oh)
            except Exception:
                pass
        root.after(30, render_loop)

    if canvas is not None:
        render_loop()

    mouse_state = {"down": False, "last_move": 0.0}
    key_state = {"sig": None, "ts": 0.0}
    warned = set()

    def _mouse_rel(event, clamp=False):
        """Координаты курсора в видео -> доля 0..1 (не зависит от размера превью)."""
        if not canvas_rect[0]: return None
        cx, cy, nw, nh, ow, oh = canvas_rect[0]
        inside = cx <= event.x <= cx + nw and cy <= event.y <= cy + nh
        if not inside and not clamp: return None
        ex = min(max(event.x, cx), cx + nw)
        ey = min(max(event.y, cy), cy + nh)
        return (ex - cx) / max(nw, 1), (ey - cy) / max(nh, 1), ow, oh

    def _mouse_allowed():
        cid = active_client[0]
        if not cid: return None
        if not Settings["ENABLE_MOUSE"]: return None
        if not active_caps[0].get("mouse", True):
            if "mouse" not in warned:
                warned.add("mouse")
                _append_ui(cid, "[!] Клиент запретил управление мышью (ENABLE_MOUSE = False). "
                                "Клики не отправляются.")
            return None
        if _self_control_blocked(cid):
            # курсор физически тот же самый: команда двигает его же и он «улетает»
            return None
        return cid

    _MOUSE_NAMES = {
        "down": "ЛКМ нажата", "up": "ЛКМ отпущена",
        "right_down": "ПКМ нажата", "right_up": "ПКМ отпущена",
        "click": "клик", "double_click": "двойной клик",
    }

    def _send_mouse(ev, event, clamp=False):
        cid = _mouse_allowed()
        if not cid: return
        rel = _mouse_rel(event, clamp)
        if not rel: return
        xr, yr, ow, oh = rel
        try:
            send_action(cid, {"action": "mouse", "event": ev, "xr": xr, "yr": yr,
                              "x": int(xr * ow), "y": int(yr * oh)})
            if ev != "move":      # движения не пишем: до 30 строк в секунду
                _log_admin(f"Мышь: {_MOUSE_NAMES.get(ev, ev)} ({xr:.3f}, {yr:.3f})")
        except Exception as e:
            _append_ui(cid, f"[!] Клик не отправлен: {e}")
            _log_admin(f"Мышь: {_MOUSE_NAMES.get(ev, ev)} — не отправлено: {e}", "error")

    def on_mouse_down(event):
        canvas.focus_set()
        mouse_state["down"] = True
        _send_mouse("down", event)

    def on_mouse_up(event):
        mouse_state["down"] = False
        _send_mouse("up", event, clamp=True)

    def on_mouse_move(event):
        # тащим окно/файл: сообщения о движении, но не чаще ~30 раз в секунду
        if not mouse_state["down"]: return
        now = time.time()
        if now - mouse_state["last_move"] < 0.033: return
        mouse_state["last_move"] = now
        _send_mouse("move", event, clamp=True)

    def on_right_down(event):
        canvas.focus_set()
        _send_mouse("right_down", event)

    def on_right_up(event):
        _send_mouse("right_up", event, clamp=True)

    def on_wheel(event):
        cid = _mouse_allowed()
        if not cid: return
        rel = _mouse_rel(event)
        if not rel: return
        xr, yr, ow, oh = rel
        direction = "вверх" if event.delta > 0 else "вниз"
        try:
            send_action(cid, {"action": "mouse", "event": "scroll", "xr": xr, "yr": yr,
                              "dx": 0, "dy": -1 if event.delta > 0 else 1,
                              "x": int(xr * ow), "y": int(yr * oh)})
            _log_admin(f"Колесо: {direction} ({xr:.3f}, {yr:.3f})")
        except Exception as e:
            _log_admin(f"Колесо: не отправлено — {e}", "error")

    _KEYSYM_MAP = {
        "Return": "enter", "KP_Enter": "enter", "BackSpace": "backspace", "Tab": "tab",
        "Escape": "esc", "Delete": "delete", "Insert": "insert", "space": "space",
        "Up": "up", "Down": "down", "Left": "left", "Right": "right",
        "Home": "home", "End": "end", "Prior": "pageup", "Next": "pagedown",
        "F1": "f1", "F2": "f2", "F3": "f3", "F4": "f4", "F5": "f5", "F6": "f6",
        "F7": "f7", "F8": "f8", "F9": "f9", "F10": "f10", "F11": "f11", "F12": "f12",
        # Win-клавиша: Tk отдаёт её как Super/Meta, агент знает имя "win"
        "Super_L": "win", "Super_R": "win", "Win_L": "win", "Win_R": "win",
        "Meta_L": "win", "Meta_R": "win",
    }

    def _win_held():
        """Зажата ли Win прямо сейчас (Tk её в event.state не отдаёт)."""
        if sys.platform != "win32": return False
        try:
            import ctypes
            return bool(ctypes.windll.user32.GetAsyncKeyState(0x5B) & 0x8000)   # VK_LWIN
        except Exception:
            return False

    def on_canvas_key(event):
        cid = active_client[0]
        if not cid: return
        if not Settings["ENABLE_KEYBOARD"]: return
        if not active_caps[0].get("keyboard", True):
            if "kbd_caps" not in warned:
                warned.add("kbd_caps")
                _append_ui(cid, "[!] Клиент запретил ввод с клавиатуры (ENABLE_KEYBOARD = False). "
                                "Нажатия не отправляются.")
            return
        if _self_control_blocked(cid):
            # то же, что с мышью: WM_CHAR вернётся в это же окно и зациклится
            if "kbd" not in warned:
                warned.add("kbd")
                _append_ui(cid, "[!] Клавиатура отключена: клиент на этом же ПК, "
                                "символы возвращались бы в панель по кругу.\n"
                                "    Нужен ввод — запустите клиент на другой машине.")
            return
        mods = []
        if event.state & 0x0004: mods.append("ctrl")
        if event.state & 0x0008 or event.state & 0x20000: mods.append("alt")
        if _win_held(): mods.append("win")      # Win+R, Win+E, Win+D и т.п.
        name = _KEYSYM_MAP.get(event.keysym)
        # защита от петли: один и тот же символ чаще раза в 20 мс — это эхо, не человек
        now = time.time()
        sig = name or (event.char or "")
        if sig and key_state["sig"] == sig and now - key_state["ts"] < 0.02:
            return
        key_state["sig"], key_state["ts"] = sig, now
        try:
            if name:
                send_action(cid, {"action": "keyboard", "event": "press", "key": name, "mods": mods})
                _log_admin("Клавиша: " + ("+".join(mods + [name]) if mods else name))
            elif event.char and event.char.isprintable():
                send_action(cid, {"action": "keyboard", "event": "type", "text": event.char})
                _log_admin(f"Клавиша: «{event.char}»")
        except Exception as e:
            _log_admin(f"Клавиша: не отправлена — {e}", "error")

    if canvas is not None:
        canvas.bind("<ButtonPress-1>", on_mouse_down)
        canvas.bind("<B1-Motion>", on_mouse_move)
        canvas.bind("<ButtonRelease-1>", on_mouse_up)
        canvas.bind("<ButtonPress-3>", on_right_down)
        canvas.bind("<ButtonRelease-3>", on_right_up)
        canvas.bind("<MouseWheel>", on_wheel)
        canvas.bind("<Key>", on_canvas_key)

    def on_tab_changed(_event=None):
        if canvas is not None and _current_tab() is tabs.get("screen"):
            canvas.focus_set()
        if log_box is not None and _current_tab() is tabs.get("log"):
            notebook.tab(tabs["log"], text=" Логи ")
    notebook.bind("<<NotebookTabChanged>>", on_tab_changed)

    def open_pair_view(ip, port):
        """Экран sys_adm_to_pair по WebSocket: их кадры, их формат ввода."""
        if Image is None:
            messagebox.showwarning("Нужен Pillow",
                                   "JPEG-кадры этого протокола разбирает Pillow:\n"
                                   "  py -3.13 -m pip install pillow")
            return
        if not pair_view_available():
            messagebox.showwarning("Нужен websockets",
                                   "Экран sys_adm_to_pair идёт по WebSocket:\n"
                                   "  py -3.13 -m pip install websockets")
            return

        win = tk.Toplevel(root)
        win.title(f"sys_adm_to_pair — {ip}:{port}")
        win.geometry("700x500")
        win.minsize(520, 360)
        win.configure(bg=P["bg"])

        top = tk.Frame(win, bg=P["panel"]); top.pack(fill="x")
        status_var = tk.StringVar(value="Подключение…")
        status_lbl = tk.Label(top, textvariable=status_var, bg=P["panel"], fg=P["muted"],
                              font=(P["font"][0], 10, "bold"))
        status_lbl.pack(side="left", padx=10, pady=8)
        tk.Label(top, text="кликните по экрану — ввод уйдёт на тот ПК",
                 bg=P["panel"], fg=P["muted"], font=(P["font"][0], 8)).pack(side="left")
        ttk.Button(top, text="Закрыть", command=win.destroy).pack(side="right", padx=8, pady=6)

        canvas = tk.Canvas(win, bg="black", highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        canvas.focus_set()

        latest = {"frame": None, "status": None, "level": "info"}
        box_lock = threading.Lock()
        geom = {"rect": None, "last_move": 0.0}
        armed = [False]          # ввод включается только после клика по экрану
        colours = {"ok": P["ok"], "error": P["danger"], "muted": P["muted"], "info": P["accent"]}

        def on_frame(data):
            with box_lock:
                latest["frame"] = data          # только последний кадр — очередь не нужна

        def on_status(text, level="info"):
            with box_lock:
                latest["status"], latest["level"] = text, level

        def tick():
            if not win.winfo_exists(): return
            with box_lock:
                frame, latest["frame"] = latest["frame"], None
                text, latest["status"] = latest["status"], None
                level = latest["level"]
            if text is not None:
                status_var.set(text)
                status_lbl.configure(fg=colours.get(level, P["muted"]))
            if frame is not None:
                try:
                    img = Image.open(io.BytesIO(frame))
                    cw, ch = max(canvas.winfo_width(), 1), max(canvas.winfo_height(), 1)
                    scale = min(cw / img.width, ch / img.height)
                    nw, nh = max(int(img.width * scale), 1), max(int(img.height * scale), 1)
                    photo = ImageTk.PhotoImage(img.resize((nw, nh)))
                    ox, oy = (cw - nw) // 2, (ch - nh) // 2
                    canvas.delete("all")
                    canvas.create_image(ox, oy, image=photo, anchor="nw")
                    canvas.image = photo        # без ссылки Tk соберёт картинку в мусор
                    geom["rect"] = (ox, oy, nw, nh)
                except Exception:
                    pass
            win.after(30, tick)

        def norm(e):
            rect = geom["rect"]
            if not rect: return None
            ox, oy, w, h = rect
            return (min(max((e.x - ox) / w, 0.0), 1.0),
                    min(max((e.y - oy) / h, 0.0), 1.0))

        def on_move(e):
            if not armed[0]: return
            now = time.time()
            if now - geom["last_move"] < 0.03: return
            p = norm(e)
            if p:
                geom["last_move"] = now
                session.send({"t": "move", "x": p[0], "y": p[1]})

        def on_button(e, kind, button):
            canvas.focus_set()
            if not armed[0]:
                armed[0] = True
                status_var.set("Управление включено: мышь и клавиатура уходят на тот ПК")
                status_lbl.configure(fg=P["ok"])
            p = norm(e)
            if p:
                session.send({"t": kind, "x": p[0], "y": p[1], "b": button})

        def on_wheel(e):
            if not armed[0]: return
            step = e.delta // 120 if abs(e.delta) >= 120 else (1 if e.delta > 0 else -1)
            p = norm(e)
            if p:
                session.send({"t": "scroll", "x": p[0], "y": p[1], "d": step})

        def on_key(e):
            if not armed[0]: return "break"
            ks = e.keysym
            ctrl = bool(e.state & 0x0004)
            if ks in PAIR_WS_ALIASES:
                name = PAIR_WS_ALIASES[ks]
            elif ks in PAIR_WS_SPECIAL:
                name = ks
            elif ctrl and len(ks) == 1:
                name = ks.lower()
            elif e.char and e.char.isprintable():
                name = e.char
            elif len(ks) > 1:
                name = ks
            else:
                return "break"
            session.send({"t": "key", "name": name, "mods": ["ctrl"] if ctrl else []})
            return "break"

        canvas.bind("<Motion>", on_move)
        canvas.bind("<ButtonPress-1>", lambda e: on_button(e, "down", "left"))
        canvas.bind("<ButtonRelease-1>", lambda e: on_button(e, "up", "left"))
        canvas.bind("<ButtonPress-2>", lambda e: on_button(e, "down", "middle"))
        canvas.bind("<ButtonRelease-2>", lambda e: on_button(e, "up", "middle"))
        canvas.bind("<ButtonPress-3>", lambda e: on_button(e, "down", "right"))
        canvas.bind("<ButtonRelease-3>", lambda e: on_button(e, "up", "right"))
        canvas.bind("<MouseWheel>", on_wheel)
        canvas.bind("<Key>", on_key)
        win.bind("<Destroy>", lambda e: session.close() if e.widget is win else None)

        session = PairSession(ip, port, on_frame, on_status)
        session.start()
        tick()

    def tick():
        refresh_clients()
        if ev_buttons.get("refresh") and _current_tab() is tabs.get("events"):
            ev_buttons["refresh"]()
        root.after(2000, tick)
    tick()
    _poll_ui()
    refresh_events_first = ev_buttons.get("refresh")
    if refresh_events_first:
        refresh_events_first()
    set_target_provider(lambda: active_client[0])
    root.mainloop()
    return root

# ============================================================
# BLOCK: MAIN
# ============================================================
if __name__ == "__main__":
    server = start_server()
    discovery_sock = start_discovery()
    if Settings["ENABLE_EVENTS"]:
        ensure_events_dir()
        load_all_plugins()
        start_scheduler()
        print(f"[*] Плагины: {len(EVENTS)} событий из {events_dir_path()}"
              f" · планировщик {'включён' if Settings['ENABLE_SCHEDULER'] else 'выключен'}")
    if server is not None:
        print(f"[*] Панель запущена: {_get_local_ip()}:{_bound_port or Settings['PORT']} — жду подключения клиентов")
    else:
        print("[*] Сеть отключена (ENABLE_NETWORK = False): панель работает, но клиентов не принимает")

    try:
        gui_panel()
        if Settings["ENABLE_GUI"]:
            pass
        else:
            print("[*] Без окна: панель работает в консоли, остановить — Ctrl+C")
            while True:
                time.sleep(3600)
    finally:
        if server:
            try: server.close()
            except Exception: pass
        if discovery_sock:
            try: discovery_sock.close()
            except Exception: pass
'''

CLIENT_SOURCE = r'''#!/usr/bin/env python3
# client.py — WebRTC + TCP Control Agent
#
# Всё поведение управляется словарём Settings (блок SETTINGS).
# Блоки независимы: сетевой блок не знает про GUI, он только вызывает
# коллбэки-отправители, а кто их обслуживает — решает регистрация.
#
#   BLOCK: SETTINGS   — единственный источник настроек (без .json/.ini/.env)
#   BLOCK: LOG        — журнал + отправка админу
#   BLOCK: PLATFORM   — DPI, скрытие консоли
#   BLOCK: CONTROL    — роутер команд (exec / mouse / keyboard / stream)
#   BLOCK: WEBRTC     — захват экрана и видеопоток
#   BLOCK: NETWORK    — TCP-канал к админ-панели, мультиадмин, авто-реконнект
#   BLOCK: DISCOVERY  — UDP broadcast: поиск админ-панели
#   BLOCK: MAIN

import sys, ctypes, threading, time, socket, json, asyncio, base64, io, subprocess, traceback, os, tempfile

# Консоль не должна падать на кириллице, если её перенаправили в файл/пайп
for _stream in ("stdout", "stderr"):
    try:
        getattr(sys, _stream).reconfigure(errors="replace")
    except Exception:
        pass

# ============================================================
# BLOCK: SETTINGS
# ------------------------------------------------------------
# Единственное место настроек: ни .json, ни .ini, ни .env.
# Формат комментария: смысл ключа | значение по умолчанию ->
# что произойдёт при другом значении.
# ============================================================
Settings = {
    # ---------- ГЛОБАЛЬНЫЕ РУБИЛЬНИКИ (целые блоки) ----------
    # False -> блок заменяется заглушкой, приложение не падает.
    "ENABLE_NETWORK": True,       # default: True | TCP-канал к админ-панели.
                                  #   False -> агент никуда не подключается (вхолостую).
    "ENABLE_DISCOVERY": True,     # default: True | искать админа UDP-broadcast.
                                  #   False -> ждём только прямой адрес из SERVER.
    "ENABLE_WEBRTC": True,        # default: True | видеопоток экрана (нужны aiortc/mss/av/Pillow).
                                  #   False -> видео нет, команды и терминал работают.
    "ENABLE_GUI": False,          # default: False | у агента окна нет, ключ для единообразия
                                  #   с админом. True ничего не включает.

    # ---------- ФУНКЦИОНАЛЬНЫЕ РУБИЛЬНИКИ ----------
    "ENABLE_SHELL": True,         # default: True | action="exec" (консольные команды).
                                  #   False -> ответ "shell disabled".
    "ENABLE_REMOTE_SCRIPTS": True,  # default: True | action="exec_script": плагины админа
                                    #   (cmd или python-код). False -> ответ
                                    #   "remote scripts disabled", агент ничего не выполняет.
    "ENABLE_MOUSE": True,         # default: True | action="mouse" (клики, drag, колесо).
                                  #   False -> ответ "mouse control disabled".
    "ENABLE_KEYBOARD": True,      # default: True | action="keyboard" (ввод, клавиши).
                                  #   False -> ответ "keyboard control disabled".
    "ENABLE_SCREEN": True,        # default: True | захват и отправка экрана.
                                  #   False -> ответ "screen disabled" на stream_start.

    # ---------- ВТОРАЯ (ФОНОВАЯ) МЫШЬ ----------
    "ENABLE_SECOND_MOUSE": True,        # default: True | включён выбор режима ниже.
                                        #   False -> всегда PHYSICAL (pynput).
    "ENABLE_SINGLE_INSTANCE": True,     # default: True | один агент на компьютер.
                                        #   Второй запуск (или вторая копия exe) сразу
                                        #   выходит: иначе в панели появляются лишние
                                        #   «устройства» с того же ПК.
    "SECOND_MOUSE_MODE": "BACKGROUND",  # default: "BACKGROUND" | "BACKGROUND" — сообщения
                                        #   WM_* прямо окну, курсор пользователя не трогаем;
                                        #   "PHYSICAL" — pynput, двигает настоящий курсор.
    "BACKGROUND_WHEEL_STEP": 120,       # default: 120 | величина одного щелчка колеса
                                        #   (120 = один шаг Windows, 240 = двойной).
    "BACKGROUND_ALLOW_CHILD": True,     # default: True | искать дочерние контролы
                                        #   (кнопки, поля ввода). False -> только окно целиком.

    # ---------- ПАРАМЕТРЫ ----------
    "TOKEN": "CHANGE_ME_123",     # default: "CHANGE_ME_123" | общий секрет с админом.
                                  #   Должен совпадать, иначе админ отключит агента.
    "SERVER": "",                 # default: "" | "192.168.0.10:5000" — подключиться напрямую,
                                  #   без discovery. Пусто — искать автоматически.
    "PORT": 5000,                 # default: 5000 | справочный порт админа (по нему идёт поиск).
    "DISCOVERY_PORT": 5001,       # default: 5001 | UDP-порт поиска, должен совпадать с админом.
    "DISCOVERY_TIMEOUT": 1.5,     # default: 1.5 с | сколько ждать ответ на broadcast.
    "RECONNECT_DELAY": 5.0,       # default: 5.0 с | пауза между попытками связи и поиска.
    "CMD_TIMEOUT": 60,            # default: 60 с | лимит одной shell-команды.
                                  #   Админ может прислать свой в msg["timeout"].
    "SCRIPT_TIMEOUT": 300,        # default: 300 с | лимит на выполнение скрипта плагина
                                  #   (cmd или python). Дольше — принудительное прерывание.
    "SCRIPT_MAX_OUTPUT": 20000,   # default: 20000 символов | сколько вывода скрипта
                                  #   отдавать админу (остальное обрезается).
    "SCREEN_MAX_W": 1280,         # default: 1280 | до какой ширины ужимать кадр.
    "SCREEN_MAX_H": 720,          # default: 720  | до какой высоты ужимать кадр.
                                  #   Меньше — легче CPU и трафик, но мыльнее картинка.
    "LOG_THROTTLE": 10.0,         # default: 10.0 с | одинаковое сообщение в лог не чаще
                                  #   раза в N секунд (защита от спама в петле ошибок).
                                  #   Сообщения уровня INPUT под это правило не попадают.
    "LOG_INPUT": True,            # default: True | писать в лог, что клиент выполнил:
                                  #   клики, клавиши, текст, shell-команды.
                                  #   False — в логе только ошибки и служебные события.
    "LOG_INPUT_MOVE": False,      # default: False | писать каждое движение мыши.
                                  #   True — очень много строк (до 30 в секунду).
    "HIDE_CONSOLE": False,        # default: False | True — скрыть окно консоли при старте.
    "ENABLE_VERBOSE": True,       # default: True | печатать журнал в консоль.
                                  #   False — тихий режим (ошибки всё равно уходят админу).
}

def _log(*a):
    if Settings["ENABLE_VERBOSE"]:
        try: print(*a, flush=True)
        except Exception: pass

def _wait_forever():
    while True:
        time.sleep(3600)

# ============================================================
# BLOCK: PLATFORM
# ============================================================
if sys.platform == "win32":
    # Без DPI-awareness координаты мыши считаются в «логических» пикселях
    # и клик уезжает на коэффициент масштаба Windows (125% -> клик в 1.25 раза дальше).
    try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try: ctypes.windll.user32.SetProcessDPIAware()
            except Exception: pass

def hide_console():
    if sys.platform != "win32": return
    try:
        whnd = ctypes.windll.kernel32.GetConsoleWindow()
        if whnd: ctypes.windll.user32.ShowWindow(whnd, 0)
    except Exception:
        pass

_single_instance_mutex = None

def acquire_single_instance():
    """Не дать запустить два агента на одной машине (иначе дубли в панели)."""
    global _single_instance_mutex
    if not Settings["ENABLE_SINGLE_INSTANCE"] or sys.platform != "win32":
        return True
    try:
        k32 = ctypes.windll.kernel32
        _single_instance_mutex = k32.CreateMutexW(None, False, "Global\\SecondMouseControlAgent")
        if not _single_instance_mutex:
            return True
        return k32.GetLastError() != 183        # ERROR_ALREADY_EXISTS
    except Exception:
        return True

def warn_already_running():
    msg = ("Агент уже запущен на этом компьютере.\n\n"
           "Второй экземпляр не нужен — в панели появилось бы лишнее устройство\n"
           "с того же ПК (одинаковое имя, разный порт).\n\n"
           "Нужны два агента намеренно? Поставьте ENABLE_SINGLE_INSTANCE = False.")
    try:
        if getattr(sys, "frozen", False) or sys.stdout is None:
            ctypes.windll.user32.MessageBoxW(None, msg, "Агент уже работает", 0x40)
        else:
            print(msg, flush=True)
    except Exception:
        pass

def screen_rect():
    """Границы основного монитора в физических пикселях: (left, top, w, h)."""
    if sys.platform == "win32":
        u = ctypes.windll.user32
        return (0, 0, int(u.GetSystemMetrics(0)), int(u.GetSystemMetrics(1)))
    return (0, 0, 1920, 1080)

def rel_to_screen(xr, yr):
    """Доля 0..1 от картинки -> пиксель на экране (не зависит от масштаба и превью)."""
    _l, _t, w, h = screen_rect()
    x = min(max(int(round(float(xr) * (w - 1))), 0), w - 1)
    y = min(max(int(round(float(yr) * (h - 1))), 0), h - 1)
    return x, y

# ============================================================
# BLOCK: LOG
# ============================================================
# Блок журнала не знает, куда именно пойдут сообщения: он лишь рассылает их
# зарегистрированным отправителям (их регистрирует блок NETWORK).
_admin_senders = []
_admin_senders_lock = threading.Lock()
_log_throttle = {}
_log_throttle_lock = threading.Lock()

def register_admin_sender(fn):
    """Зарегистрировать функцию отправки байтов всем подключённым админам."""
    with _admin_senders_lock:
        if fn not in _admin_senders:
            _admin_senders.append(fn)

def _send_to_admins(payload):
    try:
        data = json.dumps(payload).encode() + b"\n"
    except Exception:
        return
    with _admin_senders_lock:
        senders = list(_admin_senders)
    for fn in senders:
        try: fn(data)
        except Exception: pass

def log_event(level, text, exc_text=None):
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] [{str(level).upper()}] {text}"
    if exc_text:
        line += "\n" + str(exc_text).rstrip()
    if Settings["ENABLE_VERBOSE"]:
        try: print(line, flush=True)
        except Exception: pass
    # одинаковые служебные сообщения не чаще раза в LOG_THROTTLE секунд;
    # действия ввода (level="input") пишутся всегда — это журнал для разбора
    if level != "input":
        now = time.time()
        with _log_throttle_lock:
            last = _log_throttle.get((level, text), 0)
            if now - last < float(Settings["LOG_THROTTLE"]):
                return
            _log_throttle[(level, text)] = now
    _send_to_admins({"type": "client_log", "host": socket.gethostname(),
                     "level": level, "text": line, "ts": ts})

def log_exception(level, text, exc_info=None):
    log_event(level, text, "".join(traceback.format_exception(*exc_info)) if exc_info else None)

def _hook_sys(exc_type, exc, tb):
    log_exception("error", f"Необработанная ошибка: {exc_type.__name__}: {exc}", (exc_type, exc, tb))

def _hook_thread(args):
    if args.exc_type is SystemExit: return
    name = args.thread.name if args.thread else "?"
    log_exception("error", f"Ошибка в потоке {name}: {args.exc_type.__name__}: {args.exc_value}",
                  (args.exc_type, args.exc_value, args.exc_traceback))

sys.excepthook = _hook_sys
threading.excepthook = _hook_thread

_MOUSE_EVENT_NAMES = {
    "down": "ЛКМ нажата", "up": "ЛКМ отпущена",
    "right_down": "ПКМ нажата", "right_up": "ПКМ отпущена",
    "click": "клик", "right_click": "правый клик",
    "double_click": "двойной клик", "move": "движение", "scroll": "колесо",
}

def _mode_text(mode):
    return "фоновый режим" if str(mode).lower() == "background" else "курсор перемещается"

def log_mouse_result(ev, x, y, res):
    """Запись «что выполнил клиент» для мыши."""
    if not Settings["LOG_INPUT"]:
        return
    name = _MOUSE_EVENT_NAMES.get(ev, ev)
    status = (res or {}).get("status")
    if status == "error":
        log_event("error", f"Мышь: {name} в ({x}, {y}) — не выполнено: {res.get('data')}")
        return
    if ev == "move" and not Settings["LOG_INPUT_MOVE"]:
        return
    mode = _mode_text((res or {}).get("mode", "physical"))
    window = (res or {}).get("window")
    where = f" · окно «{window}»" if window else ""
    log_event("input", f"Мышь: {name} в ({x}, {y}) · {mode}{where}")

def log_keyboard_result(msg, res):
    """Запись «что выполнил клиент» для клавиатуры."""
    if not Settings["LOG_INPUT"]:
        return
    if (res or {}).get("status") == "error":
        log_event("error", f"Клавиатура: {msg.get('event')} — не выполнено: {res.get('data')}")
        return
    ev = msg.get("event")
    if ev == "type":
        text = str(msg.get("text", ""))
        shown = text if len(text) <= 80 else text[:80] + "…"
        log_event("input", f"Ввод текста: «{shown}»")
    else:
        mods = [str(m) for m in (msg.get("mods") or [])]
        key = str(msg.get("key") or "")
        combo = "+".join(mods + [key]) if mods else key
        action = "отпущена" if ev == "release" else "нажата"
        log_event("input", f"Клавиша: {combo} ({action})")

# ============================================================
# BLOCK: DEPENDENCIES
# ============================================================
_VIDEO_ON = bool(Settings["ENABLE_WEBRTC"] and Settings["ENABLE_SCREEN"])
_INPUT_ON = bool(Settings["ENABLE_MOUSE"] or Settings["ENABLE_KEYBOARD"])

def _fatal_deps(err, pkgs):
    print("=" * 62)
    print("Не запустилось: не хватает Python-пакета ->", getattr(err, "name", err))
    print("Интерпретатор:", sys.executable)
    print("Поставьте зависимости для ЭТОГО интерпретатора:")
    print(f"  py -3.13 -m pip install {pkgs}")
    print("=" * 62)
    try: input("Нажмите Enter, чтобы закрыть окно...")
    except Exception: pass
    sys.exit(1)

if _VIDEO_ON:
    try:
        from aiortc import RTCPeerConnection, RTCSessionDescription, VideoStreamTrack, RTCConfiguration
        import mss, av
        from PIL import Image
    except ImportError as _e:
        _fatal_deps(_e, "aiortc mss av pillow")
else:
    RTCPeerConnection = RTCSessionDescription = VideoStreamTrack = RTCConfiguration = None
    mss = av = Image = None

if _INPUT_ON:
    try:
        from pynput.mouse import Controller as MouseController, Button
        from pynput.keyboard import Controller as KeyboardController, Key
    except ImportError as _e:
        _fatal_deps(_e, "pynput")
else:
    MouseController = KeyboardController = None
    Button = Key = None

_KEYMAP = {}
if Key is not None:
    _KEYMAP = {
        "enter": Key.enter, "return": Key.enter, "tab": Key.tab, "space": Key.space,
        "backspace": Key.backspace, "delete": Key.delete, "del": Key.delete,
        "esc": Key.esc, "escape": Key.esc, "insert": Key.insert,
        "up": Key.up, "down": Key.down, "left": Key.left, "right": Key.right,
        "home": Key.home, "end": Key.end, "pageup": Key.page_up, "pagedown": Key.page_down,
        "shift": Key.shift, "ctrl": Key.ctrl, "alt": Key.alt, "win": Key.cmd,
        "f1": Key.f1, "f2": Key.f2, "f3": Key.f3, "f4": Key.f4, "f5": Key.f5, "f6": Key.f6,
        "f7": Key.f7, "f8": Key.f8, "f9": Key.f9, "f10": Key.f10, "f11": Key.f11, "f12": Key.f12,
    }

def resolve_key(name):
    if not name or Key is None: return None
    n = str(name).lower()
    if n in _KEYMAP: return _KEYMAP[n]
    if len(str(name)) == 1: return str(name)
    return None

# ============================================================
# BLOCK: BACKGROUND INPUT — «вторая мышь» через WinAPI
# ============================================================
# Сообщения уходят окну напрямую (PostMessage), физический курсор не двигается.
# PostMessage асинхронный — зависнуть на чужом окне невозможно, в отличие от
# SendMessage. pywin32 не нужен: всё через ctypes (stdlib).
_BG_OK = sys.platform == "win32"

WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
WM_MOUSEWHEEL = 0x020A
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_CHAR = 0x0102

MK_LBUTTON = 0x0001
MK_RBUTTON = 0x0002

CWP_SKIPINVISIBLE = 0x0001
CWP_SKIPDISABLED = 0x0002

VK = {
    "enter": 0x0D, "return": 0x0D, "tab": 0x09, "space": 0x20, "backspace": 0x08,
    "delete": 0x2E, "del": 0x2E, "esc": 0x1B, "escape": 0x1B, "insert": 0x2D,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "shift": 0x10, "ctrl": 0x11, "alt": 0x12, "win": 0x5B,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74, "f6": 0x75,
    "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
}

_bg_target = {"hwnd": 0, "title": ""}
_bg_lock = threading.Lock()

if _BG_OK:
    from ctypes import wintypes
    _user32 = ctypes.windll.user32
    _user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    _user32.PostMessageW.restype = wintypes.BOOL
    _user32.WindowFromPoint.argtypes = (wintypes.POINT,)
    _user32.WindowFromPoint.restype = wintypes.HWND
    _user32.ChildWindowFromPointEx.argtypes = (wintypes.HWND, wintypes.POINT, wintypes.UINT)
    _user32.ChildWindowFromPointEx.restype = wintypes.HWND
    _user32.ScreenToClient.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.POINT))
    _user32.ScreenToClient.restype = wintypes.BOOL
    _user32.IsWindow.argtypes = (wintypes.HWND,)
    _user32.IsWindow.restype = wintypes.BOOL
    _user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    _user32.GetWindowTextW.restype = ctypes.c_int
    _user32.GetForegroundWindow.restype = wintypes.HWND

    def _window_title(hwnd):
        try:
            buf = ctypes.create_unicode_buffer(256)
            _user32.GetWindowTextW(hwnd, buf, 256)
            return buf.value
        except Exception:
            return ""

    def _client_point(hwnd, x, y):
        pt = wintypes.POINT(int(x), int(y))
        if not _user32.ScreenToClient(hwnd, ctypes.byref(pt)):
            return None
        return pt.x, pt.y

    def _deepest_window(x, y):
        """Окно (или самый глубокий дочерний контрол) под экранной точкой."""
        try:
            hwnd = _user32.WindowFromPoint(wintypes.POINT(int(x), int(y)))
        except Exception:
            return 0
        if not hwnd:
            return 0
        if not Settings["BACKGROUND_ALLOW_CHILD"]:
            return hwnd
        for _ in range(16):
            cp = _client_point(hwnd, x, y)
            if cp is None:
                break
            child = _user32.ChildWindowFromPointEx(
                hwnd, wintypes.POINT(cp[0], cp[1]), CWP_SKIPINVISIBLE | CWP_SKIPDISABLED)
            if not child or child == hwnd:
                break
            hwnd = child
        return hwnd

    def _make_lparam(x, y):
        return (int(y) & 0xFFFF) << 16 | (int(x) & 0xFFFF)

    def _post(hwnd, msg, wparam, lparam):
        if not hwnd or not _user32.IsWindow(hwnd):
            return False
        return bool(_user32.PostMessageW(hwnd, msg, wparam, lparam))

    def _key_lparam(vk, keyup=False):
        scan = _user32.MapVirtualKeyW(vk, 0) & 0xFF
        lp = 1 | (scan << 16)
        if keyup:
            lp |= (1 << 30) | (1 << 31)   # предыдущее состояние + переход вверх
        return lp
else:
    def _window_title(hwnd):
        return ""

    def _deepest_window(x, y):
        return 0

    def _make_lparam(x, y):
        return 0

    def _post(hwnd, msg, wparam, lparam):
        return False

    def _key_lparam(vk, keyup=False):
        return 0

def bg_mouse(ev, x, y, msg=None):
    """Отправить событие мыши окну под точкой (x, y) — физический курсор не трогаем."""
    if not _BG_OK:
        return {"status": "error", "data": "background mode доступен только на Windows"}
    hwnd = _deepest_window(x, y)
    if not hwnd:
        return {"status": "error", "data": f"под точкой ({x}, {y}) нет окна: клик некуда отправить"}
    cp = _client_point(hwnd, x, y)
    if cp is None:
        return {"status": "error", "data": "не удалось пересчитать координаты в систему окна"}

    with _bg_lock:
        _bg_target["hwnd"] = hwnd
        _bg_target["title"] = _window_title(hwnd)

    cx, cy = cp
    lp = _make_lparam(cx, cy)
    held = MK_LBUTTON if (Button is not None and Button.left in _pressed_buttons) else 0
    ok = False

    if ev == "move":
        ok = _post(hwnd, WM_MOUSEMOVE, held, lp)
    elif ev == "down":
        ok = _post(hwnd, WM_MOUSEMOVE, 0, lp) and _post(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lp)
        _pressed_buttons.add(Button.left)
    elif ev == "up":
        ok = _post(hwnd, WM_LBUTTONUP, 0, lp)
        _pressed_buttons.discard(Button.left)
    elif ev == "click":
        ok = (_post(hwnd, WM_MOUSEMOVE, 0, lp)
              and _post(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lp)
              and _post(hwnd, WM_LBUTTONUP, 0, lp))
    elif ev == "double_click":
        ok = _post(hwnd, WM_LBUTTONDBLCLK, MK_LBUTTON, lp) and _post(hwnd, WM_LBUTTONUP, 0, lp)
    elif ev == "right_down":
        ok = _post(hwnd, WM_RBUTTONDOWN, MK_RBUTTON, lp)
        _pressed_buttons.add(Button.right)
    elif ev == "right_up":
        ok = _post(hwnd, WM_RBUTTONUP, 0, lp)
        _pressed_buttons.discard(Button.right)
    elif ev == "scroll":
        step = int(Settings["BACKGROUND_WHEEL_STEP"]) * (-1 if int(msg.get("dy", 0)) > 0 else 1)
        wparam = (step & 0xFFFF) << 16
        # для WM_MOUSEWHEEL lParam — экранные координаты, не клиентские
        ok = _post(hwnd, WM_MOUSEWHEEL, wparam, _make_lparam(x, y))
    else:
        return {"status": "error", "data": f"unknown mouse event: {ev}"}

    if not ok:
        return {"status": "error", "data": f"окно «{_bg_target['title']}» не приняло событие «{ev}»", "window": _bg_target["title"]}
    return {"status": "ok", "data": "mouse_done", "mode": "background",
            "window": _bg_target["title"], "x": x, "y": y}

def bg_keyboard(msg):
    """Клавиши уходят окну-цели (последнее, куда кликали), без фокуса и курсора."""
    if not _BG_OK:
        return {"status": "error", "data": "background mode доступен только на Windows"}
    with _bg_lock:
        hwnd = _bg_target["hwnd"]
        title = _bg_target["title"]
    if not hwnd or not _user32.IsWindow(hwnd):
        hwnd = _user32.GetForegroundWindow()
        title = _window_title(hwnd) if hwnd else ""
    if not hwnd:
        return {"status": "error", "data": "не выбрано окно: сначала кликните по нужному окну в видео"}

    ev = msg.get("event")
    if ev == "type":
        text = str(msg.get("text", ""))
        ok = True
        for ch in text:
            ok = _post(hwnd, WM_CHAR, ord(ch), 1) and ok
        if not ok:
            return {"status": "error", "data": "окно не приняло ввод текста (WM_CHAR)", "window": title}
        return {"status": "ok", "data": "kbd_done", "mode": "background", "window": title}

    if ev in ("press", "key", "release"):
        vk = VK.get(str(msg.get("key", "")).lower())
        if vk is None:
            ch = str(msg.get("key", ""))
            if len(ch) == 1 and _BG_OK:
                vk = _user32.VkKeyScanW(ord(ch)) & 0xFF
            if not vk:
                log_event("error", f"Клавиатура: неизвестная клавиша «{msg.get('key')}» · фоновый режим")
                return {"status": "error", "data": f"unknown key: {msg.get('key')}"}
        if ev == "release":
            ok = _post(hwnd, WM_KEYUP, vk, _key_lparam(vk, True))
        else:
            ok = (_post(hwnd, WM_KEYDOWN, vk, _key_lparam(vk))
                  and _post(hwnd, WM_KEYUP, vk, _key_lparam(vk, True)))
        if not ok:
            return {"status": "error", "data": "окно не приняло клавишу (WM_KEYDOWN/UP)", "window": title}
        return {"status": "ok", "data": "kbd_done", "mode": "background", "window": title}

    log_event("error", f"Клавиатура: неизвестное событие «{ev}» · фоновый режим")
    return {"status": "error", "data": f"unknown keyboard event: {ev}"}

def mouse_mode():
    if not Settings["ENABLE_SECOND_MOUSE"]:
        return "PHYSICAL"
    mode = str(Settings["SECOND_MOUSE_MODE"]).upper()
    return "BACKGROUND" if mode == "BACKGROUND" and _BG_OK else "PHYSICAL"

# ============================================================
# BLOCK: WEBRTC — движок цикла (нужен и CONTROL, и NETWORK)
# ============================================================
webrtc_loop = asyncio.new_event_loop() if _VIDEO_ON else None

def _run_webrtc_loop():
    asyncio.set_event_loop(webrtc_loop)
    webrtc_loop.run_forever()

if webrtc_loop is not None:
    threading.Thread(target=_run_webrtc_loop, daemon=True, name="webrtc-loop").start()
    webrtc_loop.set_exception_handler(
        lambda loop, ctx: log_exception(
            "error", f"asyncio: {ctx.get('message')}",
            (type(ctx["exception"]), ctx["exception"], ctx["exception"].__traceback__)
            if ctx.get("exception") else None))

# ============================================================
# BLOCK: CONTROL — универсальный роутер команд
# ============================================================
HANDLERS = {}

def command(action):
    """Декоратор регистрации обработчика: {"action": "<action>", ...}."""
    def deco(fn):
        HANDLERS[action] = fn
        return fn
    return deco

def process_command(msg):
    action = msg.get("action")
    handler = HANDLERS.get(action)
    if handler is None:
        log_event("warning", f"Панель прислала неизвестную команду: «{action}»")
        return {"status": "error", "data": f"unknown action: {action}"}
    try:
        return handler(msg)
    except Exception as e:
        log_exception("error", f"Команда {action!r} упала: {e}", sys.exc_info())
        return {"status": "error", "data": str(e)}

@command("ping")
def _cmd_ping(msg):
    return {"status": "ok", "data": "pong", "host": socket.gethostname()}

@command("capabilities")
def _cmd_caps(msg):
    return {"status": "ok", "data": capabilities()}

def decode_bytes(b, preferred=None):
    """Декодировать вывод консоли.

    Сначала utf-8: run_*.bat включает chcp 65001, и cmd пишет UTF-8.
    Если это старый cp866-консольный вывод — utf-8 не пройдёт, сработает cp866.
    """
    order = ([preferred] if preferred else []) + ["utf-8", "cp866", "cp1251"]
    for enc in order:
        try:
            return b.decode(enc)
        except Exception:
            pass
    return b.decode("utf-8", errors="replace")

@command("exec")
def _cmd_exec(msg):
    if not Settings["ENABLE_SHELL"]:
        return {"status": "error", "data": "shell disabled"}
    cmd = str(msg.get("cmd", ""))
    timeout = float(msg.get("timeout") or Settings["CMD_TIMEOUT"])
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, timeout=timeout)
        out = (decode_bytes(r.stdout) + "\n" + decode_bytes(r.stderr)).strip()
        log_event("input", f"Команда: {cmd[:120]}")
        return {"status": "ok", "data": out}
    except subprocess.TimeoutExpired:
        log_event("error", f"Команда не уложилась в {timeout:.0f} с: {cmd[:80]}")
        return {"status": "error", "data": f"timeout {timeout}s"}
    except Exception as e:
        log_exception("error", f"Команда упала: {cmd!r}: {e}", sys.exc_info())
        return {"status": "error", "data": str(e)}

_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0   # CREATE_NO_WINDOW
_PY_LAUNCHER = None

def python_launcher():
    """Чем запускать python-код из события.

    В обычном запуске это sys.executable. Но в собранном PyInstaller-EXE
    sys.executable — это сам агент, и запуск [exe, script.py] порождал бы
    ещё одну копию агента вместо выполнения скрипта. Поэтому ищем настоящий
    интерпретатор, а если его нет — выполним код внутри процесса.
    """
    global _PY_LAUNCHER
    if _PY_LAUNCHER is not None:
        return _PY_LAUNCHER
    if not getattr(sys, "frozen", False):
        _PY_LAUNCHER = [sys.executable]
        return _PY_LAUNCHER
    import shutil
    for name in ("py", "python", "python3"):
        found = shutil.which(name)
        if found:
            _PY_LAUNCHER = [found]
            return _PY_LAUNCHER
    _PY_LAUNCHER = []
    return _PY_LAUNCHER

def _run_python_inprocess(code_str):
    """Запасной путь, когда в системе нет отдельного Python (собранный EXE)."""
    buf = io.StringIO()
    saved = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = buf
    code = 0
    try:
        exec(compile(code_str, "<event>", "exec"), {"__name__": "__event__"})
    except SystemExit as e:
        code = int(e.code or 0)
    except Exception as e:
        traceback.print_exc()
        code = 1
        log_exception("error", f"Python-событие упало (в процессе агента): {e}", sys.exc_info())
    finally:
        sys.stdout, sys.stderr = saved
    return buf.getvalue(), code

@command("exec_script")
def _cmd_exec_script(msg):
    """Dumb Agent: админ присылает готовый код, клиент только выполняет и отчитывается.

    Клиент ничего не знает ни о расписании, ни о плагинах: получил payload —
    выполнил — вернул вывод и код возврата.
    """
    if not Settings["ENABLE_REMOTE_SCRIPTS"]:
        return {"status": "error", "data": "remote scripts disabled"}
    stype = str(msg.get("script_type", "cmd")).lower()
    payload = str(msg.get("payload", ""))
    event_id = msg.get("event_id")
    if not payload.strip():
        return {"status": "error", "data": "пустой payload"}
    timeout = float(msg.get("timeout") or Settings["SCRIPT_TIMEOUT"])
    first_line = payload.strip().splitlines()[0][:100]
    log_event("input", f"Скрипт ({stype})"
                       f"{' «' + str(event_id) + '»' if event_id else ''}: {first_line}")

    try:
        if stype == "cmd":
            r = subprocess.run(payload, shell=True, capture_output=True,
                               timeout=timeout, creationflags=_NO_WINDOW)
            out = (decode_bytes(r.stdout) + "\n" + decode_bytes(r.stderr)).strip()
            code = int(r.returncode)
        elif stype == "python":
            # выполняем в отдельном процессе: падение или зависание скрипта
            # не утянет за собой агент
            fd, path = tempfile.mkstemp(prefix="agent_script_", suffix=".py")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(payload)
                env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
                launcher = python_launcher()
                if launcher:
                    r = subprocess.run(launcher + [path], capture_output=True,
                                       timeout=timeout, env=env,
                                       creationflags=_NO_WINDOW)
                    out = (decode_bytes(r.stdout, "utf-8") + "\n"
                           + decode_bytes(r.stderr, "utf-8")).strip()
                    code = int(r.returncode)
                else:
                    # собранный EXE без питона в системе: считаем здесь
                    raw, code = _run_python_inprocess(payload)
                    out = raw.strip()
                    log_event("warning", "Python не найден в системе — событие "
                                         "выполнено внутри агента (без таймаута)")
            finally:
                try: os.remove(path)
                except Exception: pass
        else:
            return {"status": "error", "data": f"unknown script_type: {stype}"}

        limit = int(Settings["SCRIPT_MAX_OUTPUT"])
        if len(out) > limit:
            out = out[:limit] + "\n… вывод обрезан"
        status = "ok" if code == 0 else "error"
        return {"status": status, "data": out or f"(пустой вывод, код {code})",
                "code": code, "event_id": event_id}
    except subprocess.TimeoutExpired:
        log_event("error", f"Скрипт ({stype}) не уложился в {timeout:.0f} с")
        return {"status": "error", "data": f"timeout {timeout:.0f}s", "event_id": event_id}
    except Exception as e:
        log_exception("error", f"Скрипт ({stype}) упал: {e}", sys.exc_info())
        return {"status": "error", "data": str(e), "event_id": event_id}

_pressed_buttons = set()

def _release_all_buttons():
    """Страховка: не оставляем кнопку мыши зажатой на клиенте."""
    if not _pressed_buttons: return
    if Button is None:
        _pressed_buttons.clear(); return
    if mouse_mode() == "BACKGROUND":
        with _bg_lock:
            hwnd = _bg_target["hwnd"]
        for btn in list(_pressed_buttons):
            try:
                _post(hwnd, WM_LBUTTONUP if btn == Button.left else WM_RBUTTONUP, 0, 0)
            except Exception:
                pass
        _pressed_buttons.clear()
        return
    try:
        m = MouseController()
        for btn in list(_pressed_buttons):
            try: m.release(btn)
            except Exception: pass
    except Exception:
        pass
    _pressed_buttons.clear()

@command("mouse")
def _cmd_mouse(msg):
    if not Settings["ENABLE_MOUSE"]:
        return {"status": "error", "data": "mouse control disabled"}
    ev = msg.get("event")
    if msg.get("xr") is not None and msg.get("yr") is not None:
        x, y = rel_to_screen(msg["xr"], msg["yr"])
    else:
        x, y = int(msg.get("x", 0)), int(msg.get("y", 0))

    # «Вторая мышь»: окну напрямую, курсор пользователя не трогаем
    if mouse_mode() == "BACKGROUND" and ev in (
            "move", "down", "up", "click", "double_click",
            "right_down", "right_up", "right_click", "scroll"):
        if ev == "right_click":
            bg_mouse("right_down", x, y, msg)
            res = bg_mouse("right_up", x, y, msg)
        else:
            res = bg_mouse(ev, x, y, msg)
    else:
        res = _physical_mouse(ev, x, y, msg)

    log_mouse_result(ev, x, y, res)
    return res

def _physical_mouse(ev, x, y, msg):
    if MouseController is None:
        return {"status": "error", "data": "pynput недоступен"}
    m = MouseController()
    if ev in ("move", "down", "up", "click", "right_click", "double_click",
              "right_down", "right_up"):
        m.position = (x, y)
        if ev == "down":
            m.press(Button.left); _pressed_buttons.add(Button.left)
        elif ev == "up":
            m.release(Button.left); _pressed_buttons.discard(Button.left)
        elif ev == "right_down":
            m.press(Button.right); _pressed_buttons.add(Button.right)
        elif ev == "right_up":
            m.release(Button.right); _pressed_buttons.discard(Button.right)
        elif ev == "click":
            m.click(Button.left, 1)
        elif ev == "right_click":
            m.click(Button.right, 1)
        elif ev == "double_click":
            m.click(Button.left, 2)
    elif ev == "scroll":
        m.position = (x, y)
        m.scroll(int(msg.get("dx", 0)), int(msg.get("dy", 0)))
    else:
        return {"status": "error", "data": f"unknown mouse event: {ev}"}
    return {"status": "ok", "data": "mouse_done", "mode": "physical", "x": x, "y": y}

@command("keyboard")
def _cmd_keyboard(msg):
    if not Settings["ENABLE_KEYBOARD"]:
        return {"status": "error", "data": "keyboard control disabled"}

    # «Вторая мышь»: WM_KEY* / WM_CHAR целевому окну, фокус не отбираем
    if mouse_mode() == "BACKGROUND":
        res = bg_keyboard(msg)
    else:
        res = _physical_keyboard(msg)

    log_keyboard_result(msg, res)
    return res

def _physical_keyboard(msg):
    if KeyboardController is None:
        return {"status": "error", "data": "pynput недоступен"}
    k = KeyboardController()
    ev = msg.get("event")
    if ev == "type":
        text = str(msg.get("text", ""))
        if text: k.type(text)
    elif ev in ("press", "key"):
        key = resolve_key(msg.get("key"))
        if key is None:
            return {"status": "error", "data": f"unknown key: {msg.get('key')}"}
        mods = [mm for mm in (resolve_key(x) for x in (msg.get("mods") or [])) if mm]
        for mod in mods: k.press(mod)
        try:
            k.press(key)
        finally:
            k.release(key)
            for mod in reversed(mods): k.release(mod)
    elif ev == "release":
        key = resolve_key(msg.get("key"))
        if key: k.release(key)
    else:
        return {"status": "error", "data": f"unknown keyboard event: {ev}"}
    return {"status": "ok", "data": "kbd_done", "mode": "physical"}

# --- видео-команды: протокол тот же, роутер их тоже обслуживает ---
@command("stream_start")
def _cmd_stream_start(msg):
    if not Settings["ENABLE_SCREEN"]:
        return {"status": "error", "data": "screen disabled"}
    if not _VIDEO_ON:
        return {"status": "error", "data": "webrtc disabled"}
    fut = asyncio.run_coroutine_threadsafe(create_offer(), webrtc_loop)
    offer = fut.result(timeout=5)
    log_event("input", "Экран: передача запущена")
    return {"type": "webrtc_offer", "sdp": offer.sdp, "sdp_type": offer.type}

@command("webrtc_answer")
def _cmd_webrtc_answer(msg):
    if not _VIDEO_ON:
        return {"status": "error", "data": "webrtc disabled"}
    async def _set():
        if pc: await pc.setRemoteDescription(RTCSessionDescription(sdp=msg["sdp"], type=msg["sdp_type"]))
    asyncio.run_coroutine_threadsafe(_set(), webrtc_loop)
    return {"status": "ok", "data": "answer_applied"}

@command("stream_stop")
def _cmd_stream_stop(msg):
    global pc
    if _VIDEO_ON and pc:
        asyncio.run_coroutine_threadsafe(pc.close(), webrtc_loop)
        pc = None
    _release_all_buttons()
    return {"status": "ok", "data": "stream_stopped"}

pc = None

def capabilities():
    return {
        "shell": bool(Settings["ENABLE_SHELL"]),
        "scripts": bool(Settings["ENABLE_REMOTE_SCRIPTS"]),
        "mouse": bool(Settings["ENABLE_MOUSE"]),
        "keyboard": bool(Settings["ENABLE_KEYBOARD"]),
        "screen": bool(Settings["ENABLE_SCREEN"] and _VIDEO_ON),
        "network": bool(Settings["ENABLE_NETWORK"]),
        "mouse_mode": mouse_mode(),
        "second_mouse": bool(Settings["ENABLE_SECOND_MOUSE"]),
    }

# ============================================================
# BLOCK: WEBRTC — захват экрана
# ============================================================
if _VIDEO_ON:
    def _mss_new():
        # в mss 10.x фабрика mss.mss() устарела, но mss.MSS есть не всегда
        factory = getattr(mss, "MSS", None) or getattr(mss, "mss")
        return factory()

    class ScreenTrack(VideoStreamTrack):
        def __init__(self):
            super().__init__()
            self.sct = _mss_new()
            self.monitor = self.sct.monitors[1]

        async def recv(self):
            pts, time_base = await self.next_timestamp()
            try:
                loop = asyncio.get_running_loop()   # только внутри своего цикла
                sct_img = await loop.run_in_executor(None, self.sct.grab, self.monitor)
                img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
                img.thumbnail((Settings["SCREEN_MAX_W"], Settings["SCREEN_MAX_H"]))
                frame = av.VideoFrame.from_image(img)
                frame.pts = pts
                frame.time_base = time_base
                return frame
            except Exception as e:
                log_exception("error", f"Захват экрана не удался: {e}", sys.exc_info())
                try:
                    self.sct = _mss_new()
                    self.monitor = self.sct.monitors[1]
                except Exception:
                    pass
                raise

    async def create_offer():
        global pc
        pc = RTCPeerConnection(configuration=RTCConfiguration(iceServers=[]))
        pc.addTrack(ScreenTrack())
        offer = await pc.createOffer()
        await pc.setLocalDescription(offer)
        return pc.localDescription
else:
    ScreenTrack = None

    async def create_offer():
        return None

# ============================================================
# BLOCK: NETWORK — TCP-канал управления (мультиадмин + реконнект)
# ============================================================
_admins_lock = threading.Lock()
_connected_admins = {}     # key -> {"sock", "file", "lock"}
_known_admins = {}         # key -> {"ip", "port", "next_try"}

def _send_to_all(data):
    with _admins_lock:
        items = list(_connected_admins.values())
    for item in items:
        try:
            with item["lock"]:
                item["file"].write(data)
                item["file"].flush()
        except Exception:
            pass

def connected_count():
    with _admins_lock:
        return len(_connected_admins)

if Settings["ENABLE_NETWORK"]:
    register_admin_sender(_send_to_all)

    def handle_admin_connection(admin_ip, admin_port):
        key = f"{admin_ip}:{admin_port}"
        item = {"sock": None, "file": None, "lock": threading.Lock()}
        connected = False
        try:
            sock = socket.create_connection((admin_ip, admin_port), timeout=5)
            sock.settimeout(None)
            f = sock.makefile("rwb")
            item["sock"], item["file"] = sock, f
            f.write(json.dumps({"token": Settings["TOKEN"],
                                "hostname": socket.gethostname(),
                                "features": capabilities()}).encode() + b"\n")
            f.flush()
            with _admins_lock:
                _connected_admins[key] = item
            connected = True
            _log(f"[+] Связь с панелью установлена: {key}")
            log_event("info", f"Связь с панелью установлена: {key}")

            while True:
                line = f.readline()
                if not line: break
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError as e:
                    log_event("warning", f"Повреждённое сообщение от панели {key}: {e}")
                    continue
                response = process_command(msg)
                if response:
                    with item["lock"]:
                        f.write(json.dumps(response).encode() + b"\n")
                        f.flush()
            sock.close()
        except OSError as e:
            # панель выключена/порт занят кем-то другим: это не авария,
            # полный трейсбек в log.txt тут только мешает
            log_event("warning", f"Панель {key} недоступна: {e}")
        except Exception as e:
            log_exception("error", f"Соединение с админом {key}: {e}", sys.exc_info())
        finally:
            dropped = False
            with _admins_lock:
                _connected_admins.pop(key, None)
                known = _known_admins.get(key)
                if known is not None:
                    if connected:
                        known["fails"] = 0
                    else:
                        # три отказа подряд — забываем адрес; если панель
                        # вернётся, её снова найдёт UDP-поиск
                        known["fails"] = int(known.get("fails", 0)) + 1
                        dropped = known["fails"] >= 3
                        if dropped:
                            _known_admins.pop(key, None)
                    known["next_try"] = time.time() + float(Settings["RECONNECT_DELAY"])
            if dropped:
                log_event("warning", f"Панель {key} не отвечает 3 раза подряд — убрал из списка "
                                     f"(появится в поиске — верну)")
            _release_all_buttons()
            _log(f"[-] Связь с панелью потеряна: {key}")

    def _supervisor_loop():
        """Авто-реконнект: держит по одному потоку на каждого известного админа."""
        while True:
            try:
                now = time.time()
                with _admins_lock:
                    targets = [(k, dict(v)) for k, v in _known_admins.items()
                               if k not in _connected_admins and v.get("next_try", 0) <= now]
                    for k, _v in targets:
                        _known_admins[k]["next_try"] = now + float(Settings["RECONNECT_DELAY"])
                for k, v in targets:
                    threading.Thread(target=handle_admin_connection,
                                     args=(v["ip"], v["port"]), daemon=True,
                                     name=f"adm-{k}").start()
            except Exception as e:
                log_exception("error", f"Супервизор админов: {e}", sys.exc_info())
            time.sleep(1.0)

    threading.Thread(target=_supervisor_loop, daemon=True, name="admin-supervisor").start()

    def remember_admin(ip, port):
        key = f"{ip}:{port}"
        with _admins_lock:
            if key in _known_admins: return key
            _known_admins[key] = {"ip": ip, "port": int(port), "next_try": 0}
        return key
else:
    def handle_admin_connection(admin_ip, admin_port):
        return None

    def remember_admin(ip, port):
        return None

    def connected_count():
        return 0

# ============================================================
# BLOCK: DISCOVERY — UDP broadcast
# ============================================================
if Settings["ENABLE_DISCOVERY"] and Settings["ENABLE_NETWORK"]:
    def discovery_loop():
        while True:
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                sock.settimeout(Settings["DISCOVERY_TIMEOUT"])
                sock.sendto(b"DISCOVER_ADMIN", ("255.255.255.255", Settings["DISCOVERY_PORT"]))
                end_time = time.time() + Settings["DISCOVERY_TIMEOUT"]
                while time.time() < end_time:
                    try:
                        data, addr = sock.recvfrom(1024)
                        if data.startswith(b"ADMIN:"):
                            remember_admin(addr[0], int(data.split(b":", 1)[1]))
                    except socket.timeout:
                        break
                sock.close()
            except Exception as e:
                log_exception("warning", f"Поиск админа не удался: {e}", sys.exc_info())
            time.sleep(float(Settings["RECONNECT_DELAY"]))
else:
    def discovery_loop():
        return None

# ============================================================
# BLOCK: MAIN
# ============================================================
if __name__ == "__main__":
    if not acquire_single_instance():
        log_event("warning", "Агент уже запущен: второй экземпляр завершился")
        warn_already_running()
        sys.exit(0)
    if Settings["HIDE_CONSOLE"]:
        hide_console()
    log_event("info", f"Агент запущен: {socket.gethostname()} · Python {sys.version.split()[0]} · "
                      f"ввод: {_mode_text(mouse_mode())}")

    if not Settings["ENABLE_NETWORK"]:
        log_event("warning", "Сеть отключена (ENABLE_NETWORK = False): агент запущен, но никуда не подключается")
        _wait_forever()

    if Settings["SERVER"]:
        try:
            host, port = Settings["SERVER"].rsplit(":", 1)
            remember_admin(host.strip(), int(port))
            _log(f"[*] Прямое подключение к панели {host}:{port} (без поиска)")
        except Exception as e:
            log_exception("error", f"Некорректный SERVER={Settings['SERVER']!r}: {e}", sys.exc_info())

    try:
        if Settings["ENABLE_DISCOVERY"]:
            discovery_loop()
        else:
            _log("[*] Discovery выключен — жду подключения по SERVER")
            _wait_forever()
    except KeyboardInterrupt:
        pass
'''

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


# ============================================================
# ЗАПУСК
# ============================================================
def _prepare_events():
    """Найти events/ рядом с файлом или распаковать встроенные плагины."""
    base = os.path.dirname(os.path.abspath(__file__))
    external = os.path.join(base, "events")
    try:
        has_external = (os.path.isdir(external) and
                        any(name.endswith(".py")
                            for name in os.listdir(external)))
    except OSError:
        has_external = False

    if has_external:
        os.environ.pop("RC_EVENTS_DIR", None)
        return external

    target = os.path.join(tempfile.gettempdir(), "RemoteControl_events")
    try:
        os.makedirs(target, exist_ok=True)
        for name, text in EVENT_FILES.items():
            path = os.path.join(target, name)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
    except Exception as exc:
        print("[!] Не удалось подготовить встроенные плагины:", exc)
        return target
    os.environ["RC_EVENTS_DIR"] = target
    return target


def _run_source(source, label):
    """Выполнить исходник в отдельном пространстве имён (как отдельный файл)."""
    path = os.path.abspath(__file__)
    namespace = {
        "__name__": "__main__",
        "__file__": path,
        "__package__": None,
        "__doc__": None,
    }
    code = compile(source, path + " [" + label + "]", "exec")
    exec(code, namespace)


def main():
    args = [a.lower() for a in sys.argv[1:]]
    if "--help" in args or "-h" in args:
        print(__doc__)
        return
    role = "admin"

    if "--client" in args:
        role = "client"
    elif "--admin" in args:
        role = "admin"

    if role == "client":
        print("[*] Режим: агент. Ищу панель в локальной сети...")
        _run_source(CLIENT_SOURCE, "client")
    elif role == "admin":
        events = _prepare_events()
        print("[*] Режим: панель. Плагины событий:", events)
        _run_source(ADMIN_SOURCE, "admin")
    else:
        print("[*] Запуск отменён.")


if __name__ == "__main__":
    main()
