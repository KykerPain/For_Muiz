import subprocess
import json
import os
import sys
import platform

class XrayManager:
    def __init__(self, xray_path='xray', config_path='config.json'):
        """
        Инициализация менеджера
        :param xray_path: путь к бинарнику xray (или папке с ним)
        :param config_path: путь к JSON-конфигу
        """
        # Определяем правильное имя файла в зависимости от ОС
        if platform.system() == 'Windows':
            self.xray_exe = os.path.join(xray_path, 'xray.exe')
        else:
            self.xray_exe = os.path.join(xray_path, 'xray')
        
        self.config_path = config_path
        self.process = None  # Сюда сохраним процесс xray
    
    def save_config(self, config_dict):
        """Сохраняет конфиг в JSON-файл"""
        with open(self.config_path, 'w', encoding='utf-8') as f:
            json.dump(config_dict, f, indent=2, ensure_ascii=False)
        print(f"✅ Конфиг сохранён: {self.config_path}")
    
    def start(self):
        """Запускает xray-core в фоновом режиме"""
        if not os.path.exists(self.xray_exe):
            print(f"❌ Файл xray не найден: {self.xray_exe}")
            print("💡 Скачайте Xray-core с https://github.com/XTLS/Xray-core/releases")
            return False
        
        if self.process and self.process.poll() is None:
            print("⚠️ Xray уже запущен!")
            return True
        
        try:
            # Запускаем: xray run -c config.json
            cmd = [self.xray_exe, 'run', '-c', self.config_path]
            
            # Для Windows — чтобы окно не мелькало
            if platform.system() == 'Windows':
                self.process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=subprocess.CREATE_NO_WINDOW
                )
            else:
                self.process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
            
            print("🚀 Xray запущен!")
            return True
            
        except Exception as e:
            print(f"❌ Ошибка запуска: {e}")
            return False
    
    def stop(self):
        """Останавливает xray-core"""
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.process.wait()
            print("⏹️ Xray остановлен")
            return True
        print("ℹ️ Xray не был запущен")
        return False
    
    def is_running(self):
        """Проверяет, работает ли xray"""
        return self.process and self.process.poll() is None
    
    def get_logs(self, lines=20):
        """Получает последние строки логов (если процесс завершён)"""
        if not self.process:
            return []
        
        logs = []
        # Читаем stderr (там обычно логи ошибок и подключения)
        if self.process.stderr:
            try:
                for line in self.process.stderr.readlines()[-lines:]:
                    logs.append(line.decode('utf-8', errors='ignore').strip())
            except:
                pass
        return logs