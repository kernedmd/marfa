@echo off
chcp 65001 >nul
title МАРФА — тонкий ответ архитектору (v1.0)
rem BTN99 1.0

rem ============================================================
rem  КНОПКА 99 «ТОНКИЙ ОТВЕТ» — круг 50, ремонтная (17.12.2026).
rem  Зачем: полный ответный бандл кнопки 98 собрал ВСЮ историю
rem  дома — около 757 МБ, потому что старая история дома ещё не
rem  пережата хирургией круга 49 (дожим — круг 51). В чат такой
rem  файл не влезает, и не надо: новое в доме — только коммиты
rem  ПОСЛЕ a3f8fbd (дерево дома до круга 49) и ПОСЛЕ e9bc778
rem  (голова круга 50 станции). Оба хеша у архитектора есть и
rem  проверены — значит связке достаточно нести ТОЛЬКО новое.
rem  Как: git bundle create outgoing\marfa-thin-*.bundle main
rem       --not a3f8fbdffa2ef17fb413a405723f63e840d2c5fd и
rem       --not e9bc778cde77bc7c82c75e03a2756526572f360a
rem       (--not, только если e9bc778 врос в main).
rem  Почему --not, а не галочка-крышка: крышка в cmd.exe —
rem  спецсимвол экрана и съела бы аргумент. Механика испытана
rem  на станции: такая связка несла один коммит — 10 КБ, приём
rem  со стороны предпосылки — чистый.
rem  Кнопка НЕ трогает дерево, НЕ пушит, НЕ гасит и НЕ будит
rem  дом: читает историю, пишет ОДИН бандл в outgoing\ и копию
rem  протокола батареи туда же. Повторный запуск безопасен.
rem  Законы кругов 19/21/28 живут и здесь: временная копия,
rem  ОБЩИЙ замок петли с кнопками 80/98, голос упавшего шага,
rem  токены не печатаются (СТРАЖ Ф105).
rem  Пустой ответ честен: если в доме нет новых коммитов после
rem  a3f8fbd — значит кнопка 98 полный цикл не прогоняла, и я
rem  так и скажу.
rem ============================================================

:: ---------- 0a. Временная копия: кнопка переживёт смену себя ----------
if /i "%~f0"=="%TEMP%\marfa_99_run.bat" goto :run
del /q "%TEMP%\marfa_99_run.bat" >nul 2>&1
copy /y "%~f0" "%TEMP%\marfa_99_run.bat" >nul 2>&1
if not exist "%TEMP%\marfa_99_run.bat" goto :run
echo [0] Работаю с временной копии — слияние может обновить кнопку на ходу
cmd /c ""%TEMP%\marfa_99_run.bat" %*"
exit /b %ERRORLEVEL%

:run
cd /d C:\Marfa
rem ТИХИЙ GIT (закон круга 21): петля не виснет на вопросах без ответа.
set "GIT_TERMINAL_PROMPT=0"
set "STEP=старт"

echo ============================================================
echo  МАРФА — ТОНКИЙ ОТВЕТ АРХИТЕКТОРУ: связка только НОВЫХ
echo  коммитов дома + копия протокола батареи. Не закрывай окно
echo  до конца — потом пришли его архитектору целиком.
echo ============================================================

:: ---------- 0e. Страж одной петли: общий замок с 80 и 98 ----------
set "SYNC_LOCK=%TEMP%\marfa_sync.pid"
set "MYPID="
for /f %%p in ('powershell -NoProfile -Command "(Get-CimInstance Win32_Process -Filter ('ProcessId={0}' -f $PID)).ParentProcessId"') do set "MYPID=%%p"
if not defined MYPID (
  echo [i] Страж петли спит ^(не вижу свой PID^) — работаю без него, расскажи архитектору
  goto :no_lock
)
if not exist "%SYNC_LOCK%" goto :lock_take
set /p LOCKPID=<"%SYNC_LOCK%"
tasklist /FI "PID eq %LOCKPID%" 2>nul | findstr /i "cmd.exe" >nul 2>&1
if errorlevel 1 goto :lock_take
echo [!] Прогон уже идёт ^(PID %LOCKPID% — кнопка 80, 98 или 99^) — второй не стартует.
echo     Дождись конца в первом окне или закрой его и нажми кнопку снова.
pause
exit /b 0
:lock_take
>"%SYNC_LOCK%" echo %MYPID%
set "LOCKED=1"
:no_lock

:: ---------- 0b. Предпосылки ----------
set "STEP=0b: предпосылки (git, .git)"
git --version >nul 2>&1
if errorlevel 1 (
  echo [x] git не найден в PATH — лечение: scripts\05_install_git.bat ^(кнопка 05^).
  goto :fail
)
if not exist .git (
  echo [x] В C:\Marfa нет .git — скажи архитектору, это ненормально для живого дома.
  goto :fail
)

:: ---------- 1. Есть ли что отвечать ----------
set "STEP=1: новые коммиты"
set "MAINH="
for /f "delims=" %%h in ('git rev-parse --verify main 2^>nul') do set "MAINH=%%h"
if not defined MAINH (
  echo [x] Ветки main в доме нет — скажи архитектору, пришли это окно целиком.
  goto :fail
)
echo [1] Голова main: %MAINH%
if "%MAINH%"=="a3f8fbdffa2ef17fb413a405723f63e840d2c5fd" (
  echo [x] Новых коммитов нет — дом всё ещё на дереве ДО круга 49.
  echo     Значит кнопка 98_авторемонт.bat полный цикл не прогоняла.
  echo     Запусти её, дождись ГОТОВО — затем вернись ко мне.
  goto :done_nothing
)

