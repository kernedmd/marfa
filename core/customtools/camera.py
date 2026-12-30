# -*- coding: utf-8 -*-
"""Инструмент дома «camera»: смотрит в веб-камеру и возвращает описание."""

TOOL_NAME = "camera"
TOOL_ABOUT = "Смотрит в веб-камеру и возвращает описание того, что видит (объекты, люди, обстановка)"

def run(args: dict) -> str:
    """Смотрит в камеру. Ответ — русский текст."""
    try:
        # Прямой импорт функции из eyes.py
        import sys
        sys.path.insert(0, r'C:\Marfa')
        from core.eyes import describe_camera_text
        result = describe_camera_text()
        return result
    except ImportError as e:
        return f"Модуль для камеры не готов: {e}"
    except Exception as e:
        return f"Ошибка при просмотре в камеру: {e}"
