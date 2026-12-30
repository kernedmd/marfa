@echo off
chcp 65001 >nul
title МАРФА — дожать хирургию истории (круг 49, архитектор)

rem ============================================================
rem  Дожим хирургии истории дома — 14.12.2026, круг 49.
rem  Болезнь (лог кнопки 80, 16:14): хирургия прошла честно, но
rem  (1) первый коммит уволок в git рантайм llama_cuda (1,2 ГБ,
rem      три DLL крупнее 50 МБ — [!!] аудита), репозиторий снова
rem      ~775 МБ, пуш на GitHub отобьётся о лимит 100 МБ;
rem  (2) тонкая связка круга 49 шита по предпосылке a3f8fbd,
rem      которой в свежем репозитории больше нет — приём падает.
rem  Лечение: вывести llama_cuda из коммита ДО пуша, заменить
rem  историю на GitHub (push --force — шаг [6] кнопки, руками),
rem  дальше полную связку примет сама кнопка 80 (усыновление v3.0).
rem  Протокол: docs\SYNC_PROTOCOL_v1.md (v1.13, разделы 2 и 8).
rem  Токены не печатаю (СТРАЖ Ф105). Повторный запуск безопасен.
rem ============================================================
set "GIT_TERMINAL_PROMPT=0"
set "STEP=старт"

echo [i] Останавливаю автосинхронизацию на время ремонта...
schtasks /change /tn "Марфа-синхронизация" /disable >nul 2>&1
if errorlevel 1 (
  echo     задачу не нашёл — не страшно: у кнопки 80 свой замок от параллельных прогонов.
)

set "STEP=подготовка: дом, git, удалёнка"
cd /d C:\Marfa
if not exist .git (
  echo [x] Папки .git нет в C:\Marfa — запускай меня из дома Марфы.
  goto :end_fail
)
git --version >nul 2>&1
if errorlevel 1 (
  echo [x] git не найден в PATH — кнопка 05, затем запусти меня снова.
  goto :end_fail
)
git remote get-url origin >nul 2>&1
if errorlevel 1 (
  git remote add origin https://github.com/kernedmd/marfa.git
  echo [i] Добавил удалёнку origin ^(github.com/kernedmd/marfa^)
)

set "STEP=проверка истории: свежий снимок после хирургии"
set "NC=0"
for /f %%c in ('git rev-list --count HEAD') do set NC=%%c
if %NC% GTR 2 goto :fail_many
if "%NC%"=="2" (
  git reset -q --soft HEAD~1
  echo [i] Коммит «локальных правок» подвёрнут в снимок — история снова один коммит
)

set "STEP=.gitignore: закрываю [!!] аудита — llama_cuda"
findstr /x /c:"llama_cuda/" .gitignore >nul 2>&1
if errorlevel 1 (
  echo llama_cuda/>>.gitignore
  echo [1] .gitignore: добавлено правило llama_cuda/ — рантайм больше не в git
) else (
  echo [1] .gitignore: правило llama_cuda/ уже есть
)

set "STEP=вывод llama_cuda из коммита — файлы на диске не трогаю"
git ls-files llama_cuda 2>nul | findstr /r "." >nul 2>&1
if errorlevel 1 (
  echo [2] llama_cuda в git не числится — уже выведено
) else (
  git rm -r -q --cached llama_cuda
  if errorlevel 1 goto :fail_git
  git add -A
  git commit -q --amend --no-edit
  if errorlevel 1 goto :fail_git
  echo [2] Снимок поправлен: llama_cuda вне истории, на диске всё цело
)

set "STEP=худею: убираю тяжёлых призраков (git gc)"
echo [3] Убираю из репозитория старые блобы DLL — на диске файлы живы...
git gc --prune=now -q
if errorlevel 1 goto :fail_git
git count-objects -v

set "STEP=страховка: история обязана похудеть до пуша"
set "GSZ=0"
for /f "tokens=2" %%s in ('git count-objects -v ^| findstr /C:"size:"') do set /a GSZ+=%%s
for /f "tokens=2" %%s in ('git count-objects -v ^| findstr /C:"size-pack:"') do set /a GSZ+=%%s
if %GSZ% GTR 102400 (
  echo [x] История всё ещё тяжёлая ^(~%GSZ% КБ^) — пуш не делаю:
  echo     покажи архитектору этот вес и окно целиком.
  goto :end_fail
)
echo     история дома: ~%GSZ% КБ — норма ^(порог 102400^)

set "STEP=новая пуповина: GitHub с заменой (шаг [6] руками)"
echo [4] Заменяю историю на GitHub ^(push --force, хозяин один^)...
git push --force origin main
if errorlevel 1 (
  echo [!] Пуш не прошёл — локальный ремонт уже сделан, это не страшно.
  echo     Войди в GitHub или см. docs\GITHUB_PUSH.md, затем запусти меня снова —
  echo     доеду с места обрыва. Токен в чат не переносится никогда ^(СТРАЖ Ф105^).
  goto :end_fail
)

echo.
echo === Ремонт дома закончен. Новый канон GitHub: ===
git rev-parse main
echo.
echo Дальше — три движения:
echo   1. Положи полную связку архитектора в C:\Marfa\incoming\ :
echo      marfa-station-20261214-1331-krug49-pyt3-polnyi.bundle
echo      Старую тонкую marfa-station-20261214-1300-krug49-pyt3.bundle
echo      можно переложить в incoming\_arhiv\ ^(или оставить — после приёма
echo      кнопка сама скажет «уже вросла» и уберёт её из incoming^).
echo   2. Нажми scripts\80_sync_github.bat — примет связку усыновлением
echo      ^(закон v3.0^) и дожмёт пуш уже без силы. Жди «ГОТОВО».
echo   3. После «ГОТОВО» верни автосинк и пришли архитектору окно кнопки:
echo      schtasks /change /tn "Марфа-синхронизация" /enable
echo.
pause
exit /b 0

:fail_many
echo [x] В истории дома %NC% коммитов — этот дожим рассчитан на свежий
echo     снимок после хирургии ^(один-два коммита^). Ничего не запускай:
echo     покажи архитектору это окно и лог кнопки 80 целиком.
goto :end_fail
:fail_git
echo [x] git не слушается на шаге: %STEP%
echo     Покажи архитектору это окно и вывод git выше целиком.
:end_fail
echo.
echo === Остановка на шаге: %STEP% ===
pause
exit /b 1