:: ---------- 2. Сборка тонкой связки ----------
set "STEP=2: тонкая связка"
if not exist outgoing mkdir outgoing
for %%f in (outgoing\marfa-thin-*.bundle) do if exist "%%f" (
  echo     убираю старую тонкую связку: outgoing\%%~nxf
  del /q "%%f" >nul 2>&1
)
rem Предпосылки — то, что у архитектора УЖЕ есть, в связку не едет:
rem a3f8fbd — дерево дома до круга 49.
set "NOTARGS=--not a3f8fbdffa2ef17fb413a405723f63e840d2c5fd"
rem e9bc778 — голова круга 50 станции: исключаю, только если она вросла в main.
git merge-base --is-ancestor e9bc778cde77bc7c82c75e03a2756526572f360a main >nul 2>&1
if not errorlevel 1 (
  set "NOTARGS=%NOTARGS% e9bc778cde77bc7c82c75e03a2756526572f360a"
  echo [2] Круг 50 станции ^(e9bc778^) врос в main — из связки исключаю и его
) else (
  echo [!] Головы круга 50 ^(e9bc778^) в main НЕ вижу — приём круга 50 не врос?
  echo     Соберу связку без этой предпосылки — архитектор разберётся по окну.
)
for /f %%t in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmm"') do set STAMP=%%t
echo [2] Собираю тонкую связку — только коммиты после a3f8fbd и e9bc778 ...
git bundle create "outgoing\marfa-thin-%STAMP%.bundle" main %NOTARGS% >nul 2>&1
if errorlevel 1 (
  echo [x] Связка не собралась. Повторяю с видимым выводом:
  git bundle create "outgoing\marfa-thin-%STAMP%.bundle" main %NOTARGS%
  goto :fail
)
set "BZ="
for %%z in ("outgoing\marfa-thin-%STAMP%.bundle") do set "BZ=%%~zz"
if not defined BZ (
  echo [x] Связка не нашлась после сборки — скажи архитектору, это окно целиком.
  goto :fail
)
echo [2] Готово: outgoing\marfa-thin-%STAMP%.bundle — %BZ% байт
if %BZ% GTR 104857600 (
  echo     [!] СВЯЗКА ТЯЖЁЛАЯ — больше 100 МБ, в чат может не влезть.
  echo     Скажи архитектору размер — разберём, что новое втащило в историю.
) else (
  echo     Размер — в чат влезает ^(порог беспокойства 100 МБ^).
)

:: ---------- 3. Проверка до отсылки: sha256 + bundle verify ----------
set "STEP=3: проверка связки"
echo [3] Контрольная сумма:
certutil -hashfile "outgoing\marfa-thin-%STAMP%.bundle" SHA256
echo [3] Проверяю связку изнутри — предпосылки и голову увидишь ниже:
git bundle verify "outgoing\marfa-thin-%STAMP%.bundle"
if errorlevel 1 (
  echo [x] Связка не проходит собственную проверку — скажи архитектору, окно целиком.
  goto :fail
)

:: ---------- 4. Копия протокола батареи ----------
set "STEP=4: протокол батареи"
if exist logs\tests_last.txt (
  copy /y logs\tests_last.txt outgoing\marfa-battery.txt >nul
  if errorlevel 1 (
    echo [x] Копия протокола не сделалась — скажи архитектору, окно целиком.
    goto :fail
  )
  echo [4] Протокол батареи скопирован: outgoing\marfa-battery.txt
  echo     ----- начало протокола -----
  powershell -NoProfile -Command "Get-Content -Path 'logs\tests_last.txt' -TotalCount 4"
  echo     ...
  powershell -NoProfile -Command "Get-Content -Path 'logs\tests_last.txt' -Tail 10"
  echo     ----- конец протокола -----
) else (
  echo [!] logs\tests_last.txt не нашёлся — батарея не гонялась? Скажи архитектору.
)

:: ---------- 5. Доклад: история сверху и вес дома ----------
set "STEP=5: доклад"
echo [5] Последние коммиты дома — сверху свежие:
git log --oneline -10 main
echo.
echo [5] Вес истории дома — для дожима хирургии круга 49:
git count-objects -v

echo ============================================================
echo  ГОТОВО. Положи в чат архитектору ДВА файла из C:\Marfa\outgoing\:
echo    1. marfa-thin-%STAMP%.bundle — тонкая связка
echo    2. marfa-battery.txt — протокол батареи
echo  И пришли это окно целиком.
echo.
echo  Полный тяжёлый бандл из outgoing\ — НЕ НОСИ, можно удалить:
echo  вся история дома остаётся в C:\Marfa\.git, а кнопка 98 при
echo  следующем прогоне уберёт его сама.
echo ============================================================
if defined LOCKED del /q "%SYNC_LOCK%" >nul 2>&1
pause
exit /b 0

:done_nothing
if defined LOCKED del /q "%SYNC_LOCK%" >nul 2>&1
pause
exit /b 0

:fail
echo ============================================================
echo  ОСТАНОВКА ПО ОШИБКЕ. Протокол: docs\SYNC_PROTOCOL_v1.md (v1.14)
if not defined STEP set "STEP=неизвестен — петля упала до первого шага"
echo  Упал шаг: %STEP%
echo.
echo  Живая диагностика — пришли архитектору этот блок целиком:
git --version 2>&1
git count-objects -v 2>&1
if exist .git (echo  .git: на месте) else (echo  .git: ПАПКИ НЕТ в %CD% — скажи архитектору)
echo  CWD: %CD%
echo ============================================================
if defined LOCKED del /q "%SYNC_LOCK%" >nul 2>&1
pause
exit /b 1
