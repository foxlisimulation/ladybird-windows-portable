@echo off
setlocal
cd /d "%~dp0"
where cl >nul 2>&1 || (echo Open this from an x64 Native Tools Command Prompt for Visual Studio. & exit /b 2)
if not exist "upstream\.git" (
  if exist "upstream" (echo Existing non-repository upstream folder. Use a clean folder. & exit /b 2)
  git init upstream || exit /b 1
  git -C upstream config core.longpaths true || exit /b 1
  git -C upstream fetch --depth 1 https://github.com/LadybirdBrowser/ladybird.git a9d8e1e8bd44e1d4d4d605759ef8e99ad3446a36 || exit /b 1
  git -C upstream checkout --detach FETCH_HEAD || exit /b 1
)
python build.py upstream
exit /b %ERRORLEVEL%
