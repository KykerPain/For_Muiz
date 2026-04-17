# -*- coding: utf-8 -*-
# main.py — главное окно приложения на Flet с сохранением списка серверов

import flet as ft
import json
import os
import subprocess
import threading
import time
from vless_parser import parse_subscription_text, generate_xray_config
from xray_manager import XrayManager

SERVERS_FILE = "saved_servers.json"

def main(page: ft.Page):
    
    page.title = "ZoVСВОбоды клиент"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 20
    page.window_width = 750
    page.window_height = 600
    page.window_min_width = 600
    page.window_min_height = 500
    
    xray_manager = XrayManager()
    
    servers = []  # Список конфигураций серверов
    current_config = None  # Текущая выбранная конфигурация
    is_connected = False  # Флаг состояния подключения
    xray_process = None  # Процесс Xray
    
    
    link_input = ft.TextField(
        label="VLESS-ссылка или ссылка на подписку",
        multiline=True,
        min_lines=3,
        max_lines=5,
        hint_text="Вставьте ссылку формата:\nvless://uuid@host:port?security=reality&...",
        border_radius=8,
        expand=True
    )
    
    # Кнопки управления вводом
    add_button = ft.ElevatedButton("Добавить сервер", width=150)
    clear_button = ft.OutlinedButton("Очистить", width=100)
    
    # Выпадающий список серверов
    server_dropdown = ft.Dropdown(label="Выберите сервер", expand=True)
    
    # Кнопка подключения
    connect_button = ft.ElevatedButton(
        "Подключиться",
        width=150,
        style=ft.ButtonStyle(
            color=ft.Colors.WHITE,
            bgcolor=ft.Colors.GREEN_700,
        )
    )
    
    # Индикатор статуса
    status_text = ft.Text(
        "Статус: Не подключено",
        color=ft.Colors.RED_400,
        weight=ft.FontWeight.BOLD,
        size=14
    )
    
    # Область логов
    log_output = ft.Text(
        "",
        size=11,
        font_family="Consolas",
        selectable=True,
        color=ft.Colors.GREY_300
    )
    
    log_container = ft.Container(
        content=log_output,
        padding=10,
        bgcolor=ft.Colors.with_opacity(0.1, ft.Colors.WHITE),
        border_radius=6,
        expand=True,
    )
    
    # === Вспомогательные функции ===

    def load_servers_from_file():
        """Загружает серверы из файла при старте"""
        nonlocal servers
        if os.path.exists(SERVERS_FILE):
            try:
                with open(SERVERS_FILE, "r", encoding="utf-8") as f:
                    loaded_data = json.load(f)
                    if isinstance(loaded_data, list):
                        servers = loaded_data
                        # Заполняем выпадающий список
                        for s in servers:
                            name = s.get('remark', f"{s.get('address')}:{s.get('port')}")
                            server_dropdown.options.append(ft.dropdown.Option(text=name))
                        log_message(f"Загружено {len(servers)} сохраненных серверов.")
            except Exception as e:
                log_message(f"Ошибка загрузки файла: {e}")

    def save_servers_to_file():
        """Сохраняет текущий список серверов в файл"""
        try:
            with open(SERVERS_FILE, "w", encoding="utf-8") as f:
                json.dump(servers, f, ensure_ascii=False, indent=4)
        except Exception as e:
            log_message(f"Ошибка сохранения файла: {e}")

    # === Функции обработчиков ===
    
    def clear_input(e):
        link_input.value = ""
        page.update()
    
    def add_server(e):
        nonlocal servers
        text = link_input.value.strip()
        
        if not text:
            show_snackbar("Введите ссылку", ft.Colors.ORANGE)
            return
        
        configs = parse_subscription_text(text)
        
        if not configs:
            show_snackbar("Не удалось распознать ссылку", ft.Colors.RED)
            return
        
        added_count = 0
        for cfg in configs:
            name = cfg.get('remark', f"{cfg['address']}:{cfg['port']}")
            # Проверка на дубликаты
            if not any(s.get('remark') == name for s in servers):
                servers.append(cfg)
                server_dropdown.options.append(ft.dropdown.Option(text=name))
                added_count += 1
        
        # Если что-то добавили — сохраняем в файл
        if added_count > 0:
            save_servers_to_file()
            log_message(f"Добавлено и сохранено: {added_count} серверов")
            show_snackbar(f"Добавлено {added_count} серверов", ft.Colors.GREEN)
        
        link_input.value = ""
        page.update()
    
    def on_server_selected(e):
        nonlocal current_config
        if server_dropdown.value is not None:
            # Ищем конфиг по имени (так надежнее, чем по индексу, если список менялся)
            selected_name = server_dropdown.value
            for s in servers:
                name = s.get('remark', f"{s.get('address')}:{s.get('port')}")
                if name == selected_name:
                    current_config = s
                    log_message(f"Выбран сервер: {name}")
                    break
    
    def toggle_connection(e):
        nonlocal is_connected
        
        if not current_config:
            show_snackbar("Сначала выберите сервер", ft.Colors.ORANGE)
            return
        
        if is_connected:
            disconnect_vpn()
        else:
            connect_vpn()
    
    def connect_vpn():
        nonlocal is_connected, xray_process
        
        try:
            if not os.path.exists(xray_manager.xray_exe):
                log_message(f"❌ Xray не найден: {xray_manager.xray_exe}")
                show_snackbar("Файл xray.exe не найден!", ft.Colors.RED)
                return
            
            log_message("Генерация конфигурации...")
            config = generate_xray_config(current_config)
            xray_manager.save_config(config)
            
            log_message(f"Подключение к {current_config.get('address')}...")
            
            def run_xray_thread():
                nonlocal xray_process
                try:
                    cmd = [xray_manager.xray_exe, 'run', '-c', xray_manager.config_path]
                    
                    if os.name == 'nt':
                        xray_process = subprocess.Popen(
                            cmd,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE,
                            creationflags=subprocess.CREATE_NO_WINDOW
                        )
                    else:
                        xray_process = subprocess.Popen(
                            cmd,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE
                        )
                    
                    log_message(f"Xray запущен (PID: {xray_process.pid})")
                    
                    while True:
                        line = xray_process.stderr.readline()
                        if not line:
                            break
                        line_str = line.decode('utf-8', errors='ignore').strip()
                        if line_str:
                            page.run_task(lambda msg=line_str: log_message(f"Xray: {msg}"))
                    
                    xray_process.wait()
                    
                except Exception as err:
                    log_message(f"Ошибка Xray: {err}")
            
            thread = threading.Thread(target=run_xray_thread, daemon=True)
            thread.start()
            
            time.sleep(2) # Небольшая задержка для инициализации
            
            is_connected = True
            connect_button.text = "Отключиться"
            connect_button.style.bgcolor = ft.Colors.RED_700
            status_text.value = "Статус: Подключено"
            status_text.color = ft.Colors.GREEN_400
            page.update()
            
            log_message("Подключение установлено")
            log_message("Настройте прокси: 127.0.0.1:1080")
            show_snackbar("Подключено", ft.Colors.GREEN)
            
        except Exception as err:
            log_message(f"Ошибка: {err}")
            show_snackbar(f"Ошибка: {err}", ft.Colors.RED)
    
    def disconnect_vpn():
        nonlocal is_connected, xray_process
        
        if xray_process and xray_process.poll() is None:
            log_message("Остановка Xray...")
            xray_process.terminate()
            try:
                xray_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                xray_process.kill()
        
        is_connected = False
        connect_button.text = "Подключиться"
        connect_button.style.bgcolor = ft.Colors.GREEN_700
        status_text.value = "Статус: Не подключено"
        status_text.color = ft.Colors.RED_400
        page.update()
        
        log_message("Отключено")
        show_snackbar("Отключено", ft.Colors.BLUE)
    
    def log_message(message: str):
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_output.value += f"[{timestamp}] {message}\n"
        page.update()
    
    def show_snackbar(text: str, color: str):
        page.snack_bar = ft.SnackBar(
            content=ft.Text(text, color=ft.Colors.WHITE),
            bgcolor=color,
            behavior=ft.SnackBarBehavior.FLOATING,
            duration=3000
        )
        page.snack_bar.open = True
        page.update()
    
    # Привязка событий к кнопкам
    add_button.on_click = add_server
    clear_button.on_click = clear_input
    server_dropdown.on_change = on_server_selected
    connect_button.on_click = toggle_connection
    
    # === Сборка интерфейса ===
    page.add(
        ft.Text("ZoVСВОбоды", size=24, weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_300),
        ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
        
        ft.Column([
            ft.Text("Добавление сервера", size=16, weight=ft.FontWeight.BOLD),
            ft.Row([link_input], expand=True),
            ft.Row([add_button, clear_button], alignment=ft.MainAxisAlignment.START)
        ], spacing=10),
        
        ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
        
        ft.Column([
            ft.Text("Выбор сервера", size=16, weight=ft.FontWeight.BOLD),
            ft.Row([server_dropdown], expand=True)
        ], spacing=10),
        
        ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
        
        ft.Row(
            [connect_button, status_text],
            alignment=ft.MainAxisAlignment.START,
            vertical_alignment=ft.CrossAxisAlignment.CENTER
        ),
        
        ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
        
        ft.Column([
            ft.Text("Журнал событий", size=16, weight=ft.FontWeight.BOLD),
            log_container
        ], expand=True, spacing=10),
    )
    
    # === ЗАПУСК: Загружаем сохраненные серверы ===
    load_servers_from_file()
    log_message("Приложение готово")


if __name__ == "__main__":
    ft.app(target=main)