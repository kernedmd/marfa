@echo off
chcp 65001 >nul
title МАРФА — авторемонт дома (одна кнопка, v1.0)
rem BTN98 1.0

rem ============================================================
rem  КНОПКА 98 «АВТОРЕМОНТ ДОМА» — круг 50 (17.12.2026), по просьбе
rem  Создателя: «выполни все автоматом». Один прогон до конца, ноль
rem  ручного труда:
rem    [0] предпосылки (git, .git, python)  ->  [1] точка сохранения
rem    (ничего не теряется)  ->  [2] гигиена .git (подмет tmp_pack,
rem    тихий git)  ->  [3] приём ВСЕХ бандлов архитектора из incoming\
rem    (проверка ДО вскрытия, сбой одного — не смерть петли) + сверка
rem    дерева с головой бандла  ->  [4] дом тих (Стоп_Марфа)  ->
rem    [5] батарея (полный протокол logs\tests_last.txt)  ->  [6]
rem    коммит  ->  [7] вес истории + пуш канона на GitHub (после
rem    хирургии — с заменой, дожим круга 49)  ->  [8] ответный бандл
rem    для архитектора  ->  [9] дом поднимаю обратно.
rem  Законы кругов 19/21/28 живут и здесь: временная копия, одна
rem  петля (ОБЩИЙ замок с кнопкой 80), голос упавшего шага, коммит
rem  под контролем, токены не печатаются (СТРАЖ Ф105).
rem  Повторный запуск безопасен. Протокол: docs\SYNC_PROTOCOL_v1.md
rem  (v1.14). Батарее не мешает живое состояние дома: песочница круга
rem  50 изолирует константы, кнопка даёт свежий тест-дом на прогон.
rem ============================================================

:: ---------- 0a. Временная копия: кнопка переживёт смену себя ----------
rem Закон круга 19: работающий файл не трогаем НИКОГДА — cmd.exe
rem читает батник по смещению байтов, слияние может переписать тело
rem на ходу. Петля доезжает на старом теле, новое — со следующего
rem запуска.
if /i "%~f0"=="%TEMP%\marfa_98_run.bat" goto :run
del /q "%TEMP%\marfa_98_run.bat" >nul 2>&1
copy /y "%~f0" "%TEMP%\marfa_98_run.bat" >nul 2>&1
if not exist "%TEMP%\marfa_98_run.bat" goto :run
echo [0] Работаю с временной копии — слияние может обновить кнопку на ходу
cmd /c ""%TEMP%\marfa_98_run.bat" %*"
exit /b %ERRORLEVEL%

:run
cd /d C:\Marfa
rem ТИХИЙ GIT (закон круга 21): петля не виснет на вопросах без ответа.
set "GIT_TERMINAL_PROMPT=0"
set "BADFLAG=%TEMP%\marfa_badbundle.flag"
del /q "%BADFLAG%" >nul 2>&1
set "STEP=старт"

echo ============================================================
echo  МАРФА — АВТОРЕМОНТ ДОМА (круг 50): приём бандлов, батарея,
echo  пуш канона, ответный бандл. Не закрывай окно до «ГОТОВО».
echo ============================================================

:: ---------- 0e. Страж одной петли: общий замок с кнопкой 80 ----------
rem Закон круга 21: один дом — одна петля на .git. Замок ОБЩИЙ с
rem кнопкой 80 (marfa_sync.pid): авторемонт и автосинк планировщика
rem не дерутся на одних pack-файлах.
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
echo [!] Прогон уже идёт ^(PID %LOCKPID% — кнопка 80 или 98^) — второй не стартует.
echo     Дождись ГОТОВО в первом окне или закрой его и нажми кнопку снова.
pause
exit /b 0
:lock_take
>"%SYNC_LOCK%" echo %MYPID%
set "LOCKED=1"
:no_lock

:: ---------- 0b. Предпосылки ----------
set "STEP=0b: предпосылки (git, .git, python)"
git --version >nul 2>&1
if errorlevel 1 (
  echo [x] git не найден в PATH — лечение: scripts\05_install_git.bat ^(кнопка 05^),
  echo     затем запусти меня снова.
  goto :fail
)
if not exist .git (
  echo [x] В C:\Marfa нет .git — сначала один раз запусти scripts\80_sync_github.bat
  echo     ^(она создаст репозиторий дома^), затем вернись ко мне.
  goto :fail
)
git remote get-url origin >nul 2>&1
if errorlevel 1 (
  git remote add origin https://github.com/kernedmd/marfa.git
  echo [i] Добавил удалёнку origin ^(github.com/kernedmd/marfa^)
)
set "PY="
if exist venv\Scripts\python.exe ( set "PY=venv\Scripts\python.exe"
) else if exist python311\python.exe ( set "PY=python311\python.exe"
) else ( set "PY=python" )
"%PY%" --version >nul 2>&1
if errorlevel 1 (
  echo [x] python не отвечает ^(%PY%^) — лечение: scripts\00_install_all.bat ^(кнопка 00^)
  goto :fail
)
if not exist incoming mkdir incoming

