@echo off
chcp 65001 >nul
title МАРФА — лёгкий дом: хирургия истории (v1.0)
rem BTN100 1.0

rem ============================================================
rem  КНОПКА 100 «ЛЁГКИЙ ДОМ» — круг 51 (17.12.2026). Диагноз
rem Architecture: тонкая связка кнопки 99 вышла 707 МБ — жир
rem  втащили точки сохранения кнопки 98 (git add -A БЕЗ страховки
rem  50 МБ, какая живёт у кнопки 80): сборка хирургии 14.12
rem  llama_cuda/ — ПОДЧЁРКИВАНИЕ, а игнор круга 48 закрывал
rem  только ДЕФИС (llama-cuda/), плюс голосовые модели у корня.
rem  Арифметика докатала: полная связка 757 МБ ~ тонкая 741 + 16
rem  — старая линия ДО a3f8fbd тонкая, ВЕСЬ жир живёт в НОВОМ
rem  слое дома (f87d040/13b8508/96612ab). Лечение — ХИРУРГИЯ
rem  ИСТОРИИ: старая линия НЕ удаляется — уезжает в спасательную
rem  ветку salvage/krug51, main встаёт ТОЧНО на хвост архитектора
rem  (свежайшая связка круга 51 из incoming\, сшитая на круг 50),
rem  канон-каталоги дерева обновляются чекаутом хвоста, дом.
rem  рантайм (data, venv, модели, сборки, логи) не трогается.
rem  Дальше: батарея ДО и ПОСЛЕ (починка pytest — авто, один
rem  раз: немая батарея кнопки 98 была без него), лёгкий пуш на
rem  GitHub (щит лёгкости: guard-связка не тяжелее 20 МБ),
rem  уборка старых тяжёлых транспортов из outgoing\, подъём
rem  дома. Ответ архитектору — окно + outgoing\marfa-battery.txt,
rem  БЕЗ бандла: нового кода у дома нет, станция увидит пуш сама.
rem  Законы кругов 19/21/28 живут и здесь: временная копия,
rem  ОБЩИЙ замок петли с 80/98/99, голос упавшего шага, коммит
rem  под контролем, токены не печатаются (СТРАЖ Ф105).
rem  Повторный запуск безопасен и полезен (батареи и пуш
rem  доедут с места обрыва). Протокол: docs\SYNC_PROTOCOL_v1.md
rem  (v1.15, раздел 6б).
rem ============================================================

:: ---------- 0a. Временная копия: кнопка переживёт смену себя ----------
rem Закон круга 19: работающий файл не трогаем НИКОГДА — cmd.exe
rem читает батник по смещению байтов, слияние может переписать тело
rem на ходу. Петля доезжает на старом теле, новое — со следующего
rem запуска.
if /i "%~f0"=="%TEMP%\marfa_100_run.bat" goto :run
del /q "%TEMP%\marfa_100_run.bat" >nul 2>&1
copy /y "%~f0" "%TEMP%\marfa_100_run.bat" >nul 2>&1
if not exist "%TEMP%\marfa_100_run.bat" goto :run
echo [0] Работаю с временной копии — слияние может обновить кнопку на ходу
cmd /c ""%TEMP%\marfa_100_run.bat" %*"
exit /b %ERRORLEVEL%

:run
cd /d C:\Marfa
rem ТИХИЙ GIT (закон круга 21): петля не виснет на вопросах без ответа.
set "GIT_TERMINAL_PROMPT=0"
set "STEP=старт"
set "BATDO_EC=1"
set "BATPOSL_EC=1"

echo ============================================================
echo  МАРФА — ЛЁГКИЙ ДОМ (круг 51): хирургия истории — жир
echo  уезжает в спасательную ветку, main встаёт на хвост
echo  архитектора, пуш наконец худеет. Не закрывай окно до конца.
echo ============================================================

