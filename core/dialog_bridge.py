# -*- coding: utf-8 -*-
"""core/dialog_bridge.py — КРУГ 58: мост «задачи -> живой диалог».

ТЗ «Живой диалог, задачи и ответы»: ходы задач (начало, шаг, финиш)
ложатся в историю диалога записями meta.тип="прогресс" — Создатель
видит в чате, что дом строит, не открывая консоль.

Законы моста:
- живой диалог — СВЕЖАЙШАЯ сессия (по времени файла): задача пишется
  туда, где Создатель разговаривает сейчас; сессий нет — тихо мимо
  (показывать некому);
- поломка моста НИКОГДА не рвёт задачу: любой сбой глотается —
  задача важнее отчёта о ней;
- запись — обычный ход ассистента: история, мозг, экспорт и страж
  видят её как родную, чат рисует карточкой (⟳ строка).
"""
from __future__ import annotations


def _живая_сессия():
    """Самая свежая сессия диалога (по времени файла) или None."""
    try:
        from core.dialog import DialogStore
        store = DialogStore()
        best, best_mt = None, -1.0
        for p in store.dir.glob("session_*.json"):
            mt = p.stat().st_mtime
            if mt > best_mt:
                best, best_mt = p.stem[len("session_"):], mt
        return best
    except Exception:
        return None


def записать(текст, задача=None):
    """Ход задачи — в живой диалог. Сбой — тихо: задача важнее."""
    try:
        sid = _живая_сессия()
        if not sid:
            return False
        from core.dialog import DialogStore
        meta = {"тип": "прогресс"}
        if задача:
            meta["задача"] = str(задача)[:32]
        DialogStore().append(sid, "assistant",
                             "⟳ " + str(текст)[:500], meta=meta)
        return True
    except Exception:
        return False
