# ============================================================
# run_tests.ps1 Ч прогон тестов дома, v2 (краткий итог на экран,
# полный протокол Ч в logs\tests_last.txt).
# ”рок 21.11: окно закрывалось сразу после прогона Ч —оздатель не
# успевал прочитать ошибки. “еперь итог остаЄтс€ на экране (пауза
# в bat-обЄртке), а протокол цел, даже если окно всЄ же закрылось.
# ============================================================
. "$PSScriptRoot\_common.ps1"

# ѕитон пишет в трубу по-русски, а не кракоз€брами локальной кодировки.
$env:PYTHONIOENCODING = "utf-8"

# “есты живут в отдельном доме test_dev Ч насто€щий дом не трогаем.
#  1 аудита-5 (суд в config.py): %TEMP% лежит внутри AppData, суд
# признаЄт такой дом Ђсистемной папкойї и рон€ет импорт дома ƒќ старта
# тестов (живой случай Z440 30.11.2026: код 4, 0 тестов). test_dev
# р€дом с репо суд признаЄт Ч в пути нет маркеров (windows/appdata/...).
$env:MARFA_HOME = Join-Path $script:HomeDir "test_dev"

$logFile = Join-Path $script:LogsDir "tests_last.txt"

$py = $script:VenvPython
if (-not (Test-Path $py)) { $py = $script:PythonExe }
if (-not (Test-Path $py)) {
    Write-Host "Ќет venv и нет python311 Ч запусти 00_install_all.bat" -ForegroundColor Red
    exit 1
}

Set-Content -Path $logFile -Encoding UTF8 -Value @(
    "ћј–‘ј Ч прогон тестов " + (Get-Date -Format "yyyy-MM-dd HH:mm"),
    "ƒом: " + $script:HomeDir,
    "Python: " + $py,
    "============================================================"
)

Write-Host ("ѕротокол прогона: " + $logFile)
Write-Host ""

Push-Location $script:HomeDir
# „ерез cmd: stderr (например, ЂNo module named pytestї) вливаетс€ в
# общий поток и попадает в протокол, а не рон€ет ps1 (EAP=Stop в _common).
$cmd = $py + " -m pytest tests/ -v 2>&1"
cmd /c $cmd | ForEach-Object { Write-Host $_; $_ } | Out-File -FilePath $logFile -Append -Encoding UTF8
$code = $LASTEXITCODE
Pop-Location

Write-Host ""
Write-Host "=== последние строки протокола (полный Ч в файле выше) ==="
Get-Content -Path $logFile -Tail 12 | ForEach-Object { Write-Host $_ }
exit $code

