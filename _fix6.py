# -*- coding: utf-8 -*-
from pathlib import Path

p = Path(r"scripts\start_marfa.ps1")
s = p.read_text(encoding="cp1251")
orig = s

marker = "& $script:VenvPython -m web.app"
block = '''# --- Автозапуск ушей (если не живы) ---
$earsStatus = Join-Path $script:HomeDir "data\\ears_status.json"
$needEars = $true
if (Test-Path $earsStatus) {
    $st = Get-Item $earsStatus
    if (((Get-Date) - $st.LastWriteTime).TotalSeconds -lt 90) { $needEars = $false }
}
if ($needEars) {
    Write-Host "уши: запускаю в фоне..."
    Start-Process -WindowStyle Hidden -FilePath $script:VenvPython -ArgumentList "sensors\\ears.py", "--service" -WorkingDirectory $script:HomeDir
} else {
    Write-Host "уши: уже живы"
}
'''

if marker in s:
    p.with_suffix(".ps1.bak").write_text(orig, encoding="cp1251")
    s = s.replace(marker, block + "\n" + marker, 1)
    p.write_text(s, encoding="cp1251")
    print("OK: start_marfa.ps1 — автозапуск ушей добавлен (cp1251)")
else:
    print("!! маркер '& $script:VenvPython -m web.app' НЕ НАЙДЕН — файл не тронут")