:: ---------- 1. Точка сохранения: что бы ни было — ничего не теряется ----------
set "STEP=1: точка сохранения"
git add -A
git diff --cached --quiet
if errorlevel 1 (
  git commit -q -m "точка сохранения перед авторемонтом (авто)"
  if errorlevel 1 (
    echo [x] точка сохранения не создалась — покажи архитектору вывод git выше
    goto :fail
  )
  echo [1] Точка сохранения создана — откат всегда возможен
) else (
  echo [1] Дерево чистое — точка сохранения не нужна
)

:: ---------- 2. Гигиена .git: подметаем за мёртвыми fetch ----------
set "STEP=2: гигиена .git"
git config gc.auto 0
for %%p in (".git\objects\pack\tmp_pack_*") do if exist "%%~p" (
  echo     подметаю обрезок мёртвого fetch: %%~nxp
  del /q "%%~p" >nul 2>&1
)

:: ---------- 3. Приём бандлов архитектора ----------
set "STEP=3: приём бандлов"
set "IMPORTED=0"
if exist incoming\*.bundle (
  for /f "delims=" %%b in ('dir /b /o-d incoming\*.bundle') do (
    echo [3] Приём bundle архитектора: incoming\%%b
    call :import_bundle "incoming\%%b"
    if errorlevel 1 (
      echo     [!] %%b не принят — еду к следующему, петля не роняется ^(круг 50^)
      >>"%BADFLAG%" echo incoming\%%b
    ) else (
      set "IMPORTED=1"
    )
  )
) else (
  echo [3] Входящих бандлов нет — ремонтирую локальное состояние
)
if exist "%BADFLAG%" (
  echo     [!] Не принятые bundle ^(перекачай от архитектора и запусти меня снова^):
  type "%BADFLAG%"
  del /q "%BADFLAG%" >nul 2>&1
)

:: ---------- 3y. Сверка дерева с головой бандла (анти-гибрид) ----------
if not "%IMPORTED%"=="1" goto :no_treecheck
git diff --stat FETCH_HEAD -- core tests web scripts docs > "%TEMP%\marfa_hybrid.txt" 2>&1
for %%z in ("%TEMP%\marfa_hybrid.txt") do if %%~zz GTR 0 (
  echo [3y] [!] ДЕРЕВО ОТЛИЧАЕТСЯ от головы бандла ^(канон-каталоги^) —
  echo      список отличий: %TEMP%\marfa_hybrid.txt — покажи архитектору.
) else (
  echo [3y] Дерево совпадает с головой бандла — гибрида нет
)
del /q "%TEMP%\marfa_hybrid.txt" >nul 2>&1
:no_treecheck

:: ---------- 3z. Смена тела: объявление (закон круга 19) ----------
if not "%IMPORTED%"=="1" goto :no_selfupdate
if not exist "scripts\98_авторемонт.bat" goto :no_selfupdate
fc /b "%~f0" "scripts\98_авторемонт.bat" >nul 2>&1
if errorlevel 2 goto :no_selfupdate
if not errorlevel 1 goto :no_selfupdate
echo [3z] Слияние принесло новое тело кнопки — прогон доезжаю на старом,
echo      новое вступит в силу со следующего запуска.
:no_selfupdate

:: ---------- 3r. Голос закона (круг 22): файлы, не процессы ----------
if "%IMPORTED%"=="1" (
  echo [3r] Приём обновил файлы, не процессы — поэтому я сам погашу дом
  echo      перед батареей и подниму его после ^(шаги [4] и [9]^).
)

:: ---------- 4. Дом тих: честной батарее никто не мешает ----------
set "STEP=4: тишина дома"
if exist Стоп_Марфа.bat (
  call Стоп_Марфа.bat
  echo [4] Дом остановлен — батарея быстрее и без помех живых служб.
) else (
  echo [4] Стоп_Марфа.bat не нашёлся — иду с живым домом, батарея будет дольше.
)

