import os

_ALLOWED_DIRS = ("uploads", "attachments")
_ALLOWED_EXTS = (".jpg", ".jpeg", ".png", ".gif")
_MAX_BYTES = 10 * 1024 * 1024  # 10 MB


def _validate_image_path(path: str) -> bool:
    """Принимает только пути из uploads/ или attachments/.
    Только .jpg, .jpeg, .png, .gif. Максимум 10 МБ.
    Возвращает True/False.
    """
    if not path:
        return False

    # нормализуем
    p = os.path.normpath(path)
    parts = p.replace("/", "\\").split("\\")

    # папка-родитель — uploads или attachments
    if not parts or parts[-2] not in _ALLOWED_DIRS:
        return False

    # расширение
    ext = os.path.splitext(p)[1].lower()
    if ext not in _ALLOWED_EXTS:
        return False

    # размер
    if not os.path.isfile(p):
        return False

    size = os.path.getsize(p)
    if size <= 0 or size > _MAX_BYTES:
        return False

    return True