:: ---------- 0e. Страж одной петли: общий замок с 80/98/99 ----------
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
set "STEP=0b: предпосылки (git, .git, python)"
git --version >nul 2>&1
if errorlevel 1 (
  echo [x] git не найден в PATH — лечение: scripts\05_install_git.bat ^(кнопка 05^).
  goto :fail
)
if not exist .git (
  echo [x] В C:\Marfa нет .git — скажи архитектору, это ненормально для живого дома.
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
if not exist outgoing mkdir outgoing

:: ---------- 1. Снимок дома ДО ----------
set "STEP=1: снимок до"
set "MAINH="
for /f "delims=" %%h in ('git rev-parse --verify main 2^>nul') do set "MAINH=%%h"
if not defined MAINH (
  echo [x] Ветки main в доме нет — скажи архитектору, пришли это окно целиком.
  goto :fail
)
echo [1] Голова main ДО: %MAINH%
echo     Вес .git ДО — жир ещё в истории, после хирургии он уедет
echo     в спасательную ветку, это честно:
git count-objects -vH

:: ---------- 2. Точка сохранения + спасательный круг ----------
set "STEP=2: точка сохранения и спасательный круг"
git add -A
git diff --cached --quiet
if errorlevel 1 (
  git commit -q -m "точка сохранения перед хирургией круга 51 (авто)"
  if errorlevel 1 (
    echo [x] точка сохранения не создалась — покажи архитектору вывод git выше
    goto :fail
  )
  echo [2] Точка сохранения создана — ничего не теряется
) else (
  echo [2] Дерево чистое — новая точка сохранения не нужна
)
git rev-parse --verify salvage/krug51 >nul 2>&1
if errorlevel 1 (
  git branch salvage/krug51
  echo     Спасательный круг заложен: ветка salvage/krug51 держит старую линию
) else (
  echo     Спасательный круг salvage/krug51 уже лежит с прошлого прогона — не трогаю
)

:: ---------- 3. Приём хвоста архитектора ----------
set "STEP=3: приём хвоста круга 51"
set "TIP="
if exist incoming\*.bundle (
  for /f "delims=" %%b in ('dir /b /o-d incoming\*.bundle') do (
    if not defined TIP call :accept_tail "incoming\%%b"
  )
) else (
  echo [3] Входящих связок нет
)
if defined TIP goto :have_tip
git merge-base --is-ancestor e9bc778cde77bc7c82c75e03a2756526572f360a main >nul 2>&1
if not errorlevel 1 (
  echo [3] Свежего хвоста нет, но круг 50 уже в истории — хирургирую стоящее
  set "TIP=%MAINH%"
  goto :have_tip
)
echo [x] Хвоста круга 51 в incoming\ нет, и круг 50 не в истории.
echo     Сначала прогони кнопки 98 и 99 с полной связью круга 50, потом вернись.
goto :fail
:have_tip
echo [3] Хвост архитектора: %TIP%

:: ---------- 4. Дом тих: честной батарее никто не мешает ----------
set "STEP=4: тишина дома"
if exist Стоп_Марфа.bat (
  call Стоп_Марфа.bat
  set "STOPPED=1"
  echo [4] Дом остановлен — батарея быстрее и без помех живых служб.
) else (
  echo [4] Стоп_Марфа.bat не нашёлся — иду с живым домом, батарея будет дольше.
)

:: ---------- 5. Починка pytest + батарея ДО ----------
set "STEP=5: батарея ДО (по слитой линии)"
set "PYTHONIOENCODING=utf-8"
"%PY%" -m pytest --version >nul 2>&1
if errorlevel 1 (
  echo [5] pytest в доме не стоит — в этом и была немая батарея кнопки 98
  echo     ^(No module named pytest^). Ставлю один раз:
  "%PY%" -m pip install pytest
  "%PY%" -m pytest --version >nul 2>&1
  if errorlevel 1 (
    echo     [!] pytest не ставится — сети нет? Батареи будут красными,
    echo     хирургия от них не зависит. Разбор по протоколу ниже.
  ) else (
    echo     pytest установлен — батарея снова умеет говорить.
  )
)
call :battery_do
echo     Батарея ДО: код %BATDO_EC% ^(0 — зелёная^) — сборка дома для разборов,
echo     полный протокол: C:\Marfa\logs\tests_do.txt

:: ---------- 6. Хирургия истории ----------
set "STEP=6: хирургия истории"
echo [6] main переставляю с жирной линии на хвост архитектора ...
git reset -q %TIP%
if errorlevel 1 (
  echo [x] reset на хвост не удался — покажи архитектору вывод git выше
  goto :fail
)
git checkout %TIP% -- .
if errorlevel 1 (
  echo [x] чекаут канона из хвоста не удался — покажи архитектору вывод git выше
  goto :fail
)
echo [6] Готово. Канон-каталоги дерева = голова хвоста; дом. рантайм
echo     ^(data, venv, модели, сборки, логи^) не тронут: он в игноре и на диске.
echo     Осталось вне истории ^(на диске, честный список^):
git status --porcelain -unormal
echo     Старая жирная линия живёт в ветке salvage/krug51 — ничего не потеряно.
for /f "delims=" %%m in ('git rev-parse --short main 2^>nul') do echo [6] Голова main ПОСЛЕ: %%m

:: ---------- 7. Батарея ПОСЛЕ (доказательство) ----------
set "STEP=7: батарея ПОСЛЕ (по канону круга 51)"
call :battery_posle
echo     Батарея ПОСЛЕ: код %BATPOSL_EC% ^(0 — зелёная^) — это и есть доказательство.
copy /y /b logs\tests_do.txt+logs\tests_posle.txt outgoing\marfa-battery.txt >nul
if errorlevel 1 (
  echo     [x] копия протокола в outgoing\ не сделалась — скажи архитектору.
) else (
  echo [7] Протокол обеих батарей: outgoing\marfa-battery.txt
)

:: ---------- 8. Пуш на GitHub: худой и честный ----------
set "STEP=8: пуш канона"
git fetch origin main >nul 2>&1
set "ORIGH="
for /f "delims=" %%o in ('git rev-parse --verify origin/main 2^>nul') do set "ORIGH=%%o"
if not defined ORIGH (
  echo [8] GitHub не сказал свой main — пуш откладываю, повтори меня, когда сеть оживёт.
  goto :skip_push
)
git merge-base --is-ancestor %ORIGH% main >nul 2>&1
if errorlevel 1 (
  echo [8] [!] История GitHub не предок хвоста — пуш не ff, не делаю. Скажи архитектору.
  goto :skip_push
)
git merge-base --is-ancestor main %ORIGH% >nul 2>&1
if not errorlevel 1 (
  echo [8] GitHub уже на голове хвоста — пушить нечего, отлично.
  goto :skip_push
)
set "GUARDZ="
git bundle create "%TEMP%\marfa_guard.bundle" main --not %ORIGH% >nul 2>&1
for %%z in ("%TEMP%\marfa_guard.bundle") do set "GUARDZ=%%~zz"
del /q "%TEMP%\marfa_guard.bundle" >nul 2>&1
if not defined GUARDZ (
  echo [8] [!] Щит лёгкости не смог замерить пуш — не пушу, скажи архитектору это окно.
  goto :skip_push
)
set /a GUARDMB=%GUARDZ%/1048576
if %GUARDMB% GTR 20 (
  echo [8] [x] ПУШ ТЯЖЁЛЫЙ: ~%GUARDMB% МБ — порог щита лёгкости 20 МБ.
  echo     Хирургия не сработала? Скажи архитектору это окно целиком.
  goto :skip_push
)
echo [8] Пуш лёгкий: %GUARDZ% байт ^(~%GUARDMB% МБ^). Еду: git push origin main ...
git push origin main
if errorlevel 1 (
  echo     [!] Пуш не прошёл — не смертельно. Войди в GitHub ^(окно входа — норма:
  echo     kernedmd^) или см. docs\GITHUB_PUSH.md; токены в чат — никогда ^(СТРАЖ Ф105^).
  echo     Повтори меня после — доеду с места обрыва.
) else (
  echo     Канон влит в GitHub — СТОРОЖ станции увидит новый хеш сам.
)
:skip_push

:: ---------- 9. Уборка транспортных связок ----------
set "STEP=9: уборка"
set /a CNTIN=0
for %%f in (incoming\*.bundle) do (
  del /q "%%f" >nul 2>&1
  set /a CNTIN+=1
)
set /a CNTOUT=0
set /a FREEDMB=0
for %%f in (outgoing\*.bundle) do (
  set /a CNTOUT+=1
  set /a FREEDMB+=%%~zf/1048576
  del /q "%%f" >nul 2>&1
)
echo [9] Убрано транспортов: из incoming — %CNTIN% связ.^(принятые^),
echo     из outgoing — %CNTOUT% шт на ~%FREEDMB% МБ старого жира.
echo     М9 живёт в git-истории и в спасательной ветке — связки не история.

:: ---------- 10. Подъём дома + финал ----------
set "STEP=10: подъём дома"
set "MARFA_HOME="
start "МАРФА — старт дома" /min "%PY%" start_marfa.py
echo [10] Дом поднимается — панель http://127.0.0.1:5001 оживёт через минуту-две.

echo ============================================================
echo  ГОТОВО — ЛЁГКИЙ ДОМ. Цифры для архитектора:
echo    main ДО:  %MAINH%
git log --oneline -3
echo    Батарея ДО / ПОСЛЕ: код %BATDO_EC% / %BATPOSL_EC% ^(0 — зелёная^)
echo    Пуш: см. шаг [8]. Спасательный круг: salvage/krug51.
echo  ПРИШЛИ АРХИТЕКТОРУ: это окно ЦЕЛИКОМ + outgoing\marfa-battery.txt.
echo  Бандл НЕ нужен: твоего нового кода нет — станция увидит пуш сама.
echo ============================================================
if defined LOCKED del /q "%SYNC_LOCK%" >nul 2>&1
pause
exit /b %BATPOSL_EC%

:: ==================== подпрограммы ====================

:accept_tail
rem КРУГ 51, закон «ПРОВЕРКА ДО ВСКРЫТИЯ» (как у 80 v3.10): подметаю
rem обрезки мёртвого fetch, проверяю связку ЦЕЛИКОМ до вскрытия, потом
rem fetch. Хвостом признаю только связку, сшитую на круг 50 (e9bc778).
for %%p in (".git\objects\pack\tmp_pack_*") do if exist "%%~p" (
  echo     подметаю обрезок мёртвого fetch: %%~nxp
  del /q "%%~p" >nul 2>&1
)
git bundle verify %1 >nul 2>&1
if errorlevel 1 (
  echo     [x] %~nx1 не проходит проверку целостности — битая копия или
  echo     обрыв передачи. Еду к следующей, петля не роняется.
  exit /b 1
)
git fetch %1 main >nul 2>&1
if errorlevel 1 (
  git fetch %1 HEAD >nul 2>&1
  if errorlevel 1 (
    echo     [x] fetch из %~nx1 не прошёл — еду к следующей.
    exit /b 1
  )
)
git merge-base --is-ancestor e9bc778cde77bc7c82c75e03a2756526572f360a FETCH_HEAD >nul 2>&1
if errorlevel 1 (
  echo     [x] %~nx1 не сшит на круг 50 ^(e9bc778^) — не хвост круга 51.
  echo     Еду к следующей. Если связей больше нет — сначала кнопка 98.
  exit /b 1
)
for /f "delims=" %%t in ('git rev-parse FETCH_HEAD 2^>nul') do set "TIP=%%t"
echo     хвост принят: %~nx1 -^> свежайшая сшитая связка побеждает
exit /b 0

:battery_do
rem Батарея ДО — по СЛИТОЙ жирной линии: сборка дома для разборов
rem архитектора (№492). Свежий тест-дом, живое состояние дома
rem песочницей круга 50 не течёт в батарею.
set "MARFA_HOME=%TEMP%\marfa_dev_100"
if exist "%TEMP%\marfa_dev_100" rmdir /s /q "%TEMP%\marfa_dev_100"
if not exist logs mkdir logs
echo [5] Батарея ДО идёт по слитой линии ^(3-7 минут, окно не закрывай^).
echo     Полный протокол: C:\Marfa\logs\tests_do.txt
> logs\tests_do.txt echo МАРФА — лёгкий дом, батарея ДО (жирная линия) %date% %time%
>> logs\tests_do.txt echo Дом: C:\Marfa  Тест-дом: %TEMP%\marfa_dev_100 (свежий)
>> logs\tests_do.txt echo ============================================================
"%PY%" -m pytest tests/ -q --tb=short -W error::SyntaxWarning >> logs\tests_do.txt 2>&1
set "BATDO_EC=%ERRORLEVEL%"
echo     ----- последние строки протокола -----
powershell -NoProfile -Command "Get-Content -Path 'logs\tests_do.txt' -Tail 8"
echo     ----------------------------------------
exit /b 0

:battery_posle
rem Батарея ПОСЛЕ — по КАНОНУ хвоста: доказательство хирургии. Та же
rem свежая песочница марфа_dev_100, тест-дом НЕ наследуется дому.
set "MARFA_HOME=%TEMP%\marfa_dev_100"
if exist "%TEMP%\marfa_dev_100" rmdir /s /q "%TEMP%\marfa_dev_100"
echo [7] Батарея ПОСЛЕ идёт по канону хвоста ^(3-7 минут^).
echo     Полный протокол: C:\Marfa\logs\tests_posle.txt
> logs\tests_posle.txt echo МАРФА — лёгкий дом, батарея ПОСЛЕ (канон круга 51) %date% %time%
>> logs\tests_posle.txt echo Дом: C:\Marfa  Тест-дом: %TEMP%\marfa_dev_100 (свежий)
>> logs\tests_posle.txt echo ============================================================
"%PY%" -m pytest tests/ -q --tb=short -W error::SyntaxWarning >> logs\tests_posle.txt 2>&1
set "BATPOSL_EC=%ERRORLEVEL%"
echo     ----- последние строки протокола -----
powershell -NoProfile -Command "Get-Content -Path 'logs\tests_posle.txt' -Tail 8"
echo     ----------------------------------------
rmdir /s /q "%TEMP%\marfa_dev_100" >nul 2>&1
exit /b 0

:fail
echo ============================================================
echo  ОСТАНОВКА ПО ОШИБКЕ. Протокол: docs\SYNC_PROTOCOL_v1.md (v1.15)
if not defined STEP set "STEP=неизвестен — петля упала до первого шага"
echo  Упал шаг: %STEP%
echo.
echo  Живая диагностика — пришли архитектору этот блок целиком:
git --version 2>&1
git count-objects -v 2>&1
if exist .git (echo  .git: на месте) else (echo  .git: ПАПКИ НЕТ в %CD% — скажи архитектору)
if defined PY if defined STOPPED (
  set "MARFA_HOME="
  start "МАРФА — старт дома" /min "%PY%" start_marfa.py
  echo  Дом поднимаю обратно — панель оживёт сама.
)
echo  CWD: %CD%
echo ============================================================
if defined LOCKED del /q "%SYNC_LOCK%" >nul 2>&1
pause
exit /b 1