:: ---------- 5. Батарея ----------
set "STEP=5: батарея"
set "PYTHONIOENCODING=utf-8"
set "MARFA_HOME=%TEMP%\marfa_dev_98"
if exist "%TEMP%\marfa_dev_98" rmdir /s /q "%TEMP%\marfa_dev_98"
if not exist logs mkdir logs
echo [5] Батарея идёт ^(3-7 минут, окно не закрывай^). Полный протокол:
echo     C:\Marfa\logs\tests_last.txt
> logs\tests_last.txt echo МАРФА — авторемонт, батарея %date% %time%
>> logs\tests_last.txt echo Дом: C:\Marfa  Тест-дом: %TEMP%\marfa_dev_98 ^(свежий^)
>> logs\tests_last.txt echo ============================================================
"%PY%" -m pytest tests/ -q --tb=short -W error::SyntaxWarning >> logs\tests_last.txt 2>&1
set "BATTERY_EC=%ERRORLEVEL%"
echo     ----- последние строки протокола -----
powershell -NoProfile -Command "Get-Content -Path 'logs\tests_last.txt' -Tail 12"
echo     ----------------------------------------
if "%BATTERY_EC%"=="0" (
  echo     БАТАРЕЯ ЗЕЛЁНАЯ — дом здоров.
) else (
  echo     [!] БАТАРЕЯ КРАСНАЯ ^(код %BATTERY_EC%^) — не катастрофа: канон всё
  echo     равно уходит архитектору, разбор по logs\tests_last.txt.
  echo     Покажи мне это окно целиком.
)
rmdir /s /q "%TEMP%\marfa_dev_98" >nul 2>&1

:: ---------- 6. Коммит синхронизации ----------
set "STEP=6: коммит"
git add -A
git diff --cached --quiet
if errorlevel 1 (
  git commit -q -m "авторемонт: приём круга 50 + батарея (авто)"
  if errorlevel 1 (
    echo [x] коммит авторемонта не создался — покажи архитектору вывод git выше
    goto :fail
  )
  echo [6] Коммит создан
) else (
  echo [6] Новых изменений нет
)

:: ---------- 7. Пуш канона на GitHub ----------
set "STEP=7: пуш канона"
set "GSZ=0"
for /f "tokens=2" %%s in ('git count-objects -v 2^>nul ^| findstr /C:"size:"') do set /a GSZ+=%%s
for /f "tokens=2" %%s in ('git count-objects -v 2^>nul ^| findstr /C:"size-pack:"') do set /a GSZ+=%%s
if %GSZ% GTR 102400 (
  echo [7] [x] История тяжёлая ^(~%GSZ% КБ, порог 102400^) — дожим хирургии круга 49
  echo     не выполнен: пуш не делаю, покажи архитектору это окно.
  goto :skip_push
)
echo [7] Пуш канона в github.com/kernedmd/marfa ...
git push origin main
if errorlevel 1 (
  echo     обычный пуш не прошёл — после хирургии истории это ожидаемо:
  echo     замена канона GitHub с силой ^(дожим круга 49, хозяин один^):
  git push --force origin main
  if errorlevel 1 (
    echo     [!] Пуш не прошёл — не смертельно. Войди в GitHub ^(окно входа —
    echo     норма: kernedmd^) или см. docs\GITHUB_PUSH.md; токены в чат —
    echo     никогда ^(СТРАЖ Ф105^). Запусти меня снова — доеду с места обрыва.
  ) else (
    echo     Канон заменён — GitHub живёт новой историей дома.
  )
) else (
  echo     Канон влит в GitHub.
)
:skip_push

:: ---------- 8. Ответный бандл архитектору ----------
set "STEP=8: ответный бандл"
if not exist outgoing mkdir outgoing
for %%f in (outgoing\*.bundle) do if %%~zf GTR 104857600 (
  echo     [!] убираю тяжёлый мусор старой истории: outgoing\%%~nxf ^(%%~zf байт^)
  del /q "outgoing\%%~nxf"
)
for /f %%t in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmm"') do set STAMP=%%t
set "BUNDLE_OK=1"
git bundle create "outgoing\marfa-%STAMP%.bundle" main >nul 2>&1
if errorlevel 1 (
  set "BUNDLE_OK=0"
  echo [8] [x] Ответный бандл НЕ собрался — покажи архитектору это окно целиком.
) else (
  echo [8] Ответный бандл готов: outgoing\marfa-%STAMP%.bundle
)

