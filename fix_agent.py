# -*- coding: utf-8 -*-
"""Добавить кнопку 'Новый разговор' в chat.html."""
import re

f = r"C:\Marfa\web\templates\chat.html"
with open(f, "r", encoding="utf-8") as fh:
    content = fh.read()

# 1. Проверяем, есть ли уже кнопка
if "newSession" in content:
    print("✅ Функция newSession уже есть в файле")
else:
    # 2. Добавляем функцию после hardReload
    content = content.replace(
        'function hardReload() {\nwindow.location.href = window.location.pathname + \'?_=\' + Date.now();\n}',
        '''function hardReload() {
window.location.href = window.location.pathname + '?_=' + Date.now();
}

function newSession() {
if (!confirm("Начать новый разговор? История текущего будет в архиве (Ctrl+E).")) return;
SID = "s" + Date.now() + "-" + Math.random().toString(36).slice(2, 10);
localStorage.setItem("marfa-session", SID);
document.getElementById("chat").innerHTML = '<div class="msg ai">Привет! Я Марфа. Спрашивай что угодно.</div>';
totalTokens = 0;
updateTokenCounter();
showToast("🆕 Новый разговор — чистый контекст");
}'''
    )
    print("✅ Функция newSession добавлена")

# 3. Проверяем, есть ли кнопка в HTML
if 'id="new-btn"' not in content:
    # Добавляем кнопку после reload-btn
    content = content.replace(
        '<button id="reload-btn" onclick="hardReload()"',
        '<button id="reload-btn" onclick="hardReload()"><button id="new-btn" onclick="newSession()" title="Новый разговор — чистый контекст, быстрее ответы (Ctrl+N)">🆕 Новый</button>'
    )
    print("✅ Кнопка 🆕 Новый добавлена")

# 4. Добавляем стиль для кнопки
if '#new-btn' not in content:
    content = content.replace(
        '#theme, #eye, #archive-btn, #reload-btn {',
        '#theme, #eye, #archive-btn, #reload-btn, #new-btn {'
    )
    print("✅ Стиль для кнопки добавлен")

# 5. Добавляем Ctrl+N
if "e.key === 'n'" not in content:
    content = content.replace(
        "if (e.ctrlKey && e.shiftKey && (e.key === 'R' || e.key === 'r')) { e.preventDefault(); hardReload(); }",
        "if (e.ctrlKey && e.shiftKey && (e.key === 'R' || e.key === 'r')) { e.preventDefault(); hardReload(); }\nif (e.ctrlKey && e.key === 'n') { e.preventDefault(); newSession(); }"
    )
    print("✅ Горячая клавиша Ctrl+N добавлена")

with open(f, "w", encoding="utf-8") as fh:
    fh.write(content)

print("✅ Готово. Обнови страницу в браузере (Ctrl+Shift+R)")