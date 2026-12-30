"""core/vision.py - Ф219 ЗРЕНИЕ: Марфа видит изображения."""
from pathlib import Path

_ALLOWED_DIRS = {"uploads", "attachments"}
_ALLOWED_EXTS = {".jpg", ".jpeg", ".png", ".gif"}
_MAX_SIZE = 10 * 1024 * 1024


def _validate(path: str):
    """Проверить путь к изображению. Возвращает (ok, ошибка)."""
    if not path or not path.strip():
        return False, "путь пуст"
    p = Path(path).resolve()
    if p.parent.name not in _ALLOWED_DIRS:
        return False, f"директория '{p.parent.name}' не в белом списке"
    if p.suffix.lower() not in _ALLOWED_EXTS:
        return False, f"расширение '{p.suffix}' не разрешено"
    if not p.is_file():
        return False, "файл не найден"
    if p.stat().st_size > _MAX_SIZE:
        return False, "файл больше 10 МБ"
    return True, ""


def read_image(path: str) -> str:
    """Прочитать метаданные изображения."""
    ok, err = _validate(path)
    if not ok:
        return f"СТРАЖ отказал: {err}"
    p = Path(path).resolve()
    stat = p.stat()
    size_kb = stat.st_size / 1024
    return (
        f"Изображение: {p.name}\n"
        f"Размер: {size_kb:.1f} КБ\n"
        f"Формат: {p.suffix[1:].upper()}"
    )
