# -*- coding: utf-8 -*-
"""Инструмент дома «screenshot»: делает скриншот экрана и возвращает описание."""

TOOL_NAME = "screenshot"
TOOL_ABOUT = "Делает скриншот экрана и возвращает описание того, что на нём"


def run(args: dict) -> str:
    """Делает скриншот экрана. Мозг дома зовёт с args; ответ — русский текст."""
    try:
        import mss
        import base64
        from pathlib import Path
        
        # Делаем скриншот
        with mss.mss() as sct:
            monitor = sct.monitors[0]  # Все экраны
            screenshot = sct.grab(monitor)
            
            # Сохраняем во временный файл
            img_path = Path(r"C:\Marfa\data\temp_screenshot.png")
            mss.tools.to_png(screenshot.rgb, screenshot.size, output=str(img_path))
            
            # Кодируем в base64 для передачи
            img_data = base64.b64encode(img_path.read_bytes()).decode('utf-8')
            
            return f"Скриншот сделан. Размер: {screenshot.width}x{screenshot.height}. Изображение сохранено в {img_path}. Base64 (первые 100 символов): {img_data[:100]}..."
    except ImportError as e:
        return f"Модуль mss не установлен. Ошибка: {e}. Нужно выполнить: pip install mss"
    except Exception as e:
        return f"Ошибка при создании скриншота: {e}"