:: ---------- 9. Дом поднимаю обратно ----------
set "STEP=9: подъём дома"
rem тест-дом батареи НЕ наследуется живому дому: иначе панель
rem поднялась бы в %TEMP%\marfa_dev_98 — песочница не живёт дольше прогона
set "MARFA_HOME="
start "МАРФА — старт дома" /min "%PY%" start_marfa.py
echo [9] Дом поднимается в новом окне — панель http://127.0.0.1:5001
echo     оживёт через минуту-две.

echo ============================================================
echo  ГОТОВО. Последние коммиты:
git log --oneline -3
echo.
echo  Приём состоялся: %IMPORTED% ^(1 — да, 0 — нет^). Батарея: см. шаг [5].
if "%BUNDLE_OK%"=="1" (
  echo  Ответный бандл для архитектора: outgoing\marfa-%STAMP%.bundle —
  echo  положи его в чат: архитектор разберёт красное и вернёт правки.
)
echo ============================================================
if defined LOCKED del /q "%SYNC_LOCK%" >nul 2>&1
pause
exit /b %BATTERY_EC%

:import_bundle
rem КРУГ 50, ЗАКОН «ПРОВЕРКА ДО ВСКРЫТИЯ» (как у кнопки 80 v3.10):
rem сначала подметаем обрезки мёртвых fetch (урок krug49 14.12:
rem tmp_pack_yhbOPK держал приём), затем проверяем связку ЦЕЛИКОМ —
rem битая копия честно отказана ДО вскрытия, петля едет к следующей.
for %%p in (".git\objects\pack\tmp_pack_*") do if exist "%%~p" (
  echo     подметаю обрезок мёртвого fetch: %%~nxp
  del /q "%%~p" >nul 2>&1
)
git bundle verify %1 >nul 2>&1
if errorlevel 1 (
  echo     [x] %~nx1 не проходит проверку целостности ^(git bundle verify^):
  echo     битая копия или обрыв передачи — перекачай от архитектора.
  exit /b 1
)
rem двухступенчатый вход (урок бандла-1930): сначала main, нет — HEAD
git fetch %1 main
if errorlevel 1 (
  echo     ветки main в bundle нет — пробую HEAD ^(архитектор мог собрать по HEAD^)
  git fetch %1 HEAD
  if errorlevel 1 ( echo [x] fetch не удался — bundle битый? & exit /b 1 )
  echo     HEAD принят — история архитектора в bundle без ветки, это нормально
)
git merge-base --is-ancestor FETCH_HEAD HEAD >nul 2>&1
if not errorlevel 1 (
  echo     история архитектора уже вросла в дом
  del /q %1 >nul 2>&1
  echo     [i] %~nx1 убран из incoming — уже в истории дома
  exit /b 0
)
git merge-base HEAD FETCH_HEAD >nul 2>&1
if errorlevel 1 (
  rem несвязанные истории: разовое УСЫНОВЛЕНИЕ — дерево архитектора
  rem целиком, уникальные файлы дома остаются; конфликтов не бывает
  echo     истории не связаны — усыновление ^(автомат, один раз^):
  git merge --no-commit --allow-unrelated-histories FETCH_HEAD >nul 2>&1
  git checkout FETCH_HEAD -- .
  git add -A
  git commit -q -m "приём: архитектор %~nx1 (усыновление, автомат)"
  if errorlevel 1 (
    git merge --abort >nul 2>&1
    echo [x] усыновление не удалось — покажи архитектору вывод git status
    exit /b 1
  )
  echo     усыновление выполнено: версии архитектора приняты, твоё уникальное цело
  del /q %1 >nul 2>&1
  exit /b 0
)
git merge FETCH_HEAD --no-edit -X theirs -m "приём: архитектор %~nx1"
if errorlevel 1 (
  rem конфликт при общей истории: архитектор сильнее (протокол)
  git checkout --theirs -- . 2>nul
  git add -A
  git commit -q --no-edit -m "приём: архитектор %~nx1 (авторазрешение)"
  if errorlevel 1 (
    git merge --abort >nul 2>&1
    echo [x] конфликт не решается автоматом — покажи архитектору вывод git status
    exit /b 1
  )
)
del /q %1 >nul 2>&1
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
if exist .git_old echo  .git_old: ЕСТЬ — история уезжала в хирургию, не удаляй, скажи архитектору
echo  CWD: %CD%
echo ============================================================
if defined LOCKED del /q "%SYNC_LOCK%" >nul 2>&1
pause
exit /b 1
