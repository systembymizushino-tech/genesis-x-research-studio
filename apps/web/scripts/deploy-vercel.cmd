@echo off
rem Publishes the dashboard's read-only snapshot (snapshot\api.json) to Vercel.
rem The first run links this folder to a Vercel project named genesis-x-research-studio;
rem if you aren't signed in to Vercel, it opens your browser to sign in.
rem Later runs only redeploy. Refresh the snapshot first with: npm run build, then npm run snapshot.
cd /d "%~dp0.."
if not exist .vercel\project.json (
  call npx --yes vercel link --yes --project genesis-x-research-studio
  if errorlevel 1 goto failed
)
call npx --yes vercel deploy --prod --yes
if errorlevel 1 goto failed
echo.
echo Deployed. Share the short project address shown above (https://genesis-x-research-studio.vercel.app or similar).
pause
exit /b 0
:failed
echo.
echo The deploy did not finish. Copy the messages above into the chat.
pause
exit /b 1
